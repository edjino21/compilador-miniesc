# MiniESC · Proyecto integrador de Compiladores (ESCOM-IPN, 5CV4)
# Autores: Isaac Cocoletzi Bautista, Edgar Correa Cano, Diego Emilio De la Rosa Gamiño, Oscar Moreno Juarez
import glob
import io
import os
import unittest

from src.backend import VM
from src.pipeline import compile_source

HERE = os.path.dirname(__file__)


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


class TestValidPrograms(unittest.TestCase):
    """Cada caso: programa .esc, salida esperada .out y (opcional) entrada .in.
    Se exige la salida esperada con -O0 y con -O1."""


def _make_valid(path):
    base = os.path.splitext(path)[0]

    def test(self):
        src = read(path)
        stdin = read(base + ".in") if os.path.exists(base + ".in") else ""
        expected = read(base + ".out")
        for opt in (0, 1):
            with self.subTest(opt=opt):
                res = compile_source(src, opt)
                self.assertTrue(res.ok, [d.format() for d in res.reporter.errors])
                out = io.StringIO()
                VM(res.asm, stdin=stdin, out=out).run()
                self.assertEqual(out.getvalue(), expected)
    return test


for _p in sorted(glob.glob(os.path.join(HERE, "cases", "*.esc"))):
    setattr(TestValidPrograms, "test_" + os.path.basename(_p)[:-4], _make_valid(_p))


class TestInvalidPrograms(unittest.TestCase):
    """Cada caso inválido declara en .expect los códigos de error esperados, en orden de posición."""


def _make_invalid(path):
    base = os.path.splitext(path)[0]

    def test(self):
        res = compile_source(read(path), 1)
        self.assertFalse(res.ok)
        got = [d.code for d in res.reporter.sorted() if d.severity == "error"]
        self.assertEqual(got, read(base + ".expect").split())
        self.assertIsNone(res.asm, "no debe generarse código objetivo si hay errores")
    return test


for _p in sorted(glob.glob(os.path.join(HERE, "invalid", "*.esc"))):
    setattr(TestInvalidPrograms, "test_" + os.path.basename(_p)[:-4], _make_invalid(_p))


if __name__ == "__main__":
    unittest.main()
