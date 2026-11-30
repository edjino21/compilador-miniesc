# MiniESC · Proyecto integrador de Compiladores (ESCOM-IPN, 5CV4)
# Autores: Isaac Cocoletzi Bautista, Edgar Correa Cano, Diego Emilio De la Rosa Gamiño, Oscar Moreno Juarez
"""Nodos del AST.

Los nodos de expresión llevan el atributo `type` (lo llena el analizador
semántico) y los nodos que nombran algo llevan `symbol`. Ambos son atributos
de clase None por defecto: no forman parte del constructor.
"""
from dataclasses import dataclass, field
from typing import List, Optional, Tuple


class Node:
    line = 0
    col = 0

    def accept(self, visitor):
        return visitor.visit(self)

    def children(self) -> List[Tuple[str, "Node"]]:
        return []

    def label(self) -> str:
        return type(self).__name__


class Expr(Node):
    type = None  # "int" | "bool" | "void" | "string" | "error" (tras el análisis semántico)

    def label(self) -> str:
        base = self._label()
        return f"{base} : {self.type}" if self.type else base

    def _label(self) -> str:
        return type(self).__name__


# ---------------------------------------------------------------- declaraciones
@dataclass
class Param(Node):
    type_name: str
    name: str
    line: int = 0
    col: int = 0
    symbol = None

    def label(self):
        return f"Param {self.type_name} {self.name}"


@dataclass
class VarDecl(Node):
    type_name: str
    name: str
    init: Optional[Expr] = None
    line: int = 0
    col: int = 0
    symbol = None

    def children(self):
        return [("init", self.init)] if self.init else []

    def label(self):
        return f"VarDecl {self.type_name} {self.name}"


@dataclass
class Block(Node):
    stmts: List[Node] = field(default_factory=list)
    line: int = 0
    col: int = 0

    def children(self):
        return [("", s) for s in self.stmts]


@dataclass
class FuncDecl(Node):
    ret_type: str
    name: str
    params: List[Param]
    body: Block
    line: int = 0
    col: int = 0
    symbol = None

    def children(self):
        return [("param", p) for p in self.params] + [("body", self.body)]

    def label(self):
        ps = ", ".join(f"{p.type_name} {p.name}" for p in self.params)
        return f"FuncDecl {self.name}({ps}) -> {self.ret_type}"


@dataclass
class Program(Node):
    decls: List[Node] = field(default_factory=list)
    line: int = 1
    col: int = 1

    def children(self):
        return [("", d) for d in self.decls]


# ------------------------------------------------------------------ sentencias
@dataclass
class If(Node):
    cond: Expr
    then: Node
    else_: Optional[Node] = None
    line: int = 0
    col: int = 0

    def children(self):
        out = [("cond", self.cond), ("then", self.then)]
        if self.else_ is not None:
            out.append(("else", self.else_))
        return out


@dataclass
class While(Node):
    cond: Expr
    body: Node
    line: int = 0
    col: int = 0

    def children(self):
        return [("cond", self.cond), ("body", self.body)]


@dataclass
class Return(Node):
    value: Optional[Expr] = None
    line: int = 0
    col: int = 0

    def children(self):
        return [("value", self.value)] if self.value else []


@dataclass
class Print(Node):
    args: List[Expr] = field(default_factory=list)
    line: int = 0
    col: int = 0

    def children(self):
        return [("arg", a) for a in self.args]


@dataclass
class Read(Node):
    target: "Identifier" = None
    line: int = 0
    col: int = 0

    def children(self):
        return [("target", self.target)]


@dataclass
class Assign(Node):
    target: "Identifier" = None
    value: Expr = None
    line: int = 0
    col: int = 0

    def children(self):
        return [("target", self.target), ("value", self.value)]


@dataclass
class ExprStmt(Node):
    expr: Expr = None
    line: int = 0
    col: int = 0

    def children(self):
        return [("", self.expr)]


# ----------------------------------------------------------------- expresiones
@dataclass
class IntLit(Expr):
    value: int = 0
    line: int = 0
    col: int = 0

    def _label(self):
        return f"IntLit {self.value}"


@dataclass
class BoolLit(Expr):
    value: bool = False
    line: int = 0
    col: int = 0

    def _label(self):
        return f"BoolLit {'true' if self.value else 'false'}"


@dataclass
class StringLit(Expr):
    value: str = ""
    line: int = 0
    col: int = 0

    def _label(self):
        return f"StringLit {self.value!r}"


@dataclass
class Identifier(Expr):
    name: str = ""
    line: int = 0
    col: int = 0
    symbol = None

    def _label(self):
        return f"Identifier {self.name}"


@dataclass
class Call(Expr):
    name: str = ""
    args: List[Expr] = field(default_factory=list)
    line: int = 0
    col: int = 0
    symbol = None

    def children(self):
        return [("arg", a) for a in self.args]

    def _label(self):
        return f"Call {self.name}"


@dataclass
class UnaryOp(Expr):
    op: str = ""
    operand: Expr = None
    line: int = 0
    col: int = 0

    def children(self):
        return [("", self.operand)]

    def _label(self):
        return f"UnaryOp '{self.op}'"


@dataclass
class BinaryOp(Expr):
    op: str = ""
    left: Expr = None
    right: Expr = None
    line: int = 0
    col: int = 0

    def children(self):
        return [("left", self.left), ("right", self.right)]

    def _label(self):
        return f"BinaryOp '{self.op}'"
