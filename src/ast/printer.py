# MiniESC · Proyecto integrador de Compiladores (ESCOM-IPN, 5CV4)
# Autores: Isaac Cocoletzi Bautista, Edgar Correa Cano, Diego Emilio De la Rosa Gamiño, Oscar Moreno Juarez
"""Representación textual del AST (artefacto). Solo ASCII para que se vea
bien en cualquier consola de Windows."""


def format_ast(root) -> str:
    lines = [root.label()]

    def rec(node, prefix: str) -> None:
        kids = node.children()
        for i, (tag, child) in enumerate(kids):
            last = i == len(kids) - 1
            branch = "`-- " if last else "|-- "
            text = f"{tag}: {child.label()}" if tag else child.label()
            lines.append(prefix + branch + text)
            rec(child, prefix + ("    " if last else "|   "))

    rec(root, "")
    return "\n".join(lines)
