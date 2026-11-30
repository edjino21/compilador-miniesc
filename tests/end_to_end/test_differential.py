# MiniESC · Proyecto integrador de Compiladores (ESCOM-IPN, 5CV4)
# Autores: Isaac Cocoletzi Bautista, Edgar Correa Cano, Diego Emilio De la Rosa Gamiño, Oscar Moreno Juarez
"""Prueba diferencial: programas aleatorios (semilla fija) deben producir exactamente
la misma salida —o el mismo error de ejecución— con -O0 y con -O1.

Es la evidencia principal de que el optimizador preserva el comportamiento."""
import random
import unittest

from tests.helpers import run_both

CONSTS = [0, 1, 2, 3, -1, 7, 10, 100, 65536, 2147483647, -2147483647]


class Gen:
    def __init__(self, rng):
        self.rng = rng
        self.int_vars = ["a", "b", "c"]
        self.bool_vars = ["p", "q"]
        self.loop_id = 0

    def int_expr(self, d):
        r = self.rng
        if d <= 0 or r.random() < 0.25:
            return str(r.choice(CONSTS)) if r.random() < 0.5 else r.choice(self.int_vars)
        k = r.random()
        if k < 0.55:
            op = r.choice(["+", "-", "*"])
            return f"({self.int_expr(d - 1)} {op} {self.int_expr(d - 1)})"
        if k < 0.7:
            # divisor garantizado distinto de cero: (e % 7 + 8) está en [2, 14]
            op = r.choice(["/", "%"])
            return f"({self.int_expr(d - 1)} {op} ({self.int_expr(d - 1)} % 7 + 8))"
        if k < 0.8:
            return f"(-{self.int_expr(d - 1)})"
        if k < 0.9:
            return f"f({self.int_expr(d - 1)}, {self.int_expr(d - 1)})"
        return f"g()"

    def bool_expr(self, d):
        r = self.rng
        if d <= 0 or r.random() < 0.2:
            return r.choice(["true", "false"] + self.bool_vars)
        k = r.random()
        if k < 0.45:
            op = r.choice(["<", "<=", ">", ">=", "==", "!="])
            return f"({self.int_expr(d - 1)} {op} {self.int_expr(d - 1)})"
        if k < 0.75:
            op = r.choice(["&&", "||"])
            return f"({self.bool_expr(d - 1)} {op} {self.bool_expr(d - 1)})"
        if k < 0.85:
            return f"(!{self.bool_expr(d - 1)})"
        return f"({self.bool_expr(d - 1)} == {self.bool_expr(d - 1)})"

    def stmt(self, d):
        r = self.rng
        k = r.random()
        if k < 0.3:
            return f"{r.choice(self.int_vars)} = {self.int_expr(3)};"
        if k < 0.4:
            return f"{r.choice(self.bool_vars)} = {self.bool_expr(3)};"
        if k < 0.6:
            return f"print({self.int_expr(3)}, {self.bool_expr(2)});"
        if k < 0.65:
            return "tick = tick + 1;"
        if d <= 0:
            return f"print({self.int_expr(2)});"
        if k < 0.8:
            els = f" else {{ {self.block(d - 1)} }}" if r.random() < 0.6 else ""
            return f"if ({self.bool_expr(3)}) {{ {self.block(d - 1)} }}{els}"
        self.loop_id += 1
        i = f"i{self.loop_id}"
        n = r.randint(0, 4)
        return f"int {i} = 0; while ({i} < {n}) {{ {self.block(d - 1)} {i} = {i} + 1; }}"

    def block(self, d):
        return " ".join(self.stmt(d) for _ in range(self.rng.randint(1, 3)))

    def program(self):
        r = self.rng
        inits = " ".join(f"{v} = {self.int_expr(2)};" for v in self.int_vars)
        return f"""
int tick = 0;
func int f(int x, int y) {{ tick = tick + 1; return x - y * 2; }}
func int g() {{ tick = tick + 3; return tick; }}
func void main() {{
    int a; int b; int c; bool p; bool q;
    {inits}
    p = {self.bool_expr(2)}; q = {self.bool_expr(2)};
    {self.block(3)}
    {self.block(3)}
    print(a, b, c, p, q, tick);
}}
"""


class TestDifferential(unittest.TestCase):
    def test_random_programs_same_output_with_and_without_optimizer(self):
        for seed in range(250):
            src = Gen(random.Random(seed)).program()
            with self.subTest(seed=seed):
                run_both(src)

    def test_generator_produces_nontrivial_programs(self):
        outs = {str(run_both(Gen(random.Random(s)).program())) for s in range(20)}
        self.assertGreater(len(outs), 10)


if __name__ == "__main__":
    unittest.main()
