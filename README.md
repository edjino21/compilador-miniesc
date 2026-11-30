# MiniESC — compilador educativo

Proyecto integrador de **Compiladores** (ESCOM–IPN). Compila el lenguaje educativo **MiniESC**
(sintaxis tipo C: enteros, booleanos, funciones recursivas, `if/else`, `while`, `print`/`read`)
a código de una **máquina de pila (EduStack)** y lo ejecuta con un simulador incluido.

Fases implementadas: léxico → sintáctico (descendente recursivo LL(1)) → AST → tabla de
símbolos → análisis semántico → código intermedio de tres direcciones → **optimizador** →
generación de código objetivo → máquina virtual.

## Requisitos

* Python **3.11 o superior** (probado con 3.11, 3.12 y 3.13). No hay dependencias externas (solo biblioteca estándar).

## Instalación

No requiere instalación: clona o descomprime el repositorio y ejecuta desde su raíz.

## Compilar y ejecutar

Un único comando (`compiler.py`):

```
# Linux / macOS
python3 compiler.py examples/factorial.esc --run

# Windows (PowerShell)
py compiler.py examples\factorial.esc --run
```

Equivale a `python -m src.main examples/factorial.esc --run`.

| Opción | Efecto |
|---|---|
| *(sin opciones)* | compila y escribe el código objetivo en `build/<programa>.asm` |
| `--run` | además ejecuta el programa en la VM |
| `--stdin ARCHIVO` | entrada para `read` (si se omite, se lee del teclado) |
| `-O0` / `-O1` | sin optimización / con optimizador de IR (por defecto `-O1`) |
| `--tokens` `--ast` `--symbols` `--ir` `--ir-opt` `--asm` | imprime el artefacto de esa fase |
| `--emit DIR` | escribe todos los artefactos en `DIR` |
| `-o ARCHIVO` | ruta del código objetivo |
| `--trace` | traza de la ejecución de la VM (stderr) |
| `--version` | versión y autores |

Códigos de salida: `0` éxito, `1` errores de compilación, `2` archivo ilegible, `3` error de
ejecución.

### Ejemplos

```
python3 compiler.py examples/primos.esc --run
python3 compiler.py examples/entrada.esc --run --stdin examples/entrada.in
python3 compiler.py examples/optimizacion.esc --ir --ir-opt        # IR antes y después
python3 compiler.py examples/optimizacion.esc -O0 --run            # sin optimizar
python3 compiler.py examples/errores_semanticos.esc                # varios errores a la vez
```

Salida de un error (ejemplo real):

```
errores_semanticos.esc:20:14: error[SEM003] Semántico: no se puede inicializar 'b' de tipo bool con un valor de tipo int
        bool b = a;                // int -> bool
                 ^
```

## Pruebas

```
python3 -m unittest discover -s tests -t . -v      # Windows: py -m unittest discover -s tests -t . -v
```

148 pruebas organizadas por fase (`tests/lexical`, `syntax`, `semantic`, `ir`, `end_to_end`), que incluyen
programas completos con salida esperada, programas inválidos con los códigos de error esperados y una
**prueba diferencial** de 250 programas aleatorios que exige la misma salida con `-O0` y `-O1`.

## Artefactos de ejemplo

`examples/artifacts/<programa>/` contiene, para cuatro programas (`factorial`, `primos`,
`optimizacion`, `entrada`): `tokens.txt`, `ast.txt`, `symbols.txt`, `ir.txt`, `ir_opt.txt`,
`program.asm` y `output.txt`; y para los dos programas inválidos, `diagnosticos.txt`.
Se regeneran con `python3 tools/generate_artifacts.py`.

## Estructura

```
compiler.py                lanzador
src/
  lexer/  parser/  ast/  semantic/  ir/  optimizer/  backend/   una carpeta por fase
  common/                  diagnósticos y aritmética de 32 bits compartida
  pipeline.py  main.py     integración y CLI
docs/
  especificacion-lenguaje.md   gramatica.md   arquitectura.md
tests/                     pruebas por fase
examples/                  programas de ejemplo y artefactos generados
tools/                     ll1_analyzer.py (PRIMEROS/SIGUIENTES), generate_artifacts.py
build/                     código objetivo generado (no se versiona)
```

## Documentación

* [`docs/especificacion-lenguaje.md`](docs/especificacion-lenguaje.md) — léxico, tipos, operadores, precedencia, sentencias y catálogo de errores.
* [`docs/gramatica.md`](docs/gramatica.md) — gramática, transformaciones a LL(1), conflicto del `else`, PRIMEROS/SIGUIENTES.
* [`docs/arquitectura.md`](docs/arquitectura.md) — fases e interfaces, IR, optimizaciones, máquina objetivo, pruebas.

## Limitaciones conocidas

Sin arreglos, cadenas como valores, `for`, `break`/`continue` ni punto flotante; el optimizador
trabaja dentro de bloques básicos (sin análisis de flujo global). Detalle en el documento técnico.

## Entrega

La carpeta `entrega/` contiene el documento técnico (`Documento_Tecnico_Compilador_MiniESC.pdf`) y
el proyecto completo empaquetado (`compiler-project.zip`).

## Integrantes

* Isaac Cocoletzi Bautista
* Edgar Correa Cano
* Diego Emilio De la Rosa Gamiño
* Oscar Moreno Juarez
