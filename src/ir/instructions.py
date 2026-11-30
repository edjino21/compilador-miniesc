# MiniESC · Proyecto integrador de Compiladores (ESCOM-IPN, 5CV4)
# Autores: Isaac Cocoletzi Bautista, Edgar Correa Cano, Diego Emilio De la Rosa Gamiño, Oscar Moreno Juarez
"""Representación intermedia: código de tres direcciones.

Operandos: `str` = variable o temporal (los temporales empiezan con '%'),
`int` = constante (los booleanos son 0/1). Las etiquetas son `str` en los
campos que cada operación documenta.

    op         campos usados           texto
    assign     dst, a                  dst = a
    add..ne    dst, a, b               dst = a + b      (sub, mul, div, mod, lt, le, gt, ge, eq, ne)
    neg, not   dst, a                  dst = - a  /  dst = ! a
    label      a (nombre)              L1:
    jump       a (etiqueta)            goto L1
    jz / jnz   a (cond), b (etiqueta)  ifFalse a goto L1 / ifTrue a goto L1
    param      a                       param a
    call       dst?, a (función), b    dst = call f, n   (n = número de argumentos)
    ret        a?                      return a
    print_int, print_bool  a           print_int a
    print_str  a (texto)               print_str "hola"
    print_sp, print_nl                 (sin operandos)
    read       dst                     dst = read
"""
import json
from dataclasses import dataclass, field, replace
from typing import Callable, Dict, List, Optional, Tuple, Union

Operand = Union[str, int]

BINARY = {"add": "+", "sub": "-", "mul": "*", "div": "/", "mod": "%",
          "lt": "<", "le": "<=", "gt": ">", "ge": ">=", "eq": "==", "ne": "!="}
UNARY = {"neg": "-", "not": "!"}
PURE_DEF = set(BINARY) | set(UNARY) | {"assign"}

# Campos que son OPERANDOS DE VALOR (no etiquetas ni nombres de función) por operación.
_VALUE_FIELDS: Dict[str, Tuple[str, ...]] = {"assign": ("a",), "neg": ("a",), "not": ("a",),
                                             "jz": ("a",), "jnz": ("a",), "param": ("a",),
                                             "ret": ("a",), "print_int": ("a",),
                                             "print_bool": ("a",)}
for _op in BINARY:
    _VALUE_FIELDS[_op] = ("a", "b")

_DEF_OPS = set(BINARY) | set(UNARY) | {"assign", "call", "read"}


@dataclass
class Instr:
    op: str
    dst: Optional[str] = None
    a: Optional[Operand] = None
    b: Optional[Operand] = None

    def value_fields(self) -> Tuple[str, ...]:
        return _VALUE_FIELDS.get(self.op, ())

    def uses(self) -> List[str]:
        """Variables (no constantes) que lee esta instrucción."""
        out = []
        for f in self.value_fields():
            v = getattr(self, f)
            if isinstance(v, str):
                out.append(v)
        return out

    def defines(self) -> Optional[str]:
        return self.dst if self.op in _DEF_OPS else None

    def map_uses(self, fn: Callable[[Operand], Operand]) -> "Instr":
        new = replace(self)
        for f in self.value_fields():
            v = getattr(self, f)
            if v is not None:
                setattr(new, f, fn(v))
        return new

    def __str__(self) -> str:
        op = self.op
        if op == "assign":
            return f"{self.dst} = {self.a}"
        if op in BINARY:
            return f"{self.dst} = {self.a} {BINARY[op]} {self.b}"
        if op in UNARY:
            return f"{self.dst} = {UNARY[op]} {self.a}"
        if op == "label":
            return f"{self.a}:"
        if op == "jump":
            return f"goto {self.a}"
        if op == "jz":
            return f"ifFalse {self.a} goto {self.b}"
        if op == "jnz":
            return f"ifTrue {self.a} goto {self.b}"
        if op == "param":
            return f"param {self.a}"
        if op == "call":
            call = f"call {self.a}, {self.b}"
            return f"{self.dst} = {call}" if self.dst else call
        if op == "ret":
            return "return" if self.a is None else f"return {self.a}"
        if op == "print_str":
            return f"print_str {json.dumps(self.a, ensure_ascii=False)}"
        if op in ("print_int", "print_bool"):
            return f"{op} {self.a}"
        if op in ("print_sp", "print_nl"):
            return op
        if op == "read":
            return f"{self.dst} = read"
        return f"<{op}?>"


@dataclass
class IRFunction:
    name: str
    params: List[str]
    ret_type: str
    body: List[Instr] = field(default_factory=list)


@dataclass
class IRProgram:
    globals: List[str]
    functions: List[IRFunction]

    def function(self, name: str) -> Optional[IRFunction]:
        for f in self.functions:
            if f.name == name:
                return f
        return None

    def format(self) -> str:
        out = []
        if self.globals:
            out.append("globals: " + ", ".join(self.globals))
            out.append("")
        for f in self.functions:
            out.append(f"function {f.name}({', '.join(f.params)}) -> {f.ret_type}:")
            for ins in f.body:
                out.append(f"  {ins}" if ins.op == "label" else f"    {ins}")
            out.append("")
        return "\n".join(out).rstrip() + "\n"

    def instruction_count(self) -> int:
        return sum(1 for f in self.functions for i in f.body if i.op != "label")
