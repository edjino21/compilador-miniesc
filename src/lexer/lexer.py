# MiniESC · Proyecto integrador de Compiladores (ESCOM-IPN, 5CV4)
# Autores: Isaac Cocoletzi Bautista, Edgar Correa Cano, Diego Emilio De la Rosa Gamiño, Oscar Moreno Juarez
"""Analizador léxico escrito a mano (autómata por carácter).

Patrones (también en docs/especificacion-lenguaje.md):
    IDENT       [A-Za-z_][A-Za-z0-9_]*   (se reclasifica si es palabra reservada)
    INT_LIT     [0-9]+
    STRING_LIT  "([^"\\\n]|\\[nt"\\])*"
    comentarios //[^\n]*   y   /* ... */   (no anidan)
"""
from typing import List, Optional

from src.common.errors import ErrorReporter, KIND_LEX
from src.common.ints import INT_MAX
from .tokens import (KEYWORDS, ONE_CHAR_TOKENS, TWO_CHAR_OPS, Token, TokenType)

ESCAPES = {"n": "\n", "t": "\t", '"': '"', "\\": "\\"}


def _is_ident_start(c: str) -> bool:
    return c.isascii() and (c.isalpha() or c == "_")


def _is_ident_part(c: str) -> bool:
    return c.isascii() and (c.isalnum() or c == "_")


class Lexer:
    def __init__(self, source: str, reporter: ErrorReporter) -> None:
        # Editores de Windows (Bloc de notas, Out-File de PowerShell) guardan UTF-8 con BOM.
        self.src = source[1:] if source.startswith("\ufeff") else source
        self.rep = reporter
        self.i = 0
        self.line = 1
        self.col = 1

    # ---- utilidades de bajo nivel -------------------------------------
    def _peek(self, k: int = 0) -> str:
        j = self.i + k
        return self.src[j] if j < len(self.src) else ""

    def _advance(self) -> str:
        c = self.src[self.i]
        self.i += 1
        if c == "\n":
            self.line += 1
            self.col = 1
        elif c != "\r":
            self.col += 1
        return c

    def _error(self, code: str, msg: str, line: int, col: int) -> None:
        self.rep.error(code, KIND_LEX, msg, line, col)

    # ---- espacios y comentarios ---------------------------------------
    def _skip_trivia(self) -> None:
        while self.i < len(self.src):
            c = self._peek()
            if c in " \t\r\n":
                self._advance()
            elif c == "/" and self._peek(1) == "/":
                while self.i < len(self.src) and self._peek() != "\n":
                    self._advance()
            elif c == "/" and self._peek(1) == "*":
                line, col = self.line, self.col
                self._advance()
                self._advance()
                closed = False
                while self.i < len(self.src):
                    if self._peek() == "*" and self._peek(1) == "/":
                        self._advance()
                        self._advance()
                        closed = True
                        break
                    self._advance()
                if not closed:
                    self._error("LEX003", "comentario de bloque sin cerrar (falta '*/')", line, col)
            else:
                break

    # ---- reconocedores -------------------------------------------------
    def tokenize(self) -> List[Token]:
        tokens: List[Token] = []
        while True:
            self._skip_trivia()
            if self.i >= len(self.src):
                tokens.append(Token(TokenType.EOF, "", self.line, self.col))
                return tokens
            tok = self._next_token()
            if tok is not None:
                tokens.append(tok)

    def _next_token(self) -> Optional[Token]:
        c = self._peek()
        line, col = self.line, self.col
        if _is_ident_start(c):
            return self._identifier(line, col)
        if c.isdigit() and c.isascii():
            return self._number(line, col)
        if c == '"':
            return self._string(line, col)
        two = c + self._peek(1)
        if two in TWO_CHAR_OPS:
            self._advance()
            self._advance()
            return Token(TWO_CHAR_OPS[two], two, line, col)
        if c in ONE_CHAR_TOKENS:
            self._advance()
            return Token(ONE_CHAR_TOKENS[c], c, line, col)
        # Carácter no reconocido: se informa y se descarta para seguir analizando.
        self._advance()
        hint = ""
        if c == "&":
            hint = " (¿quisiste escribir '&&'?)"
        elif c == "|":
            hint = " (¿quisiste escribir '||'?)"
        self._error("LEX001", f"carácter ilegal {c!r}{hint}", line, col)
        return None

    def _identifier(self, line: int, col: int) -> Token:
        start = self.i
        while self.i < len(self.src) and _is_ident_part(self._peek()):
            self._advance()
        lex = self.src[start:self.i]
        return Token(KEYWORDS.get(lex, TokenType.IDENT), lex, line, col)

    def _number(self, line: int, col: int) -> Optional[Token]:
        start = self.i
        while self.i < len(self.src) and self._peek().isascii() and self._peek().isdigit():
            self._advance()
        # Un número pegado a letras (p. ej. 12abc) es un error, no dos tokens.
        if _is_ident_part(self._peek()):
            while self.i < len(self.src) and _is_ident_part(self._peek()):
                self._advance()
            self._error("LEX005", f"número mal formado {self.src[start:self.i]!r}", line, col)
            return Token(TokenType.INT_LIT, self.src[start:self.i], line, col, 0)
        lex = self.src[start:self.i]
        value = int(lex)
        if value > INT_MAX:
            self._error("LEX004", f"literal entero {lex} fuera de rango (máximo {INT_MAX})", line, col)
            value = 0  # se conserva el token para no provocar errores sintácticos en cascada
        return Token(TokenType.INT_LIT, lex, line, col, value)

    def _string(self, line: int, col: int) -> Token:
        start = self.i
        self._advance()  # comilla de apertura
        chars: List[str] = []
        while True:
            c = self._peek()
            if c == "" or c == "\n":
                self._error("LEX002", "cadena sin cerrar (falta '\"' antes del fin de línea)", line, col)
                break
            if c == '"':
                self._advance()
                break
            if c == "\\":
                ecol = self.col
                self._advance()
                e = self._peek()
                if e in ESCAPES and e != "":
                    chars.append(ESCAPES[e])
                    self._advance()
                else:
                    self._error("LEX006", f"secuencia de escape inválida '\\{e}'", self.line, ecol)
                    if e not in ("", "\n"):
                        self._advance()
                continue
            chars.append(self._advance())
        return Token(TokenType.STRING_LIT, self.src[start:self.i], line, col, "".join(chars))
