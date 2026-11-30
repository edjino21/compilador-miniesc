# MiniESC · Proyecto integrador de Compiladores (ESCOM-IPN, 5CV4)
# Autores: Isaac Cocoletzi Bautista, Edgar Correa Cano, Diego Emilio De la Rosa Gamiño, Oscar Moreno Juarez
"""Regenera examples/artifacts/<programa>/ con tokens, AST, símbolos, IR, IR optimizado,
código objetivo y la salida de ejecución. Ejecutar desde la raíz:

    python tools/generate_artifacts.py
"""
import io
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from src.backend import VM  # noqa: E402
from src.main import emit_artifacts, write_file  # noqa: E402
from src.pipeline import compile_source  # noqa: E402

PROGRAMS = ["factorial", "primos", "optimizacion", "entrada"]


def main() -> int:
    for name in PROGRAMS:
        src_path = os.path.join("examples", name + ".esc")
        with open(src_path, encoding="utf-8") as f:
            res = compile_source(f.read(), 1)
        assert res.ok, f"{name} no compiló"
        out_dir = os.path.join("examples", "artifacts", name)
        emit_artifacts(res, out_dir)
        stdin = ""
        in_path = os.path.join("examples", name + ".in")
        if os.path.exists(in_path):
            with open(in_path, encoding="utf-8") as f:
                stdin = f.read()
        buf = io.StringIO()
        VM(res.asm, stdin=stdin, out=buf).run()
        write_file(os.path.join(out_dir, "output.txt"), buf.getvalue())
        print(f"artefactos de {name} -> {out_dir}")
    # Programas inválidos: se guarda el reporte de diagnósticos.
    for name in ["errores_sintacticos", "errores_semanticos"]:
        with open(os.path.join("examples", name + ".esc"), encoding="utf-8") as f:
            src = f.read()
        res = compile_source(src, 1)
        out_dir = os.path.join("examples", "artifacts", name)
        write_file(os.path.join(out_dir, "diagnosticos.txt"), res.reporter.format_all(name + ".esc", src))
        print(f"diagnósticos de {name} -> {out_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
