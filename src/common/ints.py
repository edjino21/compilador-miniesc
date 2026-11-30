# MiniESC · Proyecto integrador de Compiladores (ESCOM-IPN, 5CV4)
# Autores: Isaac Cocoletzi Bautista, Edgar Correa Cano, Diego Emilio De la Rosa Gamiño, Oscar Moreno Juarez
"""Aritmética entera de 32 bits con signo, compartida por optimizador y VM.

El plegado de constantes (optimizador) y la ejecución (VM) DEBEN dar el mismo
resultado; por eso ambas usan estas funciones y no el operador de Python
directamente (que tiene enteros ilimitados y división con piso).
"""

INT_MIN = -(2 ** 31)
INT_MAX = 2 ** 31 - 1


def wrap32(x: int) -> int:
    x &= 0xFFFFFFFF
    return x - 0x100000000 if x & 0x80000000 else x


def idiv(a: int, b: int) -> int:
    """División que trunca hacia cero (como C). Precondición: b != 0."""
    q = abs(a) // abs(b)
    if (a < 0) != (b < 0):
        q = -q
    return wrap32(q)


def imod(a: int, b: int) -> int:
    """Residuo con el signo del dividendo (como C). Precondición: b != 0."""
    r = abs(a) % abs(b)
    return -r if a < 0 else r
