# MiniESC · Proyecto integrador de Compiladores (ESCOM-IPN, 5CV4)
# Autores: Isaac Cocoletzi Bautista, Edgar Correa Cano, Diego Emilio De la Rosa Gamiño, Oscar Moreno Juarez
"""Utilidades comunes de las pruebas."""
import io

from src.backend import VM, VMError
from src.common.errors import ErrorReporter
from src.lexer import Lexer
from src.parser import Parser
from src.pipeline import compile_source
from src.semantic import SemanticAnalyzer


def lex(src):
    rep = ErrorReporter()
    toks = Lexer(src, rep).tokenize()
    return toks, rep


def parse(src):
    rep = ErrorReporter()
    toks = Lexer(src, rep).tokenize()
    ast = Parser(toks, rep).parse()
    return ast, rep


def analyze(src):
    """Devuelve (reporter, symtab, ast) tras lexer+parser+semántico."""
    rep = ErrorReporter()
    toks = Lexer(src, rep).tokenize()
    ast = Parser(toks, rep).parse()
    assert not rep.has_errors, f"error sintáctico inesperado: {[d.message for d in rep.errors]}"
    symtab = SemanticAnalyzer(rep).analyze(ast)
    return rep, symtab, ast


def codes(src):
    """Códigos de ERROR (no advertencias) del análisis semántico, en orden de posición."""
    rep, _, _ = analyze(src)
    return [d.code for d in rep.sorted() if d.severity == "error"]


def in_main(body, extra=""):
    return f"{extra}\nfunc void main() {{\n{body}\n}}\n"


def compile_ok(src, opt=1):
    res = compile_source(src, opt)
    assert res.ok, "no compiló: " + "; ".join(d.format() for d in res.reporter.errors)
    return res


def run(src, stdin="", opt=1, **kw):
    res = compile_ok(src, opt)
    out = io.StringIO()
    VM(res.asm, stdin=stdin, out=out, **kw).run()
    return out.getvalue()


def run_both(src, stdin=""):
    """Ejecuta en -O0 y -O1 y exige la misma salida (o el mismo error de ejecución)."""
    a = _safe_run(src, stdin, 0)
    b = _safe_run(src, stdin, 1)
    assert a == b, f"-O0 y -O1 difieren:\n-O0: {a!r}\n-O1: {b!r}"
    return a


def _safe_run(src, stdin, opt):
    try:
        return run(src, stdin, opt)
    except VMError as e:
        return ("VMError", str(e))


def ir_lines(src, opt=1, func="main"):
    res = compile_ok(src, opt)
    prog = res.final_ir
    return [str(i) for i in prog.function(func).body]
