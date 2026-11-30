# Arquitectura del compilador MiniESC

_MiniESC · Proyecto integrador de Compiladores (ESCOM-IPN, 5CV4). Autores: Isaac Cocoletzi Bautista, Edgar Correa Cano, Diego Emilio De la Rosa Gamiño, Oscar Moreno Juarez._

## 1. Visión general

Compilador incremental de tres etapas (front-end / middle-end / back-end). Cada fase tiene una
interfaz explícita —una función o clase con entrada y salida bien definidas— y sus propias
pruebas en `tests/`.

```
 fuente (.esc)
     │
     ▼
 ┌─────────┐ tokens  ┌────────┐  AST   ┌────────────┐  AST anotado  ┌───────────┐
 │  Lexer  │────────▶│ Parser │───────▶│ Semántico  │──────────────▶│ Generador │
 └─────────┘         └────────┘        │ + símbolos │               │  de IR    │
     FRONT-END                         └────────────┘               └─────┬─────┘
                                                                          │ IR (3 direcciones)
                                                                          ▼
                                                    MIDDLE-END      ┌───────────┐
                                                                    │Optimizador│
                                                                    └─────┬─────┘
                                                                          │ IR optimizado
                                                                          ▼
                                    BACK-END     ┌───────────────┐  asm   ┌────────────┐
                                                 │ Gen. de código│───────▶│  VM EduStack│
                                                 └───────────────┘        └────────────┘
```

## 2. Interfaces entre fases

| Fase | Módulo | Entrada → Salida |
|---|---|---|
| Léxica | `src/lexer/lexer.py` | `str` → `List[Token]` (lexema, tipo, línea, columna, valor) |
| Sintáctica | `src/parser/parser.py` | `List[Token]` → `Program` (AST) |
| AST | `src/ast/` | nodos (`nodes.py`), visitor (`visitor.py`), impresor (`printer.py`) |
| Símbolos | `src/semantic/symbols.py` | `SymbolTable` con ámbitos anidados |
| Semántica | `src/semantic/analyzer.py` | `Program` → `SymbolTable` + AST anotado (`.type`, `.symbol`) |
| IR | `src/ir/generator.py` | AST anotado → `IRProgram` (código de tres direcciones) |
| Optimización | `src/optimizer/optimizer.py` | `IRProgram` → `IRProgram` + estadísticas |
| Objeto | `src/backend/codegen.py` | `IRProgram` → texto ensamblador EduStack |
| Ejecución | `src/backend/vm.py` | ensamblador → salida del programa |
| Integración | `src/pipeline.py`, `src/main.py` | orquesta todo; CLI |

Todas las fases reportan a un `ErrorReporter` común (`src/common/errors.py`) en lugar de abortar,
por lo que se informan varios errores por ejecución. El pipeline se detiene tras la fase
sintáctica (si hubo errores) y tras la semántica, y **nunca genera código objetivo si hay errores**.

## 3. Decisiones de diseño relevantes

* **AST anotado en lugar de un árbol nuevo.** El análisis semántico escribe `type` y `symbol` en
  los nodos; el generador de IR los consume sin repetir la resolución de nombres.
* **Nombres únicos en el IR.** Cada declaración recibe un `ir_name` (`x`, `x.1`, ...) al
  analizarla, de modo que el sombreado de ámbitos desaparece antes de generar código. Los
  temporales (`%t1`) y las etiquetas (`L1`) no pueden chocar con identificadores del usuario porque
  `%`, `.` no son válidos en ellos.
* **Aritmética única.** `src/common/ints.py` implementa enteros de 32 bits (envoltura, división
  truncada); la usan tanto el plegado de constantes como la VM, para que optimizar no cambie
  los resultados.
* **Cortocircuito con saltos** en `&&` y `||`; orden de evaluación izquierda–derecha preservado
  aun cuando una llamada modifica una global (ver `stabilize` en `src/ir/generator.py`).

## 4. Representación intermedia (IR)

Código de tres direcciones, lineal, por función. Operandos: variables, temporales `%tN` y
constantes enteras (los booleanos son 0/1).

| Instrucción | Significado |
|---|---|
| `x = a` / `x = a op b` / `x = - a` / `x = ! a` | asignación y operaciones (`+ - * / % < <= > >= == !=`) |
| `L:` / `goto L` | etiqueta / salto incondicional |
| `ifFalse a goto L` / `ifTrue a goto L` | saltos condicionales |
| `param a` ... `x = call f, n` | paso de argumentos y llamada con `n` argumentos |
| `return [a]` | retorno |
| `print_int a`, `print_bool a`, `print_str "s"`, `print_sp`, `print_nl` | salida |
| `x = read` | lectura de un entero |

Ejemplo (`examples/artifacts/factorial/ir.txt`):

```
function factorial(n) -> int:
    %t1 = n <= 1
    ifFalse %t1 goto L1
    return 1
  L1:
    %t2 = n - 1
    param %t2
    %t3 = call factorial, 1
    %t4 = n * %t3
    return %t4
```

## 5. Optimizador (`-O1`)

Ocho transformaciones locales a cada función, repetidas hasta alcanzar un punto fijo:

1. Plegado de constantes.
2. Propagación de constantes y de copias dentro de un bloque básico.
3. Simplificaciones algebraicas (`x+0`, `x*1`, `x*0`, `x-x`, `x/1`, `x%1`, `x==x`, ...).
4. Reducción de fuerza (`x*2` → `x+x`).
5. Plegado de saltos condicionales con condición constante.
6. Eliminación de código inalcanzable, etiquetas sin uso y saltos al punto siguiente.
7. Eliminación de código muerto (asignaciones a variables que nunca se leen).
8. Fusión de temporales (`t = a+b; x = t` → `x = a+b`).

**Por qué preservan el comportamiento** (resumen; detalle en el documento técnico):

* El plegado usa la misma aritmética que la VM.
* Nunca se pliega ni se elimina una división/módulo que pueda fallar en ejecución (divisor que no
  sea una constante distinta de cero).
* Las propagaciones se limitan a un bloque básico: en cada etiqueta se olvidan los hechos; tras una
  llamada se olvidan las variables globales.
* Nunca se eliminan escrituras a globales, llamadas ni `read`; solo se descarta el *resultado* no
  usado de una llamada.
* La eliminación de código muerto cuenta usos en toda la función (conservadora respecto al orden).

Evidencia: `tests/ir/test_ir_optimizer.py` (casos dirigidos) y
`tests/end_to_end/test_differential.py` (250 programas aleatorios con salida idéntica con `-O0` y
`-O1`). Además se comprobó con *pruebas de mutación* que el conjunto detecta cuatro defectos
introducidos a propósito en el optimizador.

## 6. Máquina objetivo EduStack

Máquina de pila con memoria global y un marco de variables locales por llamada. Los programas
objeto son texto ensamblador (`.asm`) que la VM (`src/backend/vm.py`) carga, ensambla y ejecuta.

| Instrucción | Efecto |
|---|---|
| `PUSH n` / `POP` | apila una constante / descarta la cima |
| `LOAD s` / `STORE s` | lee / escribe la ranura local `s` |
| `GLOAD g` / `GSTORE g` | lee / escribe la variable global `g` |
| `ADD SUB MUL DIV MOD` | desapila `b`, `a`; apila `a op b` (32 bits con envoltura) |
| `NEG`, `NOT` | unarias |
| `LT LE GT GE EQ NE` | comparaciones; apilan 1 o 0 |
| `JMP L`, `JZ L`, `JNZ L` | salto; salto si la cima es 0 / distinta de 0 (desapila) |
| `CALL f n` | llama a `f` con `n` argumentos apilados (de izquierda a derecha) |
| `RET` / `RETV` | retorna con valor (lo deja en la pila del llamador) / sin valor |
| `PRINT_INT`, `PRINT_BOOL`, `PRINT_STR i`, `PRINT_SP`, `PRINT_NL` | salida |
| `READ` | lee un entero y lo apila |
| `HALT` | termina |

Formato del archivo: directivas `.string i "texto"`, `.global i nombre`, `.func nombre nparams nlocales`;
las etiquetas terminan en `:`; `;` inicia un comentario. La VM ejecuta primero `__init` (si hay
globales con inicializador) y después `main`. Errores de ejecución controlados: división entre
cero, desbordamiento de la pila de llamadas (10 000), límite de 20 millones de instrucciones y
entrada inválida.

## 7. Pruebas

| Carpeta | Qué verifica |
|---|---|
| `tests/lexical/` | tokens, posiciones, comentarios, errores léxicos |
| `tests/syntax/` | precedencia, asociatividad, `else` ambiguo, recuperación de errores |
| `tests/semantic/` | cada código `SEM*`, ámbitos, tabla de símbolos, advertencias |
| `tests/ir/` | forma del IR, cortocircuito, orden de evaluación, cada optimización y su seguridad |
| `tests/end_to_end/` | programas completos (`cases/`, con `.out` esperado, en `-O0` y `-O1`), programas inválidos (`invalid/`, con `.expect`), VM, línea de comandos (códigos de salida, archivos con BOM/CRLF) y prueba diferencial |

Ejecutar todo: `python -m unittest discover -s tests -t .`
