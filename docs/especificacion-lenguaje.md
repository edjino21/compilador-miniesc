# Especificación del lenguaje MiniESC (versión 1.0)

_MiniESC · Proyecto integrador de Compiladores (ESCOM-IPN, 5CV4). Autores: Isaac Cocoletzi Bautista, Edgar Correa Cano, Diego Emilio De la Rosa Gamiño, Oscar Moreno Juarez._

MiniESC es un lenguaje imperativo, estáticamente tipado y de tamaño controlado, con sintaxis
cercana a C. Los programas se guardan en archivos `.esc`.

## 1. Estructura de un programa

Un programa es una secuencia de **declaraciones de nivel superior**: variables globales y
funciones, en cualquier orden. Debe existir exactamente una función `func void main()` (sin
parámetros), que es el punto de entrada.

```
int contador = 0;                  // variable global

func int doble(int n) {            // función con parámetro y retorno
    return n * 2;
}

func void main() {                 // punto de entrada
    print("doble de 4:", doble(4));
}
```

Las funciones pueden usarse antes de su definición textual (recursión mutua permitida). Las
variables globales son visibles en todas las funciones, aunque se declaren después.

## 2. Léxico

| Categoría | Patrón / lista |
|---|---|
| Identificador | `[A-Za-z_][A-Za-z0-9_]*` (solo ASCII), distinto de una palabra reservada |
| Literal entero | `[0-9]+`, valor máximo 2147483647 |
| Literal cadena | `"..."` con escapes `\n` `\t` `\"` `\\`; no puede cruzar líneas |
| Palabras reservadas | `func int bool void if else while return print read true false` |
| Operadores | `+ - * / % < <= > >= == != && \|\| ! =` |
| Puntuación | `( ) { } , ;` |
| Comentarios | `// hasta fin de línea` y `/* de bloque, no anidan */` (se ignoran) |
| Espacios | espacio, tabulador, `\r`, `\n` (se ignoran) |

Siempre se aplica la coincidencia más larga (`<=` es un token, no `<` y `=`). Un número
pegado a letras (`12ab`) es un error léxico, no dos tokens.

## 3. Tipos

| Tipo | Valores | Notas |
|---|---|---|
| `int` | enteros de 32 bits con signo | aritmética **con envoltura** (`2147483647 + 1` = `-2147483648`) |
| `bool` | `true`, `false` | internamente 0/1; se imprime como `true`/`false` |
| `void` | — | solo como tipo de retorno de funciones |

No hay conversiones implícitas entre tipos. Las cadenas **no** son un tipo de dato: los
literales de cadena solo pueden aparecer como argumentos de `print`.

## 4. Declaraciones y ámbitos

* `tipo nombre;` o `tipo nombre = expresión;`  (tipo: `int` o `bool`).
* Una variable **sin inicializador vale `0` / `false`** cada vez que se ejecuta su declaración
  (comportamiento determinista, no hay valores indefinidos).
* Las variables globales con inicializador se evalúan en orden textual antes de `main`.
* Cada `{ ... }` abre un ámbito. Un nombre interno puede **ocultar** (sombrear) a uno externo;
  redeclarar un nombre en el *mismo* ámbito es un error. Los parámetros y las variables del bloque
  más externo de una función comparten ámbito (como en C).
* En `int x = e;` la expresión `e` se evalúa **antes** de que `x` exista: `int x = x;` es un
  error de identificador no declarado.
* El cuerpo de un `if`/`while` que no es bloque tiene también su propio ámbito.

## 5. Expresiones

Precedencia, de **mayor a menor**; todos los binarios asocian por la izquierda:

| Nivel | Operadores | Operandos → resultado |
|---|---|---|
| 1 | `-` (unario), `!` | `int → int`, `bool → bool` |
| 2 | `*` `/` `%` | `int, int → int` |
| 3 | `+` `-` | `int, int → int` |
| 4 | `<` `<=` `>` `>=` | `int, int → bool` |
| 5 | `==` `!=` | `T, T → bool` (T = `int` o `bool`) |
| 6 | `&&` | `bool, bool → bool` (cortocircuito) |
| 7 | `\|\|` | `bool, bool → bool` (cortocircuito) |

* `/` trunca hacia cero y `%` toma el signo del dividendo (como C): `-7 / 2 = -3`, `-7 % 2 = -1`.
* La división o el módulo por cero se detecta en compilación si el divisor es el literal `0`
  (error `SEM014`) y en ejecución en cualquier otro caso (error de ejecución).
* La evaluación es de izquierda a derecha, incluidos los argumentos de una llamada.
* La asignación es una **sentencia**, no una expresión.

## 6. Sentencias

| Sentencia | Forma |
|---|---|
| Declaración | `int x = 1;` |
| Asignación | `x = expr;` |
| Bloque | `{ sentencias }` |
| Condicional | `if (cond) sent` y `if (cond) sent else sent` — el `else` pertenece al `if` más cercano |
| Ciclo | `while (cond) sent` |
| Retorno | `return;` (en `void`) / `return expr;` |
| Salida | `print(arg, arg, ...);` — separa los argumentos con un espacio y termina con salto de línea. Cada `arg` es una expresión `int`/`bool` o un literal de cadena |
| Entrada | `read(variable);` — lee un entero (separado por espacios/saltos de línea) en una variable `int` |
| Llamada | `f(a, b);` — el valor de retorno, si lo hay, se descarta |

Las condiciones de `if` y `while` deben ser `bool` (no existe "0 es falso").

## 7. Funciones

```
func tipo_retorno nombre(tipo p1, tipo p2) { ... }
```

* `tipo_retorno`: `int`, `bool` o `void`. Los parámetros son `int` o `bool`, por valor.
* Una función no `void` debe retornar un valor en **todos** los caminos de ejecución (un `while`
  no garantiza retorno, salvo `while (true)`).
* Se permite recursión (directa y mutua). La VM limita la profundidad a 10 000 llamadas.
* No hay funciones anidadas ni sobrecarga.

## 8. Catálogo de errores

| Código | Fase | Descripción |
|---|---|---|
| LEX001 | Léxico | Carácter ilegal (con sugerencia para `&` y `\|`) |
| LEX002 | Léxico | Cadena sin cerrar |
| LEX003 | Léxico | Comentario de bloque sin cerrar |
| LEX004 | Léxico | Literal entero fuera de rango de 32 bits |
| LEX005 | Léxico | Número mal formado (`12ab`) |
| LEX006 | Léxico | Secuencia de escape inválida |
| SIN001 | Sintáctico | Token inesperado (se esperaba otro) |
| SIN002 | Sintáctico | Declaración, sentencia o expresión inválida |
| SIN003 | Sintáctico | `void` como tipo de variable / función anidada / cadena fuera de `print` |
| SEM001 | Semántico | Identificador (variable o función) no declarado |
| SEM002 | Semántico | Redeclaración en el mismo ámbito |
| SEM003 | Semántico | Tipos incompatibles en asignación o inicialización |
| SEM004 | Semántico | Operando de tipo inválido para el operador |
| SEM005 | Semántico | Condición que no es `bool` |
| SEM006 | Semántico | Se llama a algo que no es una función |
| SEM007 | Semántico | Número de argumentos incorrecto |
| SEM008 | Semántico | Tipo de argumento incorrecto |
| SEM009 | Semántico | `return` incorrecto (valor en `void`, sin valor, o de otro tipo) |
| SEM010 | Semántico | Función no `void` puede terminar sin retornar |
| SEM011 | Semántico | Falta `main` o su firma no es `func void main()` |
| SEM012 | Semántico | Función usada como variable |
| SEM013 | Semántico | Expresión `void` usada como valor |
| SEM014 | Semántico | División o módulo entre cero constante |
| SEM015 | Semántico | `read` sobre una variable que no es `int` |
| SEM900 | Advertencia | Variable declarada pero nunca leída |

Formato de un diagnóstico: `archivo:línea:columna: error[CÓDIGO] Fase: mensaje`, seguido de la
línea de código y un cursor `^` en la columna del problema.

## 9. Límites conocidos (decisiones de alcance)

* Sin arreglos, cadenas como valores, `for`, `break`/`continue`, tipos definidos por el usuario ni
  punto flotante.
* Sin análisis de "variable usada antes de asignar" (no hace falta: toda variable tiene valor).
* No hay análisis de flujo de datos entre bloques en el optimizador (ver `arquitectura.md`).
