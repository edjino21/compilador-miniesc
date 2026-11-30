# MiniESC · Proyecto integrador de Compiladores (ESCOM-IPN, 5CV4)
# Autores: Isaac Cocoletzi Bautista, Edgar Correa Cano, Diego Emilio De la Rosa Gamiño, Oscar Moreno Juarez
"""Análisis semántico: resolución de nombres, verificación de tipos y reglas
contextuales. Anota el AST (`.type`, `.symbol`) para las fases siguientes.

Reglas de tipos (sin conversiones implícitas):
    + - * / %        int,int      -> int
    < <= > >=        int,int      -> bool
    == !=            T,T (T=int|bool) -> bool
    && ||            bool,bool    -> bool
    - (unario)       int -> int        ! (unario)  bool -> bool
Tras un error se devuelve el tipo nominal del operador (no "error") para no
generar errores en cascada a partir de una sola falta.
"""
from typing import Optional

from src.ast import nodes as N
from src.ast.visitor import Visitor
from src.common.errors import ErrorReporter, KIND_SEM
from .symbols import Symbol, SymbolTable

ARITH = {"+", "-", "*", "/", "%"}
REL = {"<", "<=", ">", ">="}
EQ = {"==", "!="}
LOGIC = {"&&", "||"}
ERR = "error"


def always_returns(stmt) -> bool:
    """¿Todos los caminos de ejecución de `stmt` terminan en return?"""
    if isinstance(stmt, N.Return):
        return True
    if isinstance(stmt, N.Block):
        return any(always_returns(s) for s in stmt.stmts)
    if isinstance(stmt, N.If):
        return stmt.else_ is not None and always_returns(stmt.then) and always_returns(stmt.else_)
    if isinstance(stmt, N.While):
        # while(true) sin 'break' (el lenguaje no lo tiene) nunca termina normalmente.
        return isinstance(stmt.cond, N.BoolLit) and stmt.cond.value is True
    return False


class SemanticAnalyzer(Visitor):
    def __init__(self, reporter: ErrorReporter) -> None:
        self.rep = reporter
        self.symtab = SymbolTable()
        self.cur_func: Optional[N.FuncDecl] = None
        self.used_ir_names = set()
        self.block_counter = 0

    # ----------------------------------------------------------------- errores
    def err(self, code: str, msg: str, node) -> None:
        self.rep.error(code, KIND_SEM, msg, node.line, node.col)

    # ------------------------------------------------------------------- driver
    def analyze(self, program: N.Program) -> SymbolTable:
        # Pasada 1: declarar funciones y globales, de modo que puedan usarse
        # antes de su definición textual (recursión mutua).
        for d in program.decls:
            if isinstance(d, N.FuncDecl):
                sym = Symbol(d.name, "func", d.ret_type, d.line, d.col,
                             params=[p.type_name for p in d.params], is_global=True)
                sym.ir_name = d.name
                d.symbol = sym
                if not self.symtab.declare(sym):
                    self.err("SEM002", f"'{d.name}' ya está declarado en este ámbito "
                                       f"(línea {self.symtab.lookup_current(d.name).line})", d)
            elif isinstance(d, N.VarDecl):
                sym = Symbol(d.name, "var", d.type_name, d.line, d.col, is_global=True)
                sym.ir_name = d.name
                sym.used = True  # los globales no generan advertencia de "no usado"
                d.symbol = sym
                if not self.symtab.declare(sym):
                    self.err("SEM002", f"'{d.name}' ya está declarado en este ámbito "
                                       f"(línea {self.symtab.lookup_current(d.name).line})", d)
        self.used_ir_names = set(self.symtab.global_scope.symbols)

        # main
        main = self.symtab.global_scope.symbols.get("main")
        if main is None or main.kind != "func":
            self.rep.error("SEM011", KIND_SEM, "el programa no define la función 'main'", 1, 1)
        elif main.type != "void" or main.params:
            self.rep.error("SEM011", KIND_SEM,
                           "'main' debe declararse como 'func void main()' (sin parámetros)",
                           main.line, main.col)

        # Pasada 2: cuerpos e inicializadores, en orden textual.
        for d in program.decls:
            if isinstance(d, N.FuncDecl):
                self.visit_FuncDecl(d)
            elif isinstance(d, N.VarDecl):
                self.check_global_init(d)
        return self.symtab

    def check_global_init(self, d: N.VarDecl) -> None:
        if d.init is not None:
            t = self.expr_value(d.init)
            if t != ERR and t != d.type_name:
                self.err("SEM003", f"no se puede inicializar '{d.name}' de tipo {d.type_name} "
                                   f"con un valor de tipo {t}", d.init)

    # ---------------------------------------------------------------- funciones
    def new_ir_name(self, name: str) -> str:
        if name not in self.used_ir_names:
            self.used_ir_names.add(name)
            return name
        k = 1
        while f"{name}.{k}" in self.used_ir_names:
            k += 1
        ir = f"{name}.{k}"
        self.used_ir_names.add(ir)
        return ir

    def visit_FuncDecl(self, f: N.FuncDecl) -> None:
        self.cur_func = f
        self.used_ir_names = set(self.symtab.global_scope.symbols)  # nombres únicos por función
        self.block_counter = 0
        self.symtab.enter_scope(f.name)
        for p in f.params:
            sym = Symbol(p.name, "param", p.type_name, p.line, p.col)
            sym.used = True
            sym.ir_name = self.new_ir_name(p.name)
            p.symbol = sym
            if not self.symtab.declare(sym):
                self.err("SEM002", f"el parámetro '{p.name}' está repetido en '{f.name}'", p)
        # Los parámetros y las variables del bloque más externo comparten ámbito
        # (como en C): no se abre un ámbito nuevo para el cuerpo.
        for s in f.body.stmts:
            self.visit(s)
        if f.ret_type != "void" and not always_returns(f.body):
            self.err("SEM010", f"la función '{f.name}' puede terminar sin retornar un valor "
                               f"de tipo {f.ret_type}", f)
        self.close_scope()
        self.cur_func = None

    def close_scope(self) -> None:
        for s in self.symtab.current.symbols.values():
            if s.kind == "var" and not s.is_global and not s.used:
                self.rep.warning("SEM900", KIND_SEM,
                                 f"la variable '{s.name}' se declara pero nunca se lee", s.line, s.col)
        self.symtab.exit_scope()

    # ---------------------------------------------------------------- sentencias
    def visit_Block(self, b: N.Block) -> None:
        self.block_counter += 1
        self.symtab.enter_scope(f"{self.cur_func.name}/bloque{self.block_counter}")
        for s in b.stmts:
            self.visit(s)
        self.close_scope()

    def scoped(self, stmt) -> None:
        """Cuerpo de if/while: si no es bloque, igualmente tiene su propio ámbito."""
        if isinstance(stmt, N.Block):
            self.visit(stmt)
        else:
            self.block_counter += 1
            self.symtab.enter_scope(f"{self.cur_func.name}/bloque{self.block_counter}")
            self.visit(stmt)
            self.close_scope()

    def visit_VarDecl(self, d: N.VarDecl) -> None:
        # El inicializador se evalúa ANTES de declarar el nombre: `int x = x;`
        # no ve a la 'x' que se está declarando.
        if d.init is not None:
            t = self.expr_value(d.init)
            if t != ERR and t != d.type_name:
                self.err("SEM003", f"no se puede inicializar '{d.name}' de tipo {d.type_name} "
                                   f"con un valor de tipo {t}", d.init)
        sym = Symbol(d.name, "var", d.type_name, d.line, d.col)
        sym.ir_name = self.new_ir_name(d.name)
        d.symbol = sym
        if not self.symtab.declare(sym):
            prev = self.symtab.lookup_current(d.name)
            self.err("SEM002", f"'{d.name}' ya está declarado en este ámbito (línea {prev.line})", d)

    def visit_Assign(self, a: N.Assign) -> None:
        tt = self.target_type(a.target, write=True)
        vt = self.expr_value(a.value)
        if tt != ERR and vt != ERR and tt != vt:
            self.err("SEM003", f"no se puede asignar un valor de tipo {vt} a '{a.target.name}' "
                               f"de tipo {tt}", a.value)

    def target_type(self, ident: N.Identifier, write: bool) -> str:
        sym = self.symtab.lookup(ident.name)
        if sym is None:
            self.err("SEM001", f"el identificador '{ident.name}' no está declarado", ident)
            ident.type = ERR
            return ERR
        if sym.kind == "func":
            self.err("SEM012", f"'{ident.name}' es una función, no una variable", ident)
            ident.type = ERR
            return ERR
        ident.symbol = sym
        ident.type = sym.type
        return sym.type

    def visit_If(self, s: N.If) -> None:
        self.check_cond(s.cond, "if")
        self.scoped(s.then)
        if s.else_ is not None:
            self.scoped(s.else_)

    def visit_While(self, s: N.While) -> None:
        self.check_cond(s.cond, "while")
        self.scoped(s.body)

    def check_cond(self, cond: N.Expr, what: str) -> None:
        t = self.expr_value(cond)
        if t not in ("bool", ERR):
            self.err("SEM005", f"la condición de '{what}' debe ser bool, se obtuvo {t}", cond)

    def visit_Return(self, r: N.Return) -> None:
        f = self.cur_func
        if r.value is None:
            if f.ret_type != "void":
                self.err("SEM009", f"'return' sin valor en la función '{f.name}' que retorna "
                                   f"{f.ret_type}", r)
            return
        t = self.expr_value(r.value)
        if f.ret_type == "void":
            self.err("SEM009", f"la función '{f.name}' es void y no puede retornar un valor", r)
        elif t != ERR and t != f.ret_type:
            self.err("SEM009", f"la función '{f.name}' retorna {f.ret_type}, pero se retorna "
                               f"un valor de tipo {t}", r.value)

    def visit_Print(self, p: N.Print) -> None:
        for a in p.args:
            if isinstance(a, N.StringLit):
                a.type = "string"
            else:
                self.expr_value(a)

    def visit_Read(self, r: N.Read) -> None:
        t = self.target_type(r.target, write=True)
        if t not in ("int", ERR):
            self.err("SEM015", f"'read' solo admite variables int, '{r.target.name}' es {t}", r.target)

    def visit_ExprStmt(self, s: N.ExprStmt) -> None:
        self.expr(s.expr)  # una llamada void como sentencia es válida

    # --------------------------------------------------------------- expresiones
    def expr(self, e: N.Expr) -> str:
        t = self.visit(e)
        e.type = t
        return t

    def expr_value(self, e: N.Expr) -> str:
        """Evalúa una expresión que debe producir un valor (no void)."""
        t = self.expr(e)
        if t == "void":
            name = e.name if isinstance(e, N.Call) else "?"
            self.err("SEM013", f"'{name}' no retorna valor (es void) y se usa como expresión", e)
            e.type = ERR
            return ERR
        return t

    def visit_IntLit(self, e: N.IntLit) -> str:
        return "int"

    def visit_BoolLit(self, e: N.BoolLit) -> str:
        return "bool"

    def visit_StringLit(self, e: N.StringLit) -> str:
        return "string"

    def visit_Identifier(self, e: N.Identifier) -> str:
        sym = self.symtab.lookup(e.name)
        if sym is None:
            self.err("SEM001", f"el identificador '{e.name}' no está declarado", e)
            return ERR
        if sym.kind == "func":
            self.err("SEM012", f"'{e.name}' es una función, no una variable (¿faltan los paréntesis?)", e)
            return ERR
        sym.used = True
        e.symbol = sym
        return sym.type

    def visit_Call(self, e: N.Call) -> str:
        sym = self.symtab.lookup(e.name)
        arg_types = [self.expr_value(a) for a in e.args]
        if sym is None:
            self.err("SEM001", f"la función '{e.name}' no está declarada", e)
            return ERR
        if sym.kind != "func":
            self.err("SEM006", f"'{e.name}' no es una función", e)
            return ERR
        e.symbol = sym
        if len(e.args) != len(sym.params):
            self.err("SEM007", f"'{e.name}' espera {len(sym.params)} argumento(s) pero recibe "
                               f"{len(e.args)}", e)
        else:
            for i, (at, pt) in enumerate(zip(arg_types, sym.params), 1):
                if at != ERR and at != pt:
                    self.err("SEM008", f"argumento {i} de '{e.name}': se esperaba {pt}, "
                                       f"se obtuvo {at}", e.args[i - 1])
        return sym.type

    def visit_UnaryOp(self, e: N.UnaryOp) -> str:
        t = self.expr_value(e.operand)
        want, res = ("int", "int") if e.op == "-" else ("bool", "bool")
        if t != ERR and t != want:
            self.err("SEM004", f"el operador unario '{e.op}' requiere un operando {want}, "
                               f"se obtuvo {t}", e)
        return res

    def visit_BinaryOp(self, e: N.BinaryOp) -> str:
        lt = self.expr_value(e.left)
        rt = self.expr_value(e.right)
        bad = ERR in (lt, rt)
        op = e.op
        if op in ARITH or op in REL:
            if not bad and (lt != "int" or rt != "int"):
                self.err("SEM004", f"el operador '{op}' requiere operandos int, se obtuvo "
                                   f"{lt} y {rt}", e)
            if op in ("/", "%") and isinstance(e.right, N.IntLit) and e.right.value == 0:
                self.err("SEM014", f"división entre cero constante con '{op}'", e.right)
            return "int" if op in ARITH else "bool"
        if op in EQ:
            if not bad and (lt != rt or lt not in ("int", "bool")):
                self.err("SEM004", f"el operador '{op}' requiere dos operandos del mismo tipo "
                                   f"(int o bool), se obtuvo {lt} y {rt}", e)
            return "bool"
        # LOGIC
        if not bad and (lt != "bool" or rt != "bool"):
            self.err("SEM004", f"el operador '{op}' requiere operandos bool, se obtuvo "
                               f"{lt} y {rt}", e)
        return "bool"
