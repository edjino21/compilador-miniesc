# MiniESC · Proyecto integrador de Compiladores (ESCOM-IPN, 5CV4)
# Autores: Isaac Cocoletzi Bautista, Edgar Correa Cano, Diego Emilio De la Rosa Gamiño, Oscar Moreno Juarez
import unittest

from src.lexer import TokenType as T
from tests.helpers import lex


def types(src):
    toks, _ = lex(src)
    return [t.type for t in toks]


class TestTokens(unittest.TestCase):
    def test_keywords_and_identifiers(self):
        self.assertEqual(types("func int bool void if else while return print read true false x_1 _y"),
                         [T.FUNC, T.INT, T.BOOL, T.VOID, T.IF, T.ELSE, T.WHILE, T.RETURN, T.PRINT,
                          T.READ, T.TRUE, T.FALSE, T.IDENT, T.IDENT, T.EOF])

    def test_keyword_prefix_is_identifier(self):
        toks, _ = lex("integer iff whilex")
        self.assertEqual([t.type for t in toks[:3]], [T.IDENT] * 3)

    def test_operators_and_punctuation(self):
        self.assertEqual(types("<= >= == != && || < > = ! + - * / % ( ) { } , ;"),
                         [T.LE, T.GE, T.EQ, T.NE, T.AND, T.OR, T.LT, T.GT, T.ASSIGN, T.NOT, T.PLUS,
                          T.MINUS, T.STAR, T.SLASH, T.PERCENT, T.LPAREN, T.RPAREN, T.LBRACE,
                          T.RBRACE, T.COMMA, T.SEMI, T.EOF])

    def test_longest_match(self):
        # '<==' se lee como '<=' seguido de '='
        self.assertEqual(types("<=="), [T.LE, T.ASSIGN, T.EOF])
        self.assertEqual(types("a<=b"), [T.IDENT, T.LE, T.IDENT, T.EOF])

    def test_integer_literal_value(self):
        toks, rep = lex("0 42 2147483647")
        self.assertFalse(rep.has_errors)
        self.assertEqual([t.value for t in toks[:3]], [0, 42, 2147483647])

    def test_string_escapes_decoded(self):
        toks, rep = lex(r'"a\n\"b\\"')
        self.assertFalse(rep.has_errors)
        self.assertEqual(toks[0].value, 'a\n"b\\')

    def test_utf8_bom_is_ignored(self):
        # Archivos guardados con BOM (Bloc de notas / PowerShell) no deben dar error léxico.
        toks, rep = lex("\ufefffunc void main() { }")
        self.assertFalse(rep.has_errors)
        self.assertEqual((toks[0].type, toks[0].line, toks[0].col), (T.FUNC, 1, 1))

    def test_eof_always_present(self):
        toks, _ = lex("")
        self.assertEqual([t.type for t in toks], [T.EOF])


class TestTriviaAndPositions(unittest.TestCase):
    def test_comments_ignored_and_positions(self):
        toks, rep = lex("int x; // hola\n/* a\n b */ y")
        self.assertFalse(rep.has_errors)
        self.assertEqual([t.type for t in toks], [T.INT, T.IDENT, T.SEMI, T.IDENT, T.EOF])
        y = toks[3]
        self.assertEqual((y.line, y.col), (3, 7))

    def test_line_and_column(self):
        toks, _ = lex("a\n  bb\n\tc")
        self.assertEqual([(t.line, t.col) for t in toks[:3]], [(1, 1), (2, 3), (3, 2)])

    def test_block_comment_does_not_nest(self):
        toks, rep = lex("/* a /* b */ x")
        self.assertFalse(rep.has_errors)
        self.assertEqual([t.type for t in toks], [T.IDENT, T.EOF])


class TestLexicalErrors(unittest.TestCase):
    def codes(self, src):
        _, rep = lex(src)
        return [(d.code, d.line, d.col) for d in rep.errors]

    def test_illegal_character(self):
        self.assertEqual(self.codes("a @ b"), [("LEX001", 1, 3)])

    def test_single_ampersand_and_pipe_hint(self):
        _, rep = lex("a & b | c")
        self.assertEqual([d.code for d in rep.errors], ["LEX001", "LEX001"])
        self.assertIn("&&", rep.errors[0].message)
        self.assertIn("||", rep.errors[1].message)

    def test_unterminated_string(self):
        self.assertEqual(self.codes('x = "abc\ny'), [("LEX002", 1, 5)])

    def test_unterminated_block_comment(self):
        self.assertEqual(self.codes("x /* nunca cierra"), [("LEX003", 1, 3)])

    def test_integer_out_of_range(self):
        self.assertEqual([c[0] for c in self.codes("2147483648")], ["LEX004"])
        self.assertEqual(self.codes("2147483647"), [])

    def test_malformed_number(self):
        self.assertEqual([c[0] for c in self.codes("12abc")], ["LEX005"])

    def test_invalid_escape(self):
        self.assertEqual([c[0] for c in self.codes(r'"a\qb"')], ["LEX006"])

    def test_analysis_continues_after_errors(self):
        toks, rep = lex("a @ b # c")
        self.assertEqual(len(rep.errors), 2)
        self.assertEqual([t.lexeme for t in toks[:3]], ["a", "b", "c"])

    def test_non_ascii_letter_is_illegal(self):
        self.assertEqual([c[0] for c in self.codes("ñ")], ["LEX001"])


if __name__ == "__main__":
    unittest.main()
