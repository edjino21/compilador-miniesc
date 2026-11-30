# MiniESC · Proyecto integrador de Compiladores (ESCOM-IPN, 5CV4)
# Autores: Isaac Cocoletzi Bautista, Edgar Correa Cano, Diego Emilio De la Rosa Gamiño, Oscar Moreno Juarez
from .generator import IRGenerator
from .instructions import Instr, IRFunction, IRProgram

__all__ = ["IRGenerator", "Instr", "IRFunction", "IRProgram"]
