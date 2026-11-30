# MiniESC · Proyecto integrador de Compiladores (ESCOM-IPN, 5CV4)
# Autores: Isaac Cocoletzi Bautista, Edgar Correa Cano, Diego Emilio De la Rosa Gamiño, Oscar Moreno Juarez
"""Tabla de símbolos con ámbitos anidados.

Un Scope guarda los símbolos declarados en él y apunta a su padre. La
búsqueda (`lookup`) sube por la cadena de padres, de modo que un nombre
interno oculta (sombrea) a uno externo. Todos los ámbitos creados se
conservan en `SymbolTable.scopes` aunque ya estén cerrados, para poder
volcar la tabla completa como artefacto.
"""
from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class Symbol:
    name: str
    kind: str                 # "var" | "param" | "func"
    type: str                 # tipo de la variable o tipo de retorno de la función
    line: int
    col: int
    params: List[str] = field(default_factory=list)  # solo funciones: tipos de parámetros
    ir_name: Optional[str] = None                    # nombre único usado en el IR
    is_global: bool = False
    used: bool = False        # se leyó al menos una vez (para la advertencia SEM900)

    def signature(self) -> str:
        if self.kind == "func":
            return f"{self.type}({', '.join(self.params)})"
        return self.type


class Scope:
    def __init__(self, name: str, parent: Optional["Scope"], depth: int) -> None:
        self.name = name
        self.parent = parent
        self.depth = depth
        self.symbols: Dict[str, Symbol] = {}


class SymbolTable:
    def __init__(self) -> None:
        self.global_scope = Scope("global", None, 0)
        self.current = self.global_scope
        self.scopes: List[Scope] = [self.global_scope]

    def enter_scope(self, name: str) -> Scope:
        scope = Scope(name, self.current, self.current.depth + 1)
        self.scopes.append(scope)
        self.current = scope
        return scope

    def exit_scope(self) -> None:
        assert self.current.parent is not None, "no se puede cerrar el ámbito global"
        self.current = self.current.parent

    def declare(self, sym: Symbol) -> bool:
        """Declara en el ámbito actual. False si el nombre ya existe en ESE ámbito."""
        if sym.name in self.current.symbols:
            return False
        self.current.symbols[sym.name] = sym
        return True

    def lookup_current(self, name: str) -> Optional[Symbol]:
        return self.current.symbols.get(name)

    def lookup(self, name: str) -> Optional[Symbol]:
        scope: Optional[Scope] = self.current
        while scope is not None:
            if name in scope.symbols:
                return scope.symbols[name]
            scope = scope.parent
        return None

    def dump(self) -> str:
        header = ("ÁMBITO", "NOMBRE", "CATEGORÍA", "TIPO", "LÍNEA:COL", "NOMBRE IR")
        names = {"var": "variable", "param": "parámetro", "func": "función"}
        rows = [header]
        for sc in self.scopes:
            for s in sc.symbols.values():
                cat = "global" if (s.kind == "var" and s.is_global) else names[s.kind]
                rows.append((sc.name, s.name, cat, s.signature(), f"{s.line}:{s.col}",
                             s.ir_name or "-"))
        w = [max(len(r[i]) for r in rows) for i in range(len(header))]
        out = []
        for i, r in enumerate(rows):
            out.append("  ".join(r[j].ljust(w[j]) for j in range(len(r))).rstrip())
            if i == 0:
                out.append("  ".join("-" * w[j] for j in range(len(r))))
        return "\n".join(out)
