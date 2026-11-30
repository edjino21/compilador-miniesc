# MiniESC · Proyecto integrador de Compiladores (ESCOM-IPN, 5CV4)
# Autores: Isaac Cocoletzi Bautista, Edgar Correa Cano, Diego Emilio De la Rosa Gamiño, Oscar Moreno Juarez
"""Generación de código objetivo: ensamblador de la máquina de pila EduStack.

Modelo de la máquina (documentado en docs/arquitectura.md):
  * pila de operandos + memoria global + marco de llamada con variables locales
  * cada función tiene `nparams` parámetros que ocupan las ranuras 0..nparams-1
  * convención de llamada: el llamador apila los argumentos de izquierda a
    derecha y ejecuta CALL f n; la función retorna con RET (deja el valor en
    la pila del llamador) o RETV (void)

Cada variable o temporal del IR recibe una ranura fija en el marco de su
función (asignación estática simple, sin reutilización de ranuras).
"""
import json
from typing import Dict, List

from src.ir.instructions import BINARY, IRFunction, IRProgram, Instr

BIN_MNEMONIC = {"add": "ADD", "sub": "SUB", "mul": "MUL", "div": "DIV", "mod": "MOD",
                "lt": "LT", "le": "LE", "gt": "GT", "ge": "GE", "eq": "EQ", "ne": "NE"}


class CodeGenerator:
    def __init__(self, program: IRProgram) -> None:
        self.prog = program
        self.global_index: Dict[str, int] = {g: i for i, g in enumerate(program.globals)}
        self.ret_types = {f.name: f.ret_type for f in program.functions}
        self.strings: List[str] = []
        self.lines: List[str] = []

    def string_id(self, s: str) -> int:
        if s not in self.strings:
            self.strings.append(s)
        return self.strings.index(s)

    def generate(self) -> str:
        bodies = [self.gen_function(f) for f in self.prog.functions]  # llena la tabla de cadenas
        out = ["; Código objetivo EduStack (máquina de pila) generado por MiniESC"]
        for i, s in enumerate(self.strings):
            out.append(f".string {i} {json.dumps(s, ensure_ascii=False)}")
        for name, i in self.global_index.items():
            out.append(f".global {i} {name}")
        out.append("")
        for b in bodies:
            out.extend(b)
            out.append("")
        return "\n".join(out).rstrip() + "\n"

    # ---------------------------------------------------------------- funciones
    def gen_function(self, f: IRFunction) -> List[str]:
        slots: Dict[str, int] = {}
        for p in f.params:
            slots[p] = len(slots)
        for ins in f.body:
            names = ins.uses()
            d = ins.defines()
            if d:
                names.append(d)
            for n in names:
                if n not in slots and n not in self.global_index:
                    slots[n] = len(slots)

        out = [f".func {f.name} {len(f.params)} {len(slots)}"]

        def emit(text: str) -> None:
            out.append("    " + text)

        def push(o) -> None:
            if isinstance(o, int):
                emit(f"PUSH {o}")
            elif o in self.global_index:
                emit(f"GLOAD {self.global_index[o]:<3} ; {o}")
            else:
                emit(f"LOAD {slots[o]:<4} ; {o}")

        def store(name: str) -> None:
            if name in self.global_index:
                emit(f"GSTORE {self.global_index[name]:<2} ; {name}")
            else:
                emit(f"STORE {slots[name]:<3} ; {name}")

        for ins in f.body:
            op = ins.op
            if op == "label":
                out.append(f"{ins.a}:")
            elif op == "assign":
                push(ins.a)
                store(ins.dst)
            elif op in BINARY:
                push(ins.a)
                push(ins.b)
                emit(BIN_MNEMONIC[op])
                store(ins.dst)
            elif op == "neg":
                push(ins.a)
                emit("NEG")
                store(ins.dst)
            elif op == "not":
                push(ins.a)
                emit("NOT")
                store(ins.dst)
            elif op == "jump":
                emit(f"JMP {ins.a}")
            elif op in ("jz", "jnz"):
                push(ins.a)
                emit(f"{'JZ' if op == 'jz' else 'JNZ'} {ins.b}")
            elif op == "param":
                push(ins.a)
            elif op == "call":
                emit(f"CALL {ins.a} {ins.b}")
                if ins.dst:
                    store(ins.dst)
                elif self.ret_types[ins.a] != "void":
                    emit("POP")  # resultado descartado
            elif op == "ret":
                if ins.a is None:
                    emit("RETV")
                else:
                    push(ins.a)
                    emit("RET")
            elif op == "print_int":
                push(ins.a)
                emit("PRINT_INT")
            elif op == "print_bool":
                push(ins.a)
                emit("PRINT_BOOL")
            elif op == "print_str":
                emit(f"PRINT_STR {self.string_id(ins.a)}")
            elif op == "print_sp":
                emit("PRINT_SP")
            elif op == "print_nl":
                emit("PRINT_NL")
            elif op == "read":
                emit("READ")
                store(ins.dst)
            else:
                raise ValueError(f"operación de IR desconocida: {op}")
        return out
