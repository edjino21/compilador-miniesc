# MiniESC · Proyecto integrador de Compiladores (ESCOM-IPN, 5CV4)
# Autores: Isaac Cocoletzi Bautista, Edgar Correa Cano, Diego Emilio De la Rosa Gamiño, Oscar Moreno Juarez
"""Interfaz de línea de comandos del compilador MiniESC.

Uso (desde la raíz del repositorio):
    python compiler.py examples/factorial.esc --run
    python -m src.main examples/factorial.esc --run
"""
import sys

if __package__ in (None, ""):
    # `python src/main.py` pondría src/ al inicio de sys.path y el paquete src/ast
    # taparía al módulo `ast` de la biblioteca estándar. Se evita desde aquí.
    sys.exit("Ejecuta el compilador desde la raíz del repositorio:\n"
             "    python compiler.py <archivo.esc> [opciones]\n"
             "    python -m src.main <archivo.esc> [opciones]")

import argparse
import os
from typing import Optional

from src import __authors__, __course__, __version__
from src.ast import format_ast
from src.backend import AsmError, VM, VMError
from src.lexer import format_tokens
from src.pipeline import CompileResult, compile_source


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="compiler", description="Compilador MiniESC -> EduStack",
                                formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("--version", action="version",
                   version=f"MiniESC {__version__} - {__course__}\nAutores: {', '.join(__authors__)}")
    p.add_argument("source", help="archivo fuente (.esc)")
    p.add_argument("-O", dest="opt", type=int, choices=(0, 1), default=1,
                   help="nivel de optimización: 0 = ninguna, 1 = optimizador de IR (por defecto)")
    p.add_argument("-o", "--output", help="archivo de salida para el código objetivo (.asm)")
    p.add_argument("--tokens", action="store_true", help="imprime la lista de tokens")
    p.add_argument("--ast", action="store_true", help="imprime el AST")
    p.add_argument("--symbols", action="store_true", help="imprime la tabla de símbolos")
    p.add_argument("--ir", action="store_true", help="imprime el IR sin optimizar")
    p.add_argument("--ir-opt", action="store_true", help="imprime el IR optimizado y estadísticas")
    p.add_argument("--asm", action="store_true", help="imprime el código objetivo")
    p.add_argument("--run", action="store_true", help="ejecuta el programa en la VM")
    p.add_argument("--stdin", metavar="ARCHIVO", help="archivo con la entrada para 'read' (por defecto, teclado)")
    p.add_argument("--trace", action="store_true", help="traza de ejecución de la VM en stderr")
    p.add_argument("--emit", metavar="DIR", help="escribe todos los artefactos (tokens, AST, símbolos, IR, objeto) en DIR")
    return p


def write_file(path: str, text: str) -> None:
    d = os.path.dirname(path)
    if d:
        os.makedirs(d, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text if text.endswith("\n") else text + "\n")


def emit_artifacts(res: CompileResult, directory: str) -> None:
    write_file(os.path.join(directory, "tokens.txt"), format_tokens(res.tokens))
    write_file(os.path.join(directory, "ast.txt"), format_ast(res.ast))
    write_file(os.path.join(directory, "symbols.txt"), res.symtab.dump())
    write_file(os.path.join(directory, "ir.txt"), res.ir.format())
    if res.ir_opt is not None:
        stats = "\n".join(f"; {k}: {v}" for k, v in sorted(res.opt_stats.items()))
        write_file(os.path.join(directory, "ir_opt.txt"),
                   res.ir_opt.format() + ("\n; Estadísticas del optimizador\n" + stats if stats else ""))
    write_file(os.path.join(directory, "program.asm"), res.asm)


def main(argv: Optional[list] = None) -> int:
    for stream in (sys.stdout, sys.stderr):  # evita UnicodeEncodeError en consolas de Windows
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    args = build_arg_parser().parse_args(argv)
    try:
        with open(args.source, encoding="utf-8-sig") as f:
            source = f.read()
    except OSError as e:
        print(f"error: no se pudo leer '{args.source}': {e.strerror}", file=sys.stderr)
        return 2

    res = compile_source(source, args.opt)
    name = os.path.basename(args.source)
    if res.reporter.diagnostics:
        print(res.reporter.format_all(name, source), file=sys.stderr)
    if not res.ok:
        n = len(res.reporter.errors)
        print(f"\nCompilación fallida: {n} error(es).", file=sys.stderr)
        return 1

    if args.tokens:
        print(format_tokens(res.tokens))
    if args.ast:
        print(format_ast(res.ast))
    if args.symbols:
        print(res.symtab.dump())
    if args.ir:
        print(res.ir.format())
    if args.ir_opt:
        if res.ir_opt is None:
            print("(IR optimizado no disponible con -O0)")
        else:
            print(res.ir_opt.format())
            print(f"instrucciones: {res.ir.instruction_count()} -> {res.ir_opt.instruction_count()}")
            for k, v in sorted(res.opt_stats.items()):
                print(f"  {k}: {v}")
    if args.asm:
        print(res.asm)

    out_path = args.output or os.path.join("build", os.path.splitext(name)[0] + ".asm")
    write_file(out_path, res.asm)
    if args.emit:
        emit_artifacts(res, args.emit)
    if not (args.run or args.asm or args.tokens or args.ast or args.symbols or args.ir or args.ir_opt):
        print(f"Compilación exitosa. Código objetivo: {out_path}")

    if args.run:
        stdin_text = None
        if args.stdin:
            with open(args.stdin, encoding="utf-8-sig") as f:
                stdin_text = f.read()
        try:
            VM(res.asm, stdin=stdin_text, trace=sys.stderr if args.trace else None).run()
            sys.stdout.flush()
        except (VMError, AsmError) as e:
            sys.stdout.flush()
            print(f"\nerror de ejecución: {e}", file=sys.stderr)
            return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
