# MiniESC · Proyecto integrador de Compiladores (ESCOM-IPN, 5CV4)
# Autores: Isaac Cocoletzi Bautista, Edgar Correa Cano, Diego Emilio De la Rosa Gamiño, Oscar Moreno Juarez
from dataclasses import dataclass
from enum import Enum
from typing import Any


class TokenType(Enum):
    # literales e identificadores
    INT_LIT = "INT_LIT"
    STRING_LIT = "STRING_LIT"
    IDENT = "IDENT"
    # palabras reservadas
    FUNC = "FUNC"
    INT = "INT"
    BOOL = "BOOL"
    VOID = "VOID"
    IF = "IF"
    ELSE = "ELSE"
    WHILE = "WHILE"
    RETURN = "RETURN"
    PRINT = "PRINT"
    READ = "READ"
    TRUE = "TRUE"
    FALSE = "FALSE"
    # operadores
    PLUS = "PLUS"
    MINUS = "MINUS"
    STAR = "STAR"
    SLASH = "SLASH"
    PERCENT = "PERCENT"
    LT = "LT"
    LE = "LE"
    GT = "GT"
    GE = "GE"
    EQ = "EQ"
    NE = "NE"
    ASSIGN = "ASSIGN"
    AND = "AND"
    OR = "OR"
    NOT = "NOT"
    # puntuación
    LPAREN = "LPAREN"
    RPAREN = "RPAREN"
    LBRACE = "LBRACE"
    RBRACE = "RBRACE"
    COMMA = "COMMA"
    SEMI = "SEMI"
    EOF = "EOF"


KEYWORDS = {
    "func": TokenType.FUNC,
    "int": TokenType.INT,
    "bool": TokenType.BOOL,
    "void": TokenType.VOID,
    "if": TokenType.IF,
    "else": TokenType.ELSE,
    "while": TokenType.WHILE,
    "return": TokenType.RETURN,
    "print": TokenType.PRINT,
    "read": TokenType.READ,
    "true": TokenType.TRUE,
    "false": TokenType.FALSE,
}

TWO_CHAR_OPS = {
    "<=": TokenType.LE,
    ">=": TokenType.GE,
    "==": TokenType.EQ,
    "!=": TokenType.NE,
    "&&": TokenType.AND,
    "||": TokenType.OR,
}

ONE_CHAR_TOKENS = {
    "+": TokenType.PLUS,
    "-": TokenType.MINUS,
    "*": TokenType.STAR,
    "/": TokenType.SLASH,
    "%": TokenType.PERCENT,
    "<": TokenType.LT,
    ">": TokenType.GT,
    "=": TokenType.ASSIGN,
    "!": TokenType.NOT,
    "(": TokenType.LPAREN,
    ")": TokenType.RPAREN,
    "{": TokenType.LBRACE,
    "}": TokenType.RBRACE,
    ",": TokenType.COMMA,
    ";": TokenType.SEMI,
}


@dataclass(frozen=True)
class Token:
    type: TokenType
    lexeme: str
    line: int
    col: int
    value: Any = None  # valor semántico: int para INT_LIT, str decodificada para STRING_LIT

    @property
    def end_col(self) -> int:
        return self.col + max(len(self.lexeme), 1)


def format_tokens(tokens) -> str:
    """Listado tabular de tokens (artefacto de la fase léxica)."""
    rows = [("LÍNEA", "COL", "TIPO", "LEXEMA")]
    for t in tokens:
        lex = t.lexeme if t.type != TokenType.EOF else "<EOF>"
        rows.append((str(t.line), str(t.col), t.type.value, lex))
    w = [max(len(r[i]) for r in rows) for i in range(3)]
    out = []
    for r in rows:
        out.append(f"{r[0]:>{w[0]}}  {r[1]:>{w[1]}}  {r[2]:<{w[2]}}  {r[3]}")
    return "\n".join(out)
