# MiniESC · Proyecto integrador de Compiladores (ESCOM-IPN, 5CV4)
# Autores: Isaac Cocoletzi Bautista, Edgar Correa Cano, Diego Emilio De la Rosa Gamiño, Oscar Moreno Juarez
"""Calcula ANULABLES, PRIMEROS y SIGUIENTES de la gramática de MiniESC y detecta
conflictos LL(1). La gramática aquí es la forma YA TRANSFORMADA (sin recursión
izquierda y factorizada) que implementa src/parser/parser.py.

Uso:  python tools/ll1_analyzer.py            (tablas en texto)
      python tools/ll1_analyzer.py --markdown (tablas en Markdown)
"""
import sys
from collections import OrderedDict

EPS = "ε"

# No terminales (CamelCase) -> lista de producciones (listas de símbolos).
# Todo símbolo que no sea clave de GRAMMAR es un terminal. [] = producción vacía.
GRAMMAR = OrderedDict([
    ("Program", [["DeclList"]]),
    ("DeclList", [["Decl", "DeclList"], []]),
    ("Decl", [["FuncDecl"], ["VarDecl"]]),
    ("FuncDecl", [["func", "RetType", "ident", "(", "ParamsOpt", ")", "Block"]]),
    ("RetType", [["VarType"], ["void"]]),
    ("VarType", [["int"], ["bool"]]),
    ("ParamsOpt", [["Params"], []]),
    ("Params", [["Param", "ParamsTail"]]),
    ("ParamsTail", [[",", "Param", "ParamsTail"], []]),
    ("Param", [["VarType", "ident"]]),
    ("VarDecl", [["VarType", "ident", "InitOpt", ";"]]),
    ("InitOpt", [["=", "Expr"], []]),
    ("Block", [["{", "StmtList", "}"]]),
    ("StmtList", [["Stmt", "StmtList"], []]),
    ("Stmt", [["VarDecl"], ["Block"], ["IfStmt"], ["WhileStmt"], ["ReturnStmt"],
              ["PrintStmt"], ["ReadStmt"], ["SimpleStmt"]]),
    ("IfStmt", [["if", "(", "Expr", ")", "Stmt", "ElseOpt"]]),
    ("ElseOpt", [["else", "Stmt"], []]),
    ("WhileStmt", [["while", "(", "Expr", ")", "Stmt"]]),
    ("ReturnStmt", [["return", "ExprOpt", ";"]]),
    ("ExprOpt", [["Expr"], []]),
    ("PrintStmt", [["print", "(", "PrintArgs", ")", ";"]]),
    ("PrintArgs", [["PrintArg", "PrintArgsTail"]]),
    ("PrintArgsTail", [[",", "PrintArg", "PrintArgsTail"], []]),
    ("PrintArg", [["Expr"], ["string"]]),
    ("ReadStmt", [["read", "(", "ident", ")", ";"]]),
    ("SimpleStmt", [["ident", "SimpleRest", ";"]]),
    ("SimpleRest", [["=", "Expr"], ["(", "ArgsOpt", ")"]]),
    ("ArgsOpt", [["Args"], []]),
    ("Args", [["Expr", "ArgsTail"]]),
    ("ArgsTail", [[",", "Expr", "ArgsTail"], []]),
    ("Expr", [["OrExpr"]]),
    ("OrExpr", [["AndExpr", "OrTail"]]),
    ("OrTail", [["||", "AndExpr", "OrTail"], []]),
    ("AndExpr", [["EqExpr", "AndTail"]]),
    ("AndTail", [["&&", "EqExpr", "AndTail"], []]),
    ("EqExpr", [["RelExpr", "EqTail"]]),
    ("EqTail", [["EqOp", "RelExpr", "EqTail"], []]),
    ("EqOp", [["=="], ["!="]]),
    ("RelExpr", [["AddExpr", "RelTail"]]),
    ("RelTail", [["RelOp", "AddExpr", "RelTail"], []]),
    ("RelOp", [["<"], ["<="], [">"], [">="]]),
    ("AddExpr", [["MulExpr", "AddTail"]]),
    ("AddTail", [["AddOp", "MulExpr", "AddTail"], []]),
    ("AddOp", [["+"], ["-"]]),
    ("MulExpr", [["Unary", "MulTail"]]),
    ("MulTail", [["MulOp", "Unary", "MulTail"], []]),
    ("MulOp", [["*"], ["/"], ["%"]]),
    ("Unary", [["-", "Unary"], ["!", "Unary"], ["Primary"]]),
    ("Primary", [["intlit"], ["true"], ["false"], ["ident", "PrimaryRest"], ["(", "Expr", ")"]]),
    ("PrimaryRest", [["(", "ArgsOpt", ")"], []]),
])
START = "Program"
END = "$"


def analyze():
    nts = set(GRAMMAR)
    nullable = set()
    changed = True
    while changed:
        changed = False
        for a, prods in GRAMMAR.items():
            if a in nullable:
                continue
            if any(all(s in nullable for s in p) for p in prods):
                nullable.add(a)
                changed = True

    first = {a: set() for a in GRAMMAR}

    def first_of_seq(seq):
        out = set()
        for s in seq:
            if s in nts:
                out |= first[s]
                if s not in nullable:
                    return out, False
            else:
                out.add(s)
                return out, False
        return out, True  # toda la secuencia es anulable

    changed = True
    while changed:
        changed = False
        for a, prods in GRAMMAR.items():
            for p in prods:
                f, _ = first_of_seq(p)
                if not f <= first[a]:
                    first[a] |= f
                    changed = True

    follow = {a: set() for a in GRAMMAR}
    follow[START].add(END)
    changed = True
    while changed:
        changed = False
        for a, prods in GRAMMAR.items():
            for p in prods:
                for i, s in enumerate(p):
                    if s not in nts:
                        continue
                    f, all_null = first_of_seq(p[i + 1:])
                    new = set(f)
                    if all_null:
                        new |= follow[a]
                    if not new <= follow[s]:
                        follow[s] |= new
                        changed = True

    # Tabla LL(1) y detección de conflictos
    table, conflicts = {}, []
    for a, prods in GRAMMAR.items():
        for idx, p in enumerate(prods):
            f, all_null = first_of_seq(p)
            lookahead = set(f) | (follow[a] if all_null else set())
            for t in lookahead:
                key = (a, t)
                if key in table and table[key] != idx:
                    conflicts.append((a, t, table[key], idx))
                else:
                    table[key] = idx
    return nullable, first, follow, table, conflicts


def fmt_prod(a, p):
    return f"{a} -> {' '.join(p) if p else EPS}"


def main():
    md = "--markdown" in sys.argv
    nullable, first, follow, table, conflicts = analyze()
    nts = list(GRAMMAR)
    n_prods = sum(len(v) for v in GRAMMAR.values())
    print(f"No terminales: {len(nts)}   Producciones: {n_prods}   Anulables: {len(nullable)}\n")
    if md:
        print("| No terminal | ¿Anulable? | PRIMEROS | SIGUIENTES |\n|---|---|---|---|")
    else:
        print(f"{'No terminal':<15}{'Anul.':<7}PRIMEROS  /  SIGUIENTES")
    for a in nts:
        f = ", ".join(sorted(first[a]))
        s = ", ".join(sorted(follow[a]))
        if md:
            f, s = f.replace("|", "\\|"), s.replace("|", "\\|")  # '|' rompe las tablas Markdown
            print(f"| {a} | {'sí' if a in nullable else 'no'} | {f} | {s} |")
        else:
            print(f"{a:<15}{'sí' if a in nullable else 'no':<7}{{{f}}}\n{'':<22}{{{s}}}")
    print()
    if conflicts:
        print(f"Conflictos LL(1): {len(conflicts)}")
        for a, t, i, j in conflicts:
            print(f"  {a} con '{t}': {fmt_prod(a, GRAMMAR[a][i])}   vs   {fmt_prod(a, GRAMMAR[a][j])}")
    else:
        print("Sin conflictos LL(1).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
