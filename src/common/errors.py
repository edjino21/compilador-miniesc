# MiniESC · Proyecto integrador de Compiladores (ESCOM-IPN, 5CV4)
# Autores: Isaac Cocoletzi Bautista, Edgar Correa Cano, Diego Emilio De la Rosa Gamiño, Oscar Moreno Juarez
"""Diagnósticos (errores y advertencias) compartidos por todas las fases.

Cada fase recibe un ErrorReporter y acumula diagnósticos en lugar de abortar
en el primero: así el análisis continúa y se informan varios errores a la vez.
"""
from dataclasses import dataclass
from typing import List, Optional

KIND_LEX = "Léxico"
KIND_SYN = "Sintáctico"
KIND_SEM = "Semántico"


@dataclass(frozen=True)
class Diagnostic:
    code: str
    kind: str
    message: str
    line: int
    col: int
    severity: str = "error"  # "error" | "warning"

    def format(self, filename: str = "<entrada>", source_lines: Optional[List[str]] = None) -> str:
        head = (f"{filename}:{self.line}:{self.col}: {self.severity}[{self.code}] "
                f"{self.kind}: {self.message}")
        if source_lines and 1 <= self.line <= len(source_lines):
            # Los tabuladores se sustituyen por un espacio para que el cursor
            # (^) quede alineado con la columna reportada.
            text = source_lines[self.line - 1].rstrip("\r\n").replace("\t", " ")
            caret = " " * (max(self.col, 1) - 1) + "^"
            return f"{head}\n    {text}\n    {caret}"
        return head


class ErrorReporter:
    def __init__(self) -> None:
        self.diagnostics: List[Diagnostic] = []

    def error(self, code: str, kind: str, message: str, line: int, col: int) -> None:
        self.diagnostics.append(Diagnostic(code, kind, message, line, col, "error"))

    def warning(self, code: str, kind: str, message: str, line: int, col: int) -> None:
        self.diagnostics.append(Diagnostic(code, kind, message, line, col, "warning"))

    @property
    def errors(self) -> List[Diagnostic]:
        return [d for d in self.diagnostics if d.severity == "error"]

    @property
    def warnings(self) -> List[Diagnostic]:
        return [d for d in self.diagnostics if d.severity == "warning"]

    @property
    def has_errors(self) -> bool:
        return any(d.severity == "error" for d in self.diagnostics)

    def sorted(self) -> List[Diagnostic]:
        return sorted(self.diagnostics, key=lambda d: (d.line, d.col))

    def format_all(self, filename: str, source: str) -> str:
        lines = source.splitlines()
        return "\n".join(d.format(filename, lines) for d in self.sorted())


# Catálogo de códigos (se documenta en docs/ y en el PDF).
CATALOG = {
    "LEX001": "Carácter ilegal",
    "LEX002": "Cadena sin cerrar",
    "LEX003": "Comentario de bloque sin cerrar",
    "LEX004": "Literal entero fuera de rango (32 bits)",
    "LEX005": "Número mal formado",
    "LEX006": "Secuencia de escape inválida",
    "SIN001": "Token inesperado (se esperaba otro)",
    "SIN002": "Declaración, sentencia o expresión inválida",
    "SIN003": "Uso indebido de void / funciones anidadas / cadena fuera de print",
    "SEM001": "Identificador no declarado",
    "SEM002": "Redeclaración en el mismo ámbito",
    "SEM003": "Tipos incompatibles en asignación o inicialización",
    "SEM004": "Operando de tipo inválido para el operador",
    "SEM005": "Condición no booleana",
    "SEM006": "Se llama a algo que no es una función",
    "SEM007": "Número de argumentos incorrecto",
    "SEM008": "Tipo de argumento incorrecto",
    "SEM009": "Uso incorrecto de return",
    "SEM010": "Función no void puede terminar sin retornar",
    "SEM011": "Falta main o su firma es incorrecta",
    "SEM012": "Función usada como variable",
    "SEM013": "Expresión void usada como valor",
    "SEM014": "División entre cero constante",
    "SEM015": "read solo admite variables int",
    "SEM900": "Advertencia: variable declarada pero nunca leída",
}
