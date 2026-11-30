# MiniESC · Proyecto integrador de Compiladores (ESCOM-IPN, 5CV4)
# Autores: Isaac Cocoletzi Bautista, Edgar Correa Cano, Diego Emilio De la Rosa Gamiño, Oscar Moreno Juarez
"""Optimizador del IR (nivel -O1).

Transformaciones, todas locales a una función y semánticamente neutras:

 1. Plegado de constantes            2 * 3          -> 6
 2. Propagación de constantes/copias dentro de un bloque básico
 3. Simplificaciones algebraicas     x + 0, x * 1, x - x, x * 0 ...
 4. Reducción de fuerza              x * 2          -> x + x
 5. Plegado de saltos condicionales  ifFalse 0 goto L -> goto L
 6. Eliminación de código inalcanzable, etiquetas sin uso y saltos al
    siguiente punto
 7. Eliminación de código muerto     asignaciones a variables que nunca se leen
 8. Fusión de temporales             t = a + b ; x = t   ->  x = a + b

Argumento de corrección (detallado en el documento técnico):
* El plegado usa la misma aritmética de 32 bits que la VM (src/common/ints.py).
* No se pliega ni se elimina una división/módulo cuyo divisor no sea una
  constante distinta de cero: podría ser un error en tiempo de ejecución que
  el programa original sí produce.
* La propagación solo vive dentro de un bloque básico: al llegar a una
  etiqueta se olvida todo (hay más de un camino de entrada) y tras una
  llamada se olvidan las globales (la función llamada puede modificarlas).
* El código muerto se decide con un conteo de usos global a la función
  (conservador: ignora el orden), y nunca se eliminan escrituras a globales,
  llamadas ni lecturas (`read` consume entrada).
"""
from collections import Counter
from typing import Dict, List, Optional, Tuple

from src.common.ints import idiv, imod, wrap32
from src.ir.instructions import BINARY, IRFunction, IRProgram, Instr, PURE_DEF, UNARY


def fold_binary(op: str, a: int, b: int) -> Optional[int]:
    """Valor de `a op b` o None si no es seguro plegar (división entre cero)."""
    if op == "add":
        return wrap32(a + b)
    if op == "sub":
        return wrap32(a - b)
    if op == "mul":
        return wrap32(a * b)
    if op == "div":
        return None if b == 0 else idiv(a, b)
    if op == "mod":
        return None if b == 0 else imod(a, b)
    return {"lt": a < b, "le": a <= b, "gt": a > b, "ge": a >= b,
            "eq": a == b, "ne": a != b}[op] and 1 or 0


class Optimizer:
    def __init__(self, program: IRProgram) -> None:
        self.prog = program
        self.globals = set(program.globals)
        self.stats: Counter = Counter()

    # ----------------------------------------------------------------- driver
    def optimize(self) -> Tuple[IRProgram, Counter]:
        funcs = []
        for f in self.prog.functions:
            body = list(f.body)
            for _ in range(50):  # punto fijo (acotado por seguridad)
                before = [str(i) for i in body]
                body = self.local_fold(body)
                body = self.cleanup_control_flow(body)
                body = self.coalesce_temps(body)
                body = self.dead_code(body)
                if [str(i) for i in body] == before:
                    break
            funcs.append(IRFunction(f.name, list(f.params), f.ret_type, body))
        return IRProgram(list(self.prog.globals), funcs), self.stats

    # ------------------------------------------- 1-5: plegado y propagación local
    def local_fold(self, body: List[Instr]) -> List[Instr]:
        env: Dict[str, object] = {}  # nombre -> constante int | nombre de variable equivalente
        out: List[Instr] = []

        def kill(name: str) -> None:
            env.pop(name, None)
            for k in [k for k, v in env.items() if v == name]:
                del env[k]

        def kill_globals() -> None:
            for k in [k for k, v in env.items() if k in self.globals or v in self.globals]:
                del env[k]

        def resolve(o):
            if isinstance(o, str) and o in env:
                self.stats["operandos_propagados"] += 1
                return env[o]
            return o

        for ins in body:
            if ins.op == "label":
                env.clear()
                out.append(ins)
                continue
            ins = ins.map_uses(resolve)
            op = ins.op

            if op in BINARY:
                ins = self.simplify_binary(ins)
                op = ins.op
            elif op in UNARY and isinstance(ins.a, int):
                val = wrap32(-ins.a) if op == "neg" else (1 if ins.a == 0 else 0)
                self.stats["constantes_plegadas"] += 1
                ins = Instr("assign", ins.dst, val)
                op = "assign"

            if op in ("jz", "jnz"):
                if isinstance(ins.a, int):
                    taken = (ins.a == 0) if op == "jz" else (ins.a != 0)
                    self.stats["saltos_plegados"] += 1
                    if taken:
                        out.append(Instr("jump", a=ins.b))
                        env.clear()
                    continue  # si no se toma, la instrucción desaparece
                out.append(ins)
                continue
            if op in ("jump", "ret"):
                out.append(ins)
                env.clear()
                continue
            if op == "assign":
                if ins.a == ins.dst:
                    self.stats["asignaciones_triviales"] += 1
                    continue
                kill(ins.dst)
                env[ins.dst] = ins.a
                out.append(ins)
                continue
            if op == "call":
                kill_globals()
                if ins.dst:
                    kill(ins.dst)
            elif ins.defines():
                kill(ins.dst)
            out.append(ins)
        return out

    def simplify_binary(self, ins: Instr) -> Instr:
        op, a, b, d = ins.op, ins.a, ins.b, ins.dst
        if isinstance(a, int) and isinstance(b, int):
            v = fold_binary(op, a, b)
            if v is not None:
                self.stats["constantes_plegadas"] += 1
                return Instr("assign", d, v)
            return ins

        def to(x, counter="simplificaciones_algebraicas"):
            self.stats[counter] += 1
            return Instr("assign", d, x)

        if op == "add":
            if a == 0:
                return to(b)
            if b == 0:
                return to(a)
        elif op == "sub":
            if b == 0:
                return to(a)
            if a == b:
                return to(0)
        elif op == "mul":
            if a == 0 or b == 0:
                return to(0)
            if a == 1:
                return to(b)
            if b == 1:
                return to(a)
            if b == 2:
                self.stats["reducciones_de_fuerza"] += 1
                return Instr("add", d, a, a)
            if a == 2:
                self.stats["reducciones_de_fuerza"] += 1
                return Instr("add", d, b, b)
        elif op == "div":
            if b == 1:
                return to(a)
        elif op == "mod":
            if b == 1:
                return to(0)
        elif a == b and isinstance(a, str):  # comparaciones de una variable consigo misma
            if op in ("eq", "le", "ge"):
                return to(1)
            if op in ("ne", "lt", "gt"):
                return to(0)
        return ins

    # ------------------------------------------------ 6: control de flujo
    def cleanup_control_flow(self, body: List[Instr]) -> List[Instr]:
        # (a) código inalcanzable: tras jump/ret hasta la siguiente etiqueta
        out: List[Instr] = []
        dead = False
        for ins in body:
            if ins.op == "label":
                dead = False
            if dead:
                self.stats["instrucciones_inalcanzables"] += 1
                continue
            out.append(ins)
            if ins.op in ("jump", "ret"):
                dead = True
        # (b) saltos al punto inmediatamente siguiente
        res: List[Instr] = []
        for i, ins in enumerate(out):
            if ins.op in ("jump", "jz", "jnz"):
                target = ins.a if ins.op == "jump" else ins.b
                j = i + 1
                while j < len(out) and out[j].op == "label":
                    if out[j].a == target:
                        break
                    j += 1
                if j < len(out) and out[j].op == "label" and out[j].a == target:
                    self.stats["saltos_redundantes"] += 1
                    continue
            res.append(ins)
        # (c) etiquetas a las que nadie salta
        used = set()
        for ins in res:
            if ins.op == "jump":
                used.add(ins.a)
            elif ins.op in ("jz", "jnz"):
                used.add(ins.b)
        final = []
        for ins in res:
            if ins.op == "label" and ins.a not in used:
                self.stats["etiquetas_eliminadas"] += 1
                continue
            final.append(ins)
        return final

    # -------------------------------------------- 8: fusión de temporales
    def coalesce_temps(self, body: List[Instr]) -> List[Instr]:
        uses = Counter(u for ins in body for u in ins.uses())
        defs = Counter(ins.defines() for ins in body if ins.defines())
        out: List[Instr] = []
        i = 0
        while i < len(body):
            ins = body[i]
            nxt = body[i + 1] if i + 1 < len(body) else None
            d = ins.defines()
            if (nxt is not None and d and d.startswith("%") and nxt.op == "assign"
                    and nxt.a == d and uses[d] == 1 and defs[d] == 1
                    and (ins.op in PURE_DEF or ins.op == "call")):
                merged = Instr(ins.op, nxt.dst, ins.a, ins.b)
                self.stats["temporales_fusionados"] += 1
                out.append(merged)
                i += 2
                continue
            out.append(ins)
            i += 1
        return out

    # ------------------------------------------------ 7: código muerto
    def dead_code(self, body: List[Instr]) -> List[Instr]:
        uses = Counter(u for ins in body for u in ins.uses())
        out: List[Instr] = []
        for ins in body:
            d = ins.defines()
            if d and d not in self.globals and uses[d] == 0:
                if ins.op in PURE_DEF:
                    if ins.op in ("div", "mod") and not (isinstance(ins.b, int) and ins.b != 0):
                        out.append(ins)  # podría fallar en ejecución: se conserva
                        continue
                    self.stats["codigo_muerto_eliminado"] += 1
                    continue
                if ins.op == "call":
                    self.stats["resultados_de_llamada_descartados"] += 1
                    out.append(Instr("call", None, ins.a, ins.b))
                    continue
            out.append(ins)
        return out


def optimize(program: IRProgram) -> Tuple[IRProgram, Counter]:
    return Optimizer(program).optimize()
