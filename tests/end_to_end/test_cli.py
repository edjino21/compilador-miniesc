# MiniESC · Proyecto integrador de Compiladores (ESCOM-IPN, 5CV4)
# Autores: Isaac Cocoletzi Bautista, Edgar Correa Cano, Diego Emilio De la Rosa Gamiño, Oscar Moreno Juarez
"""Pruebas de la línea de comandos y de casos límite de archivos (Windows: BOM y CRLF)."""
import contextlib
import io
import os
import tempfile
import unittest

import src
from src.main import main
from tests.helpers import run


def cli(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(list(argv))
        except SystemExit as e:  # --version / error de argparse
            code = e.code
    return code, out.getvalue(), err.getvalue()


class TestCLI(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def write(self, name, data: bytes):
        path = os.path.join(self.tmp.name, name)
        with open(path, "wb") as f:
            f.write(data)
        return path

    def test_authors_are_embedded(self):
        self.assertEqual(len(src.__authors__), 4)
        code, out, _ = cli("--version")
        self.assertEqual(code, 0)
        for name in src.__authors__:
            self.assertIn(name, " ".join(out.split()))

    def test_file_with_bom_compiles(self):
        path = self.write("bom.esc", b"\xef\xbb\xbffunc void main() { print(1); }\n")
        code, out, err = cli(path, "--run", "-o", os.path.join(self.tmp.name, "o.asm"))
        self.assertEqual((code, out), (0, "1\n"))

    def test_file_with_crlf_compiles(self):
        path = self.write("crlf.esc", b"func void main() {\r\n  int x = 2;\r\n  print(x * 21);\r\n}\r\n")
        code, out, _ = cli(path, "--run", "-o", os.path.join(self.tmp.name, "o.asm"))
        self.assertEqual((code, out), (0, "42\n"))

    def test_exit_codes(self):
        ok = self.write("ok.esc", b"func void main() { }\n")
        bad = self.write("bad.esc", b"func void main() { int x = ; }\n")
        run_err = self.write("rt.esc", b"func void main() { int z = 0; print(1 / z); }\n")
        o = os.path.join(self.tmp.name, "o.asm")
        self.assertEqual(cli(ok, "-o", o)[0], 0)
        self.assertEqual(cli(bad, "-o", o)[0], 1)
        self.assertEqual(cli(os.path.join(self.tmp.name, "nada.esc"))[0], 2)
        self.assertEqual(cli(run_err, "--run", "-o", o)[0], 3)

    def test_no_object_file_when_errors(self):
        bad = self.write("bad.esc", b"func void main() { x = 1; }\n")
        o = os.path.join(self.tmp.name, "o.asm")
        cli(bad, "-o", o)
        self.assertFalse(os.path.exists(o))

    def test_emit_writes_all_artifacts(self):
        ok = self.write("ok.esc", b"func void main() { print(1 + 2); }\n")
        d = os.path.join(self.tmp.name, "art")
        code, _, _ = cli(ok, "--emit", d, "-o", os.path.join(self.tmp.name, "o.asm"))
        self.assertEqual(code, 0)
        self.assertEqual(sorted(os.listdir(d)),
                         ["ast.txt", "ir.txt", "ir_opt.txt", "program.asm", "symbols.txt", "tokens.txt"])


class TestGlobalsEdgeCases(unittest.TestCase):
    def test_read_into_global_and_initializer_calling_function(self):
        src_ = """
        int g;
        int h = dos();
        func int dos() { return 2; }
        func void main() { read(g); print(g, h); }
        """
        self.assertEqual(run(src_, stdin="7"), "7 2\n")
        self.assertEqual(run(src_, stdin="7", opt=0), "7 2\n")

    def test_empty_main(self):
        self.assertEqual(run("func void main() { }"), "")


if __name__ == "__main__":
    unittest.main()
