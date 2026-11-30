# MiniESC · Proyecto integrador de Compiladores (ESCOM-IPN, 5CV4)
# Autores: Isaac Cocoletzi Bautista, Edgar Correa Cano, Diego Emilio De la Rosa Gamiño, Oscar Moreno Juarez
"""Generación de código de tres direcciones a partir del AST ya anotado.

Decisiones de diseño:
* Evaluación de izquierda a derecha. Como las llamadas pueden modificar
  variables globales, si un operando izquierdo es una global y algo a su
  derecha contiene una llamada, se copia a un temporal ANTES de evaluar la
  derecha (`stabilize`). Las locales no necesitan copia: ninguna llamada puede
  cambiarlas.
* && y || tienen cortocircuito (se generan con saltos).
* Una variable local sin inicializador vale 0/false cada vez que se ejecuta su
  declaración (comportamiento determinista, documentado en la especificación).
"""
from typing import List, Optional

from src.ast import nodes as N
from src.ast.visitor import Visitor
from .instructions import BINARY, IRFunction, IRProgram, Instr

OPNAME = {v: k for k, v in BINARY.items()}  # '+' -> 'add', ...


def contains_call(e) -> bool:
    if isinstance(e, N.Call):
        return True
    return any(contains_call(c) for _, c in e.children())


class IRGenerator(Visitor):
    def __init__(self) -> None:
        self.body: List[Instr] = []
        self.tcount = 0
        self.lcount = 0
        self.global_names = set()

    # ---------------------------------------------------------------- utilidades
    def emit(self, op: str, dst=None, a=None, b=None) -> None:
        self.body.append(Instr(op, dst, a, b))

    def temp(self) -> str:
        self.tcount += 1
        return f"%t{self.tcount}"

    def label(self) -> str:
        self.lcount += 1
        return f"L{self.lcount}"

    def stabilize(self, operand, later: List[N.Expr]):
        if isinstance(operand, str) and operand in self.global_names and any(contains_call(e) for e in later):
            t = self.temp()
            self.emit("assign", t, operand)
            return t
        return operand

    # -------------------------------------------------------------------- driver
    def generate(self, program: N.Program) -> IRProgram:
        globals_: List[str] = []
        init_vars = []
        for d in program.decls:
            if isinstance(d, N.VarDecl):
                globals_.append(d.symbol.ir_name)
                self.global_names.add(d.symbol.ir_name)
                if d.init is not None:
                    init_vars.append(d)
        functions: List[IRFunction] = []
        if init_vars:
            self.start_function()
            for d in init_vars:
                v = self.expr(d.init)
                self.emit("assign", d.symbol.ir_name, v)
            self.emit("ret")
            functions.append(IRFunction("__init", [], "void", self.body))
        for d in program.decls:
            if isinstance(d, N.FuncDecl):
                functions.append(self.gen_function(d))
        return IRProgram(globals_, functions)

    def start_function(self) -> None:
        self.body = []
        self.tcount = 0  # los temporales se numeran por función

    def gen_function(self, f: N.FuncDecl) -> IRFunction:
        self.start_function()
        for s in f.body.stmts:
            self.visit(s)
        # Cierre implícito. Para funciones no void es inalcanzable (el análisis
        # semántico garantiza que todos los caminos retornan).
        self.emit("ret", a=None if f.ret_type == "void" else 0)
        return IRFunction(f.name, [p.symbol.ir_name for p in f.params], f.ret_type, self.body)

    # --------------------------------------------------------------- sentencias
    def visit_Block(self, b: N.Block) -> None:
        for s in b.stmts:
            self.visit(s)

    def visit_VarDecl(self, d: N.VarDecl) -> None:
        v = self.expr(d.init) if d.init is not None else 0
        self.emit("assign", d.symbol.ir_name, v)

    def visit_Assign(self, a: N.Assign) -> None:
        v = self.expr(a.value)
        self.emit("assign", a.target.symbol.ir_name, v)

    def visit_ExprStmt(self, s: N.ExprStmt) -> None:
        self.gen_call(s.expr, want_value=False)

    def visit_If(self, s: N.If) -> None:
        c = self.expr(s.cond)
        l_end = self.label()
        if s.else_ is None:
            self.emit("jz", a=c, b=l_end)
            self.visit(s.then)
        else:
            l_else = self.label()
            self.emit("jz", a=c, b=l_else)
            self.visit(s.then)
            self.emit("jump", a=l_end)
            self.emit("label", a=l_else)
            self.visit(s.else_)
        self.emit("label", a=l_end)

    def visit_While(self, s: N.While) -> None:
        l_start, l_end = self.label(), self.label()
        self.emit("label", a=l_start)
        c = self.expr(s.cond)
        self.emit("jz", a=c, b=l_end)
        self.visit(s.body)
        self.emit("jump", a=l_start)
        self.emit("label", a=l_end)

    def visit_Return(self, r: N.Return) -> None:
        if r.value is None:
            self.emit("ret")
        else:
            self.emit("ret", a=self.expr(r.value))

    def visit_Print(self, p: N.Print) -> None:
        for i, a in enumerate(p.args):
            if i > 0:
                self.emit("print_sp")
            if isinstance(a, N.StringLit):
                self.emit("print_str", a=a.value)
            else:
                v = self.expr(a)
                self.emit("print_bool" if a.type == "bool" else "print_int", a=v)
        self.emit("print_nl")

    def visit_Read(self, r: N.Read) -> None:
        self.emit("read", r.target.symbol.ir_name)

    # -------------------------------------------------------------- expresiones
    def expr(self, e: N.Expr):
        return self.visit(e)

    def visit_IntLit(self, e: N.IntLit):
        return e.value

    def visit_BoolLit(self, e: N.BoolLit):
        return 1 if e.value else 0

    def visit_Identifier(self, e: N.Identifier):
        return e.symbol.ir_name

    def visit_UnaryOp(self, e: N.UnaryOp):
        v = self.expr(e.operand)
        t = self.temp()
        self.emit("neg" if e.op == "-" else "not", t, v)
        return t

    def visit_BinaryOp(self, e: N.BinaryOp):
        if e.op == "&&":
            return self.gen_and(e)
        if e.op == "||":
            return self.gen_or(e)
        left = self.expr(e.left)
        left = self.stabilize(left, [e.right])
        right = self.expr(e.right)
        t = self.temp()
        self.emit(OPNAME[e.op], t, left, right)
        return t

    def gen_and(self, e: N.BinaryOp):
        t, l_false, l_end = self.temp(), self.label(), self.label()
        self.emit("jz", a=self.expr(e.left), b=l_false)
        self.emit("jz", a=self.expr(e.right), b=l_false)
        self.emit("assign", t, 1)
        self.emit("jump", a=l_end)
        self.emit("label", a=l_false)
        self.emit("assign", t, 0)
        self.emit("label", a=l_end)
        return t

    def gen_or(self, e: N.BinaryOp):
        t, l_true, l_end = self.temp(), self.label(), self.label()
        self.emit("jnz", a=self.expr(e.left), b=l_true)
        self.emit("jnz", a=self.expr(e.right), b=l_true)
        self.emit("assign", t, 0)
        self.emit("jump", a=l_end)
        self.emit("label", a=l_true)
        self.emit("assign", t, 1)
        self.emit("label", a=l_end)
        return t

    def visit_Call(self, e: N.Call):
        return self.gen_call(e, want_value=True)

    def gen_call(self, e: N.Call, want_value: bool) -> Optional[str]:
        ops = []
        for i, a in enumerate(e.args):
            v = self.expr(a)
            ops.append(self.stabilize(v, e.args[i + 1:]))
        for v in ops:
            self.emit("param", a=v)
        dst = self.temp() if (want_value and e.symbol.type != "void") else None
        self.emit("call", dst, e.name, len(ops))
        return dst
