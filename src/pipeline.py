# MiniESC · Proyecto integrador de Compiladores (ESCOM-IPN, 5CV4)
# Autores: Isaac Cocoletzi Bautista, Edgar Correa Cano, Diego Emilio De la Rosa Gamiño, Oscar Moreno Juarez
"""Orquesta todas las fases: fuente -> tokens -> AST -> símbolos -> IR -> IR optimizado -> objeto."""
from collections import Counter
from dataclasses import dataclass, field
from typing import List, Optional

from src.ast import format_ast
from src.backend import CodeGenerator
from src.common.errors import ErrorReporter
from src.ir import IRGenerator, IRProgram
from src.lexer import Lexer, Token
from src.optimizer import optimize
from src.parser import Parser
from src.semantic import SemanticAnalyzer, SymbolTable


@dataclass
class CompileResult:
    reporter: ErrorReporter
    tokens: List[Token] = field(default_factory=list)
    ast: object = None
    symtab: Optional[SymbolTable] = None
    ir: Optional[IRProgram] = None
    ir_opt: Optional[IRProgram] = None
    opt_stats: Counter = field(default_factory=Counter)
    asm: Optional[str] = None

    @property
    def ok(self) -> bool:
        return not self.reporter.has_errors and self.asm is not None

    @property
    def final_ir(self) -> Optional[IRProgram]:
        return self.ir_opt if self.ir_opt is not None else self.ir


def compile_source(source: str, opt_level: int = 1) -> CompileResult:
    rep = ErrorReporter()
    res = CompileResult(rep)
    res.tokens = Lexer(source, rep).tokenize()
    # El parser corre aunque haya errores léxicos: así se informan ambos tipos.
    res.ast = Parser(res.tokens, rep).parse()
    if rep.has_errors:
        return res
    res.symtab = SemanticAnalyzer(rep).analyze(res.ast)
    if rep.has_errors:
        return res
    res.ir = IRGenerator().generate(res.ast)
    if opt_level >= 1:
        res.ir_opt, res.opt_stats = optimize(res.ir)
    res.asm = CodeGenerator(res.final_ir).generate()
    return res
