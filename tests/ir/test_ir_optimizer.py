# MiniESC · Proyecto integrador de Compiladores (ESCOM-IPN, 5CV4)
# Autores: Isaac Cocoletzi Bautista, Edgar Correa Cano, Diego Emilio De la Rosa Gamiño, Oscar Moreno Juarez
import os
import unittest

from src.backend import VMError
from tests.helpers import compile_ok, in_main, ir_lines, run, run_both


class TestIRGeneration(unittest.TestCase):
    def test_arithmetic_three_address(self):
        lines = ir_lines(in_main("int a = 1 + 2 * 3; print(a);"), opt=0)
        self.assertEqual(lines[:4], ["%t1 = 2 * 3", "%t2 = 1 + %t1", "a = %t2", "print_int a"])

    def test_if_else_labels(self):
        lines = ir_lines(in_main("int x; read(x); if (x > 0) print(1); else print(2);"), opt=0)
        self.assertIn("ifFalse %t1 goto L2", lines)
        self.assertEqual(sum(1 for l in lines if l.startswith("goto")), 1)
        self.assertEqual(sum(1 for l in lines if l.endswith(":")), 2)

    def test_while_loop_shape(self):
        lines = ir_lines(in_main("int i = 0; while (i < 3) { i = i + 1; } print(i);"), opt=0)
        self.assertEqual(lines[0], "i = 0")
        self.assertEqual(lines[1], "L1:")
        self.assertIn("goto L1", lines)

    def test_call_emits_params_then_call(self):
        src = "func int f(int a, int b) { return a + b; }\n" + in_main("print(f(1, 2));")
        lines = ir_lines(src, opt=0)
        i = lines.index("param 1")
        self.assertEqual(lines[i:i + 3], ["param 1", "param 2", "%t1 = call f, 2"])

    def test_locals_get_unique_names_when_shadowing(self):
        lines = ir_lines(in_main("int x = 1; { int x = 2; print(x); } print(x);"), opt=0)
        self.assertIn("x.1 = 2", lines)
        self.assertIn("print_int x.1", lines)

    def test_globals_initializer_function(self):
        res = compile_ok("int g = 5;\nfunc void main() { print(g); }", opt=0)
        self.assertIsNotNone(res.ir.function("__init"))
        self.assertEqual(res.ir.globals, ["g"])


class TestShortCircuitAndOrder(unittest.TestCase):
    PRELUDE = 'func bool boom() { print("boom"); return true; }\n'

    def test_and_skips_right_operand(self):
        out = run_both(self.PRELUDE + in_main("bool r = false && boom(); print(r);"))
        self.assertEqual(out, "false\n")

    def test_or_skips_right_operand(self):
        out = run_both(self.PRELUDE + in_main("bool r = true || boom(); print(r);"))
        self.assertEqual(out, "true\n")

    def test_and_evaluates_right_when_needed(self):
        out = run_both(self.PRELUDE + in_main("bool r = true && boom(); print(r);"))
        self.assertEqual(out, "boom\ntrue\n")

    def test_left_to_right_with_global_modified_by_call(self):
        src = """
        int g = 1;
        func int bump() { g = g + 1; return g; }
        func void main() { print(g + bump()); print(g); }
        """
        # g se lee ANTES de la llamada (1) + 2 = 3
        self.assertEqual(run_both(src), "3\n2\n")

    def test_left_to_right_in_call_arguments(self):
        src = """
        int g = 1;
        func int bump() { g = g + 1; return g; }
        func int pair(int a, int b) { return a * 10 + b; }
        func void main() { print(pair(g, bump())); }
        """
        self.assertEqual(run_both(src), "12\n")


class TestOptimizations(unittest.TestCase):
    def test_constant_folding(self):
        lines = ir_lines(in_main("print(2 * 3 + 4);"))
        self.assertEqual(lines[0], "print_int 10")

    def test_constant_propagation_and_folding_chain(self):
        lines = ir_lines(in_main("int a = 2 * 3 + 4; int b = a * 2; print(b);"))
        self.assertEqual(lines[0], "print_int 20")

    def test_copy_propagation(self):
        lines = ir_lines(in_main("int x; read(x); int y = x; int z = y; print(z);"))
        self.assertIn("print_int x", lines)

    def test_algebraic_identities(self):
        lines = ir_lines(in_main("int x; read(x); print(x * 1 + 0); print(x - x); print(x * 0);"))
        self.assertEqual([l for l in lines if l.startswith("print_int")],
                         ["print_int x", "print_int 0", "print_int 0"])

    def test_strength_reduction(self):
        lines = ir_lines(in_main("int x; read(x); print(x * 2);"))
        self.assertTrue(any("x + x" in l for l in lines))
        self.assertFalse(any("*" in l for l in lines))

    def test_constant_branch_folded_and_dead_branch_removed(self):
        lines = ir_lines(in_main("if (1 < 2) print(1); else print(2);"))
        self.assertFalse(any(l.startswith("ifFalse") or l.startswith("goto") for l in lines))
        self.assertIn("print_int 1", lines)
        self.assertNotIn("print_int 2", lines)

    def test_false_branch_removed(self):
        lines = ir_lines(in_main("if (false) print(1); print(2);"))
        self.assertNotIn("print_int 1", lines)

    def test_dead_assignment_removed(self):
        lines = ir_lines(in_main("int x; read(x); int u = x * 100; print(x);"))
        self.assertFalse(any("* 100" in l for l in lines))

    def test_temp_coalescing(self):
        # `i = i + 1` genera `%t = i + 1; i = %t`; el temporal se usa una sola vez y se fusiona.
        res = compile_ok(in_main("int i = 0; while (i < 3) { i = i + 1; } print(i);"))
        self.assertGreater(res.opt_stats["temporales_fusionados"], 0)
        self.assertIn("i = i + 1", [str(i) for i in res.ir_opt.function("main").body])

    def test_instruction_count_decreases(self):
        root = os.path.join(os.path.dirname(__file__), "..", "..")
        with open(os.path.join(root, "examples", "optimizacion.esc"), encoding="utf-8") as f:
            src = f.read()
        res = compile_ok(src)
        self.assertLess(res.ir_opt.instruction_count(), res.ir.instruction_count())

    def test_unreachable_after_return_removed(self):
        src = "func int f() { return 1; }\n" + in_main("print(f());")
        res = compile_ok(src)
        body = [str(i) for i in res.ir_opt.function("f").body]
        self.assertEqual(body, ["return 1"])


class TestOptimizationSafety(unittest.TestCase):
    def test_overflow_wraps_like_vm(self):
        self.assertEqual(run_both(in_main("print(2147483647 + 1);")), "-2147483648\n")
        self.assertEqual(run_both(in_main("print(-2147483647 - 2);")), "2147483647\n")

    def test_division_truncates_toward_zero(self):
        out = run_both(in_main("print(-7 / 2, -7 % 2, 7 / -2, 7 % -2);"))
        self.assertEqual(out, "-3 -1 -3 1\n")

    def test_division_by_zero_still_traps_when_unused(self):
        src = in_main("int z = 0; int q = 5 / z;")
        for opt in (0, 1):
            with self.assertRaises(VMError):
                run(src, opt=opt)

    def test_global_not_folded_across_call(self):
        src = """
        int g;
        func void set() { g = 7; }
        func void main() { g = 5; set(); print(g); }
        """
        self.assertEqual(run_both(src), "7\n")

    def test_propagation_does_not_cross_loop_labels(self):
        self.assertEqual(run_both(in_main("int i = 0; while (i < 3) { i = i + 1; } print(i);")), "3\n")

    def test_stores_to_globals_are_never_removed(self):
        src = """
        int g;
        func void touch() { g = 41; g = g + 1; }
        func void main() { touch(); print(g); }
        """
        self.assertEqual(run_both(src), "42\n")

    def test_discarded_call_result_keeps_side_effects(self):
        src = 'func int f() { print("efecto"); return 1; }\n' + in_main("f();")
        self.assertEqual(run_both(src), "efecto\n")

    def test_read_not_removed_even_if_value_unused(self):
        src = in_main("int a; int b; read(a); read(b); print(b);")
        self.assertEqual(run_both(src, stdin="5 9"), "9\n")


if __name__ == "__main__":
    unittest.main()
