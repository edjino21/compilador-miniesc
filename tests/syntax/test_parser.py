# MiniESC · Proyecto integrador de Compiladores (ESCOM-IPN, 5CV4)
# Autores: Isaac Cocoletzi Bautista, Edgar Correa Cano, Diego Emilio De la Rosa Gamiño, Oscar Moreno Juarez
import unittest

from src.ast import nodes as N
from src.ast import format_ast
from tests.helpers import in_main, parse


def sexpr(e):
    if isinstance(e, N.IntLit):
        return str(e.value)
    if isinstance(e, N.BoolLit):
        return "true" if e.value else "false"
    if isinstance(e, N.Identifier):
        return e.name
    if isinstance(e, N.UnaryOp):
        return f"({'neg' if e.op == '-' else 'not'} {sexpr(e.operand)})"
    if isinstance(e, N.BinaryOp):
        return f"({e.op} {sexpr(e.left)} {sexpr(e.right)})"
    if isinstance(e, N.Call):
        return "(call " + " ".join([e.name] + [sexpr(a) for a in e.args]) + ")"
    raise AssertionError(type(e))


def expr_of(text):
    ast, rep = parse(in_main(f"x = {text};"))
    assert not rep.has_errors, [d.message for d in rep.errors]
    return sexpr(ast.decls[0].body.stmts[0].value)


class TestExpressions(unittest.TestCase):
    def test_precedence_mul_over_add(self):
        self.assertEqual(expr_of("1 + 2 * 3"), "(+ 1 (* 2 3))")

    def test_left_associativity(self):
        self.assertEqual(expr_of("a - b - c"), "(- (- a b) c)")
        self.assertEqual(expr_of("a / b * c"), "(* (/ a b) c)")

    def test_logical_precedence(self):
        self.assertEqual(expr_of("a || b && c"), "(|| a (&& b c))")

    def test_relational_vs_equality(self):
        self.assertEqual(expr_of("a < b == c < d"), "(== (< a b) (< c d))")

    def test_arithmetic_over_relational(self):
        self.assertEqual(expr_of("a + 1 < b * 2"), "(< (+ a 1) (* b 2))")

    def test_unary(self):
        self.assertEqual(expr_of("-a * b"), "(* (neg a) b)")
        self.assertEqual(expr_of("!a && b"), "(&& (not a) b)")
        self.assertEqual(expr_of("- - a"), "(neg (neg a))")

    def test_parentheses(self):
        self.assertEqual(expr_of("(1 + 2) * 3"), "(* (+ 1 2) 3)")

    def test_calls(self):
        self.assertEqual(expr_of("f(1, g(2)) + 3"), "(+ (call f 1 (call g 2)) 3)")
        self.assertEqual(expr_of("f()"), "(call f)")


class TestStatements(unittest.TestCase):
    def test_dangling_else_binds_to_nearest_if(self):
        ast, rep = parse(in_main("if (a) if (b) x = 1; else x = 2;"))
        self.assertFalse(rep.has_errors)
        outer = ast.decls[0].body.stmts[0]
        self.assertIsNone(outer.else_)
        self.assertIsNotNone(outer.then.else_)

    def test_all_statement_forms_parse(self):
        src = in_main("""
            int a = 1; bool b; { int c; }
            while (a < 3) a = a + 1;
            if (b) print("x", a, b); else print(a);
            read(a);
            f(a, 2);
            return;
        """, "int g = 3; func int f(int p, bool q) { return p; }")
        ast, rep = parse(src)
        self.assertEqual([d.message for d in rep.errors], [])
        self.assertEqual(len(ast.decls), 3)

    def test_function_header_nodes(self):
        ast, _ = parse("func int suma(int a, bool b) { return a; }")
        f = ast.decls[0]
        self.assertEqual((f.name, f.ret_type, [(p.type_name, p.name) for p in f.params]),
                         ("suma", "int", [("int", "a"), ("bool", "b")]))

    def test_ast_printer_mentions_operators(self):
        ast, _ = parse(in_main("x = 1 + 2 * 3;"))
        text = format_ast(ast)
        self.assertIn("BinaryOp '+'", text)
        self.assertIn("BinaryOp '*'", text)


class TestSyntaxErrors(unittest.TestCase):
    def errs(self, src):
        _, rep = parse(src)
        return [(d.code, d.line, d.col) for d in rep.errors]

    def test_missing_semicolon_points_after_previous_token(self):
        # "int x = 5" ocupa las columnas 5..13 de la línea 2; el ';' falta en la 14
        errs = self.errs("func void main() {\n    int x = 5\n    x = 1;\n}")
        self.assertEqual(errs, [("SIN001", 2, 14)])

    def test_multiple_errors_reported(self):
        errs = self.errs(in_main("int a = ;\nint b = 2;\nx = );\nint c = 3;"))
        self.assertEqual([c for c, _, _ in errs], ["SIN002", "SIN002"])

    def test_recovery_keeps_following_functions(self):
        ast, rep = parse("func void a() { x = ; }\nfunc void b() { y = 1; }")
        self.assertEqual(len(rep.errors), 1)
        self.assertEqual([d.name for d in ast.decls], ["a", "b"])
        self.assertEqual(len(ast.decls[1].body.stmts), 1)

    def test_error_in_if_condition_skips_whole_statement(self):
        _, rep = parse(in_main("if (x > ) { y = 1; }\nz = ;"))
        self.assertEqual(len(rep.errors), 2)

    def test_error_in_function_header_does_not_cascade(self):
        ast, rep = parse("func void f( { int a; a = 1; }\nfunc void main() { }")
        self.assertEqual(len(rep.errors), 1)
        self.assertIn("main", [d.name for d in ast.decls])

    def test_void_variable(self):
        self.assertEqual([c for c, _, _ in self.errs(in_main("void x;"))], ["SIN003"])

    def test_nested_function(self):
        self.assertEqual([c for c, _, _ in self.errs(in_main("func void g() { }"))], ["SIN003"])

    def test_string_outside_print(self):
        self.assertEqual([c for c, _, _ in self.errs(in_main('x = "hola";'))], ["SIN003"])

    def test_bare_expression_statement(self):
        self.assertEqual([c for c, _, _ in self.errs(in_main("x + 1;"))], ["SIN001"])

    def test_unclosed_brace_at_eof(self):
        errs = self.errs("func void main() {\n  int x;\n")
        self.assertEqual([c for c, _, _ in errs], ["SIN001"])

    def test_top_level_garbage_terminates(self):
        _, rep = parse("))) ;;; } } func void main() { }")
        self.assertTrue(rep.has_errors)  # lo importante: no hay bucle infinito

    def test_top_level_statement_is_rejected(self):
        self.assertEqual([c for c, _, _ in self.errs("x = 1;")], ["SIN002"])


if __name__ == "__main__":
    unittest.main()
