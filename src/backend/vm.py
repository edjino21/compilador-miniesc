# MiniESC · Proyecto integrador de Compiladores (ESCOM-IPN, 5CV4)
# Autores: Isaac Cocoletzi Bautista, Edgar Correa Cano, Diego Emilio De la Rosa Gamiño, Oscar Moreno Juarez
"""Simulador de la máquina de pila EduStack.

Carga el ensamblador textual generado por CodeGenerator, resuelve etiquetas
y ejecuta. Aritmética de 32 bits con signo (src/common/ints.py).
"""
import json
import re
import sys
from typing import Dict, List, Optional, TextIO, Tuple

from src.common.ints import INT_MAX, INT_MIN, idiv, imod, wrap32

MAX_CALL_DEPTH = 10_000
NO_ARG = {"POP", "ADD", "SUB", "MUL", "DIV", "MOD", "NEG", "NOT", "LT", "LE", "GT", "GE", "EQ",
          "NE", "RET", "RETV", "PRINT_INT", "PRINT_BOOL", "PRINT_SP", "PRINT_NL", "READ", "HALT"}
INT_ARG = {"PUSH", "LOAD", "STORE", "GLOAD", "GSTORE", "PRINT_STR"}
LABEL_ARG = {"JMP", "JZ", "JNZ"}


class VMError(Exception):
    """Error de ejecución (división entre cero, desbordamiento, entrada inválida...)."""


class AsmError(Exception):
    pass


class VM:
    def __init__(self, asm: str, stdin: Optional[str] = None, out: Optional[TextIO] = None,
                 max_steps: int = 20_000_000, trace: Optional[TextIO] = None) -> None:
        self.out = out if out is not None else sys.stdout
        self.max_steps = max_steps
        self.trace = trace
        self.input_tokens: List[str] = (stdin if stdin is not None else "").split()
        self.input_pos = 0
        self.stdin_stream = sys.stdin if stdin is None else None
        self.strings: Dict[int, str] = {}
        self.n_globals = 0
        self.code: List[Tuple[str, object]] = []
        self.funcs: Dict[str, Tuple[int, int, int]] = {}  # nombre -> (pc, nparams, nlocals)
        self._assemble(asm)

    # ---------------------------------------------------------------- ensamblado
    def _assemble(self, asm: str) -> None:
        raw: List[Tuple[int, str, str]] = []  # (nº línea, op, arg-texto)
        labels: Dict[str, int] = {}
        pending_funcs: List[Tuple[str, int, int, int]] = []
        for ln, line in enumerate(asm.splitlines(), 1):
            s = line.strip()
            if not s or s.startswith(";"):
                continue
            if s.startswith(".string"):
                m = re.match(r'^\.string\s+(\d+)\s+(".*")\s*(;.*)?$', s)
                if not m:
                    raise AsmError(f"línea {ln}: .string mal formado")
                self.strings[int(m.group(1))] = json.loads(m.group(2))
                continue
            s = s.split(";", 1)[0].strip()
            if s.startswith(".global"):
                self.n_globals += 1
                continue
            if s.startswith(".func"):
                _, name, np_, nl = s.split()
                pending_funcs.append((name, len(raw), int(np_), int(nl)))
                continue
            if s.endswith(":"):
                labels[s[:-1]] = len(raw)
                continue
            parts = s.split()
            raw.append((ln, parts[0], parts[1] if len(parts) > 1 else ""))
            if parts[0] == "CALL":
                raw[-1] = (ln, "CALL", f"{parts[1]} {parts[2]}")

        # Prelude: __init (si existe) -> main -> HALT. Se ubica en las posiciones 0..2.
        offset = 3
        for name, pc, np_, nl in pending_funcs:
            self.funcs[name] = (pc + offset, np_, nl)
        if "main" not in self.funcs:
            raise AsmError("el programa objeto no tiene función 'main'")

        prelude: List[Tuple[str, object]] = []
        if "__init" in self.funcs:
            prelude.append(("CALL", ("__init", 0)))
        else:
            prelude.append(("NOP", None))
        prelude.append(("CALL", ("main", 0)))
        prelude.append(("HALT", None))
        self.code = prelude
        for ln, op, arg in raw:
            if op in NO_ARG:
                self.code.append((op, None))
            elif op in INT_ARG:
                self.code.append((op, int(arg)))
            elif op in LABEL_ARG:
                if arg not in labels:
                    raise AsmError(f"línea {ln}: etiqueta '{arg}' no definida")
                self.code.append((op, labels[arg] + offset))
            elif op == "CALL":
                fname, n = arg.split()
                if fname not in self.funcs:
                    raise AsmError(f"línea {ln}: función '{fname}' no definida")
                self.code.append((op, (fname, int(n))))
            else:
                raise AsmError(f"línea {ln}: instrucción desconocida '{op}'")

    # ------------------------------------------------------------------ entrada
    def _read_int(self) -> int:
        if self.stdin_stream is not None:
            self.input_tokens = self.stdin_stream.read().split()
            self.stdin_stream = None
        if self.input_pos >= len(self.input_tokens):
            raise VMError("read: no hay más datos de entrada")
        tok = self.input_tokens[self.input_pos]
        self.input_pos += 1
        try:
            v = int(tok)
        except ValueError:
            raise VMError(f"read: '{tok}' no es un entero válido")
        if not (INT_MIN <= v <= INT_MAX):
            raise VMError(f"read: {tok} está fuera del rango de 32 bits")
        return v

    # ---------------------------------------------------------------- ejecución
    def run(self) -> None:
        code = self.code
        write = self.out.write
        stack: List[int] = []
        frames: List[Tuple[int, List[int]]] = []
        locals_: List[int] = []
        globals_ = [0] * self.n_globals
        pc = 0
        steps = 0
        push = stack.append
        pop = stack.pop
        while True:
            op, arg = code[pc]
            if self.trace is not None:
                self.trace.write(f"{pc:04d} {op:<10} {'' if arg is None else arg!s:<12} "
                                 f"pila={stack[-4:]}\n")
            pc += 1
            steps += 1
            if steps > self.max_steps:
                raise VMError(f"se excedió el límite de {self.max_steps} instrucciones "
                              f"(¿bucle infinito?)")
            try:
                if op == "PUSH":
                    push(arg)
                elif op == "LOAD":
                    push(locals_[arg])
                elif op == "STORE":
                    locals_[arg] = pop()
                elif op == "GLOAD":
                    push(globals_[arg])
                elif op == "GSTORE":
                    globals_[arg] = pop()
                elif op == "ADD":
                    b = pop()
                    push(wrap32(pop() + b))
                elif op == "SUB":
                    b = pop()
                    push(wrap32(pop() - b))
                elif op == "MUL":
                    b = pop()
                    push(wrap32(pop() * b))
                elif op == "DIV":
                    b = pop()
                    a = pop()
                    if b == 0:
                        raise VMError("división entre cero")
                    push(idiv(a, b))
                elif op == "MOD":
                    b = pop()
                    a = pop()
                    if b == 0:
                        raise VMError("módulo entre cero")
                    push(imod(a, b))
                elif op == "NEG":
                    push(wrap32(-pop()))
                elif op == "NOT":
                    push(1 if pop() == 0 else 0)
                elif op == "LT":
                    b = pop()
                    push(1 if pop() < b else 0)
                elif op == "LE":
                    b = pop()
                    push(1 if pop() <= b else 0)
                elif op == "GT":
                    b = pop()
                    push(1 if pop() > b else 0)
                elif op == "GE":
                    b = pop()
                    push(1 if pop() >= b else 0)
                elif op == "EQ":
                    b = pop()
                    push(1 if pop() == b else 0)
                elif op == "NE":
                    b = pop()
                    push(1 if pop() != b else 0)
                elif op == "JMP":
                    pc = arg
                elif op == "JZ":
                    if pop() == 0:
                        pc = arg
                elif op == "JNZ":
                    if pop() != 0:
                        pc = arg
                elif op == "CALL":
                    fname, n = arg
                    fpc, nparams, nlocals = self.funcs[fname]
                    if len(frames) >= MAX_CALL_DEPTH:
                        raise VMError(f"desbordamiento de pila: más de {MAX_CALL_DEPTH} "
                                      f"llamadas anidadas (recursión sin fin)")
                    new_locals = [0] * nlocals
                    for i in range(n - 1, -1, -1):
                        new_locals[i] = pop()
                    frames.append((pc, locals_))
                    locals_ = new_locals
                    pc = fpc
                elif op == "RET":
                    v = pop()
                    pc, locals_ = frames.pop()
                    push(v)
                elif op == "RETV":
                    pc, locals_ = frames.pop()
                elif op == "POP":
                    pop()
                elif op == "PRINT_INT":
                    write(str(pop()))
                elif op == "PRINT_BOOL":
                    write("true" if pop() != 0 else "false")
                elif op == "PRINT_STR":
                    write(self.strings[arg])
                elif op == "PRINT_SP":
                    write(" ")
                elif op == "PRINT_NL":
                    write("\n")
                elif op == "READ":
                    push(self._read_int())
                elif op == "NOP":
                    pass
                elif op == "HALT":
                    return
            except IndexError:
                raise VMError(f"error interno de la máquina en la instrucción {pc - 1} ({op})")


def run_asm(asm: str, stdin: Optional[str] = None, **kw) -> str:
    """Utilidad: ejecuta y devuelve la salida como texto."""
    import io
    buf = io.StringIO()
    VM(asm, stdin=stdin if stdin is not None else "", out=buf, **kw).run()
    return buf.getvalue()
