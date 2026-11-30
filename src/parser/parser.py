# MiniESC · Proyecto integrador de Compiladores (ESCOM-IPN, 5CV4)
# Autores: Isaac Cocoletzi Bautista, Edgar Correa Cano, Diego Emilio De la Rosa Gamiño, Oscar Moreno Juarez
"""Analizador sintáctico descendente recursivo (LL(1)) con construcción de AST.

Cada método `xxx()` corresponde a un no terminal de docs/gramatica.md.
Recuperación de errores: modo pánico. Un error sintáctico lanza ParseError,
que se captura al nivel de sentencia (o de declaración); se sincroniza hasta
un punto seguro y el análisis continúa para poder informar más de un error.
"""
from typing import List, Optional

from src.ast import nodes as N
from src.common.errors import ErrorReporter, KIND_SYN
from src.lexer.tokens import Token, TokenType as T


class ParseError(Exception):
    """Excepción interna de control: el diagnóstico ya fue registrado."""


# Tokens que inician una sentencia; sirven como puntos de sincronización.
STMT_START = {T.INT, T.BOOL, T.IF, T.WHILE, T.RETURN, T.PRINT, T.READ}
RELOPS = {T.LT, T.LE, T.GT, T.GE}


def describe(tok: Token) -> str:
    if tok.type == T.EOF:
        return "fin de archivo"
    return f"'{tok.lexeme}'"


class Parser:
    def __init__(self, tokens: List[Token], reporter: ErrorReporter) -> None:
        self.toks = tokens
        self.rep = reporter
        self.pos = 0

    # ------------------------------------------------------------ utilidades
    def peek(self) -> Token:
        return self.toks[self.pos]

    def prev(self) -> Token:
        return self.toks[self.pos - 1]

    def at_end(self) -> bool:
        return self.peek().type == T.EOF

    def check(self, *types: T) -> bool:
        return self.peek().type in types

    def advance(self) -> Token:
        tok = self.toks[self.pos]
        if tok.type != T.EOF:
            self.pos += 1
        return tok

    def match(self, *types: T) -> Optional[Token]:
        if self.check(*types):
            return self.advance()
        return None

    def fail(self, code: str, msg: str, tok: Optional[Token] = None, after_prev: bool = False):
        """Registra el error y lanza ParseError. `after_prev` ubica el error justo
        después del token anterior (lo natural para un ';' o ')' omitido)."""
        if after_prev and self.pos > 0:
            p = self.prev()
            line, col = p.line, p.end_col
        else:
            tok = tok or self.peek()
            line, col = tok.line, tok.col
        self.rep.error(code, KIND_SYN, msg, line, col)
        raise ParseError()

    def expect(self, ttype: T, what: str) -> Token:
        if self.check(ttype):
            return self.advance()
        after = ttype in (T.SEMI, T.RPAREN)
        self.fail("SIN001", f"se esperaba {what} pero se encontró {describe(self.peek())}",
                  after_prev=after)

    # ------------------------------------------------------------- recuperación
    def sync_stmt(self) -> None:
        """Avanza a un límite de sentencia respetando llaves anidadas."""
        depth = 0
        while not self.at_end():
            t = self.peek().type
            if t == T.LBRACE:
                depth += 1
            elif t == T.RBRACE:
                if depth == 0:
                    return
                depth -= 1
                if depth == 0:
                    # Se cerró un bloque omitido por completo: ahí termina la sentencia
                    # dañada (p. ej. un 'if' con condición inválida y su cuerpo).
                    self.advance()
                    return
            elif t == T.SEMI and depth == 0:
                self.advance()
                return
            elif depth == 0 and t in STMT_START:
                return
            self.advance()

    def sync_top(self) -> None:
        """Avanza al inicio de la siguiente declaración de nivel superior."""
        depth = 0
        moved = False
        while not self.at_end():
            t = self.peek().type
            if t == T.LBRACE:
                depth += 1
            elif t == T.RBRACE:
                if depth > 0:
                    depth -= 1
                self.advance()
                if depth == 0:
                    return
                moved = True
                continue
            elif depth == 0 and moved and t in (T.FUNC, T.INT, T.BOOL):
                return
            self.advance()
            moved = True

    # ---------------------------------------------------------------- programa
    def parse(self) -> N.Program:
        decls = []
        while not self.at_end():
            start = self.pos
            try:
                decls.append(self.declaration())
            except ParseError:
                self.sync_top()
            if self.pos == start:  # garantía de progreso
                self.advance()
        return N.Program(decls, 1, 1)

    def declaration(self):
        t = self.peek()
        if t.type == T.FUNC:
            return self.func_decl()
        if t.type in (T.INT, T.BOOL):
            return self.var_decl()
        self.fail("SIN002", f"se esperaba una declaración ('func', 'int' o 'bool') pero se encontró {describe(t)}")

    def type_name(self, allow_void: bool, what: str) -> Token:
        allowed = (T.INT, T.BOOL, T.VOID) if allow_void else (T.INT, T.BOOL)
        if self.check(*allowed):
            return self.advance()
        if self.check(T.VOID):
            self.fail("SIN003", "'void' solo puede usarse como tipo de retorno de una función")
        self.fail("SIN001", f"se esperaba {what} pero se encontró {describe(self.peek())}")

    def func_decl(self) -> N.FuncDecl:
        kw = self.expect(T.FUNC, "'func'")
        rtype = self.type_name(True, "un tipo de retorno (int, bool o void)")
        name = self.expect(T.IDENT, "el nombre de la función")
        self.expect(T.LPAREN, "'('")
        params: List[N.Param] = []
        if not self.check(T.RPAREN):
            while True:
                ptype = self.type_name(False, "el tipo del parámetro (int o bool)")
                pname = self.expect(T.IDENT, "el nombre del parámetro")
                params.append(N.Param(ptype.lexeme, pname.lexeme, pname.line, pname.col))
                if not self.match(T.COMMA):
                    break
        self.expect(T.RPAREN, "')'")
        if not self.check(T.LBRACE):
            self.fail("SIN001", f"se esperaba '{{' para abrir el cuerpo de la función pero se encontró {describe(self.peek())}")
        body = self.block()
        return N.FuncDecl(rtype.lexeme, name.lexeme, params, body, name.line, name.col)

    def var_decl(self) -> N.VarDecl:
        ttok = self.type_name(False, "un tipo (int o bool)")
        name = self.expect(T.IDENT, "el nombre de la variable")
        init = None
        if self.match(T.ASSIGN):
            init = self.expr()
        self.expect(T.SEMI, "';'")
        return N.VarDecl(ttok.lexeme, name.lexeme, init, name.line, name.col)

    # --------------------------------------------------------------- sentencias
    def block(self) -> N.Block:
        lb = self.expect(T.LBRACE, "'{'")
        stmts = []
        while not self.check(T.RBRACE, T.EOF):
            start = self.pos
            try:
                stmts.append(self.statement())
            except ParseError:
                self.sync_stmt()
            if self.pos == start:
                self.advance()
        if self.check(T.EOF):
            # Error no recuperable por falta de '}'; se informa una sola vez.
            self.rep.error("SIN001", KIND_SYN,
                           f"se esperaba '}}' para cerrar el bloque abierto en la línea {lb.line}, "
                           f"pero se llegó al fin de archivo", self.peek().line, self.peek().col)
        else:
            self.advance()
        return N.Block(stmts, lb.line, lb.col)

    def statement(self):
        t = self.peek()
        tt = t.type
        if tt in (T.INT, T.BOOL):
            return self.var_decl()
        if tt == T.LBRACE:
            return self.block()
        if tt == T.IF:
            return self.if_stmt()
        if tt == T.WHILE:
            return self.while_stmt()
        if tt == T.RETURN:
            return self.return_stmt()
        if tt == T.PRINT:
            return self.print_stmt()
        if tt == T.READ:
            return self.read_stmt()
        if tt == T.IDENT:
            return self.simple_stmt()
        if tt == T.VOID:
            self.fail("SIN003", "'void' solo puede usarse como tipo de retorno de una función")
        if tt == T.FUNC:
            self.fail("SIN003", "no se permiten funciones anidadas; declara la función a nivel superior")
        self.fail("SIN002", f"se esperaba una sentencia pero se encontró {describe(t)}")

    def if_stmt(self) -> N.If:
        kw = self.advance()
        self.expect(T.LPAREN, "'(' después de 'if'")
        cond = self.expr()
        self.expect(T.RPAREN, "')'")
        then = self.statement()
        # 'else' voraz: se liga al 'if' más cercano (resuelve el conflicto LL(1)).
        els = self.statement() if self.match(T.ELSE) else None
        return N.If(cond, then, els, kw.line, kw.col)

    def while_stmt(self) -> N.While:
        kw = self.advance()
        self.expect(T.LPAREN, "'(' después de 'while'")
        cond = self.expr()
        self.expect(T.RPAREN, "')'")
        body = self.statement()
        return N.While(cond, body, kw.line, kw.col)

    def return_stmt(self) -> N.Return:
        kw = self.advance()
        value = None if self.check(T.SEMI) else self.expr()
        self.expect(T.SEMI, "';'")
        return N.Return(value, kw.line, kw.col)

    def print_stmt(self) -> N.Print:
        kw = self.advance()
        self.expect(T.LPAREN, "'(' después de 'print'")
        args = []
        while True:
            s = self.match(T.STRING_LIT)
            if s:
                args.append(N.StringLit(s.value, s.line, s.col))
            else:
                args.append(self.expr())
            if not self.match(T.COMMA):
                break
        self.expect(T.RPAREN, "')'")
        self.expect(T.SEMI, "';'")
        return N.Print(args, kw.line, kw.col)

    def read_stmt(self) -> N.Read:
        kw = self.advance()
        self.expect(T.LPAREN, "'(' después de 'read'")
        name = self.expect(T.IDENT, "el nombre de una variable")
        self.expect(T.RPAREN, "')'")
        self.expect(T.SEMI, "';'")
        return N.Read(N.Identifier(name.lexeme, line=name.line, col=name.col), kw.line, kw.col)

    def simple_stmt(self):
        """Asignación o llamada. Factorización izquierda de la gramática:
        ambas empiezan con IDENT; se decide con el token siguiente."""
        name = self.advance()
        if self.match(T.ASSIGN):
            value = self.expr()
            self.expect(T.SEMI, "';'")
            return N.Assign(N.Identifier(name.lexeme, line=name.line, col=name.col), value,
                            name.line, name.col)
        if self.check(T.LPAREN):
            call = self.call_rest(name)
            self.expect(T.SEMI, "';'")
            return N.ExprStmt(call, name.line, name.col)
        self.fail("SIN001", f"se esperaba '=' o '(' después de '{name.lexeme}' pero se encontró "
                            f"{describe(self.peek())}")

    # -------------------------------------------------------------- expresiones
    def call_rest(self, name: Token) -> N.Call:
        self.expect(T.LPAREN, "'('")
        args = []
        if not self.check(T.RPAREN):
            while True:
                args.append(self.expr())
                if not self.match(T.COMMA):
                    break
        self.expect(T.RPAREN, "')'")
        return N.Call(name.lexeme, args, line=name.line, col=name.col)

    def _binary(self, sub, ops) -> N.Expr:
        # Recursión izquierda eliminada: la cola E' -> op T E' se implementa como bucle,
        # construyendo el árbol con asociatividad izquierda.
        left = sub()
        while self.peek().type in ops:
            op = self.advance()
            right = sub()
            left = N.BinaryOp(op.lexeme, left, right, line=op.line, col=op.col)
        return left

    def expr(self) -> N.Expr:
        return self.or_expr()

    def or_expr(self):
        return self._binary(self.and_expr, {T.OR})

    def and_expr(self):
        return self._binary(self.eq_expr, {T.AND})

    def eq_expr(self):
        return self._binary(self.rel_expr, {T.EQ, T.NE})

    def rel_expr(self):
        return self._binary(self.add_expr, RELOPS)

    def add_expr(self):
        return self._binary(self.mul_expr, {T.PLUS, T.MINUS})

    def mul_expr(self):
        return self._binary(self.unary, {T.STAR, T.SLASH, T.PERCENT})

    def unary(self) -> N.Expr:
        if self.check(T.MINUS, T.NOT):
            op = self.advance()
            return N.UnaryOp(op.lexeme, self.unary(), line=op.line, col=op.col)
        return self.primary()

    def primary(self) -> N.Expr:
        t = self.peek()
        if t.type == T.INT_LIT:
            self.advance()
            return N.IntLit(t.value, line=t.line, col=t.col)
        if t.type in (T.TRUE, T.FALSE):
            self.advance()
            return N.BoolLit(t.type == T.TRUE, line=t.line, col=t.col)
        if t.type == T.IDENT:
            self.advance()
            if self.check(T.LPAREN):
                return self.call_rest(t)
            return N.Identifier(t.lexeme, line=t.line, col=t.col)
        if t.type == T.LPAREN:
            self.advance()
            e = self.expr()
            self.expect(T.RPAREN, "')'")
            return e
        if t.type == T.STRING_LIT:
            self.fail("SIN003", "las cadenas solo pueden usarse como argumento de print")
        self.fail("SIN002", f"se esperaba una expresión pero se encontró {describe(t)}")
