# MiniESC · Proyecto integrador de Compiladores (ESCOM-IPN, 5CV4)
# Autores: Isaac Cocoletzi Bautista, Edgar Correa Cano, Diego Emilio De la Rosa Gamiño, Oscar Moreno Juarez
import io
import unittest

from src.backend import AsmError, VM, VMError
from tests.helpers import compile_ok, in_main, run


class TestVMRuntime(unittest.TestCase):
    def test_division_by_zero(self):
        with self.assertRaises(VMError) as cm:
            run(in_main("int z = 0; print(1 / z);"))
        self.assertIn("cero", str(cm.exception))

    def test_modulo_by_zero(self):
        with self.assertRaises(VMError):
            run(in_main("int z = 0; print(1 % z);"))

    def test_infinite_recursion_detected(self):
        src = "func int f(int n) { return f(n + 1); }\n" + in_main("print(f(0));")
        with self.assertRaises(VMError) as cm:
            run(src)
        self.assertIn("desbordamiento", str(cm.exception))

    def test_step_limit(self):
        with self.assertRaises(VMError):
            run(in_main("while (true) { }"), max_steps=10_000)

    def test_read_errors(self):
        src = in_main("int x; read(x); print(x);")
        with self.assertRaises(VMError):
            run(src, stdin="")
        with self.assertRaises(VMError):
            run(src, stdin="abc")
        with self.assertRaises(VMError):
            run(src, stdin="99999999999")

    def test_trace_option_writes_something(self):
        res = compile_ok(in_main("print(1);"))
        trace = io.StringIO()
        VM(res.asm, stdin="", out=io.StringIO(), trace=trace).run()
        self.assertIn("PRINT_INT", trace.getvalue())

    def test_bad_assembly_rejected(self):
        with self.assertRaises(AsmError):
            VM(".func main 0 0\n    FOO\n", stdin="")
        with self.assertRaises(AsmError):
            VM(".func main 0 0\n    JMP nada\n    RETV\n", stdin="")

    def test_booleans_print_as_words(self):
        self.assertEqual(run(in_main("print(1 < 2, 2 < 1);")), "true false\n")

    def test_string_with_escapes_and_semicolons(self):
        self.assertEqual(run(in_main(r'print("a;b\tc\"d");')), 'a;b\tc"d\n')

    def test_generated_assembly_shape(self):
        res = compile_ok("int g = 1;\nfunc void main() { print(g); }")
        self.assertIn(".global 0 g", res.asm)
        self.assertIn(".func main 0 0", res.asm)
        self.assertIn("GLOAD", res.asm)
        self.assertIn("PRINT_INT", res.asm)


if __name__ == "__main__":
    unittest.main()
