# MiniESC · Proyecto integrador de Compiladores (ESCOM-IPN, 5CV4)
# Autores: Isaac Cocoletzi Bautista, Edgar Correa Cano, Diego Emilio De la Rosa Gamiño, Oscar Moreno Juarez
import unittest

from tests.helpers import analyze, codes, in_main


class TestValidPrograms(unittest.TestCase):
    def test_valid_program_has_no_errors(self):
        src = """
        int g = 2;
        func int fact(int n) { if (n <= 1) { return 1; } return n * fact(n - 1); }
        func void main() { int x = fact(g); print(x, x > 3, "ok"); }
        """
        self.assertEqual(codes(src), [])

    def test_forward_reference_and_mutual_recursion(self):
        src = """
        func bool par(int n) { if (n == 0) { return true; } return impar(n - 1); }
        func bool impar(int n) { if (n == 0) { return false; } return par(n - 1); }
        func void main() { print(par(4)); }
        """
        self.assertEqual(codes(src), [])

    def test_shadowing_in_inner_block_is_allowed(self):
        self.assertEqual(codes(in_main("int x = 1; { int x = 2; print(x); } print(x);")), [])

    def test_global_visible_before_its_textual_position_in_functions(self):
        src = "func void main() { print(g); }\nint g = 1;"
        self.assertEqual(codes(src), [])

    def test_while_true_needs_no_return(self):
        self.assertEqual(codes("func int f() { while (true) { } }\nfunc void main() { }"), [])

    def test_if_else_both_return(self):
        src = "func int f(bool b) { if (b) { return 1; } else { return 2; } }\nfunc void main() { }"
        self.assertEqual(codes(src), [])

    def test_calls_as_statements(self):
        src = "func int f() { return 1; }\nfunc void g() { }\nfunc void main() { f(); g(); }"
        self.assertEqual(codes(src), [])


class TestErrorCatalog(unittest.TestCase):
    def test_sem001_undeclared_variable(self):
        self.assertEqual(codes(in_main("x = 1;")), ["SEM001"])

    def test_sem001_use_in_own_initializer(self):
        self.assertEqual(codes(in_main("int x = x;")), ["SEM001"])

    def test_sem001_variable_out_of_scope(self):
        self.assertEqual(codes(in_main("{ int y = 1; } print(y);")), ["SEM001"])

    def test_sem001_undeclared_function(self):
        self.assertEqual(codes(in_main("foo();")), ["SEM001"])

    def test_sem002_redeclaration(self):
        self.assertEqual(codes(in_main("int x; int x;")), ["SEM002"])

    def test_sem002_parameter_vs_local(self):
        self.assertEqual(codes("func void f(int a) { int a; }\nfunc void main() { }"), ["SEM002"])

    def test_sem002_duplicate_function(self):
        self.assertEqual(codes("func void f() { }\nfunc void f() { }\nfunc void main() { }"), ["SEM002"])

    def test_sem003_bad_initialization(self):
        self.assertEqual(codes(in_main("bool b = 1;")), ["SEM003"])

    def test_sem003_bad_assignment(self):
        self.assertEqual(codes(in_main("int x; x = true;")), ["SEM003"])

    def test_sem004_arithmetic_on_bool(self):
        self.assertEqual(codes(in_main("int x = 1 + true;")), ["SEM004"])

    def test_sem004_logic_on_int(self):
        self.assertEqual(codes(in_main("bool b = 1 && 2;")), ["SEM004"])

    def test_sem004_equality_mixed_types(self):
        self.assertEqual(codes(in_main("bool b = 1 == true;")), ["SEM004"])

    def test_sem004_unary(self):
        self.assertEqual(codes(in_main("int x = -true; bool b = !1;")), ["SEM004", "SEM004"])

    def test_sem005_non_boolean_conditions(self):
        self.assertEqual(codes(in_main("if (1) { } while (2) { }")), ["SEM005", "SEM005"])

    def test_sem006_calling_a_variable(self):
        self.assertEqual(codes(in_main("int x; x();")), ["SEM006"])

    def test_sem007_wrong_arity(self):
        src = "func int f(int a) { return a; }\n" + in_main("print(f(1, 2));")
        self.assertEqual(codes(src), ["SEM007"])

    def test_sem008_wrong_argument_type(self):
        src = "func int f(int a) { return a; }\n" + in_main("print(f(true));")
        self.assertEqual(codes(src), ["SEM008"])

    def test_sem009_return_misuse(self):
        self.assertEqual(codes("func int f() { return; }\nfunc void main() { }"), ["SEM009"])
        self.assertEqual(codes("func void f() { return 1; }\nfunc void main() { }"), ["SEM009"])
        self.assertEqual(codes("func int f() { return true; }\nfunc void main() { }"), ["SEM009"])

    def test_sem010_missing_return(self):
        self.assertEqual(codes("func int f(bool b) { if (b) { return 1; } }\nfunc void main() { }"),
                         ["SEM010"])

    def test_sem010_while_does_not_guarantee_return(self):
        self.assertEqual(codes("func int f(bool b) { while (b) { return 1; } }\nfunc void main() { }"),
                         ["SEM010"])

    def test_sem011_missing_main(self):
        self.assertEqual(codes("func void f() { }"), ["SEM011"])

    def test_sem011_bad_main_signature(self):
        self.assertEqual(codes("func int main() { return 0; }"), ["SEM011"])
        self.assertEqual(codes("func void main(int a) { }"), ["SEM011"])

    def test_sem012_function_as_variable(self):
        src = "func int f() { return 1; }\n" + in_main("int x = f;")
        self.assertEqual(codes(src), ["SEM012"])

    def test_sem013_void_as_value(self):
        src = "func void g() { }\n" + in_main("int x = g();")
        self.assertEqual(codes(src), ["SEM013"])

    def test_sem013_void_inside_print(self):
        src = "func void g() { }\n" + in_main("print(g());")
        self.assertEqual(codes(src), ["SEM013"])

    def test_sem014_constant_division_by_zero(self):
        self.assertEqual(codes(in_main("int x = 5 / 0; int y = 5 % 0;")), ["SEM014", "SEM014"])

    def test_sem015_read_non_int(self):
        self.assertEqual(codes(in_main("bool b; read(b);")), ["SEM015"])

    def test_no_cascade_after_undeclared(self):
        # una sola falta (identificador no declarado) debe producir un solo error
        self.assertEqual(codes(in_main("int y = zzz + 1; bool b = zzz < 2 && true;")), ["SEM001", "SEM001"])

    def test_multiple_errors_in_one_run(self):
        self.assertEqual(len(codes(in_main("int a = true; bool b = 1; c = 2;"))), 3)


class TestWarningsAndSymbols(unittest.TestCase):
    def test_unused_variable_warning(self):
        rep, _, _ = analyze(in_main("int usada = 1; int inutil = 2; print(usada);"))
        self.assertEqual([(d.code, d.severity) for d in rep.diagnostics], [("SEM900", "warning")])
        self.assertIn("inutil", rep.diagnostics[0].message)

    def test_symbol_table_scopes_and_ir_names(self):
        _, st, ast = analyze(in_main("int x = 1; { int x = 2; print(x); } print(x);"))
        main_body = ast.decls[0].body.stmts
        outer, inner_block = main_body[0], main_body[1]
        inner = inner_block.stmts[0]
        self.assertEqual(outer.symbol.ir_name, "x")
        self.assertEqual(inner.symbol.ir_name, "x.1")
        names = [s.name for s in st.scopes]
        self.assertEqual(names, ["global", "main", "main/bloque1"])

    def test_dump_contains_function_signature(self):
        _, st, _ = analyze("func int suma(int a, bool b) { return a; }\nfunc void main() { }")
        dump = st.dump()
        self.assertIn("int(int, bool)", dump)
        self.assertIn("parámetro", dump)

    def test_lookup_walks_to_enclosing_scopes(self):
        _, st, _ = analyze("int g;\nfunc void main() { }")
        self.assertIsNotNone(st.lookup("g"))
        self.assertIsNone(st.lookup("nada"))

    def test_expression_types_are_annotated(self):
        _, _, ast = analyze(in_main("bool b = 1 + 2 < 4;"))
        init = ast.decls[0].body.stmts[0].init
        self.assertEqual(init.type, "bool")
        self.assertEqual(init.left.type, "int")


if __name__ == "__main__":
    unittest.main()
