# Gramática de MiniESC

_MiniESC · Proyecto integrador de Compiladores (ESCOM-IPN, 5CV4). Autores: Isaac Cocoletzi Bautista, Edgar Correa Cano, Diego Emilio De la Rosa Gamiño, Oscar Moreno Juarez._

## 1. Gramática en EBNF (legible)

```
programa      = { declaracion } EOF ;
declaracion   = funcDecl | varDecl ;
funcDecl      = "func" retType IDENT "(" [ params ] ")" bloque ;
params        = param { "," param } ;
param         = varType IDENT ;
varDecl       = varType IDENT [ "=" expr ] ";" ;
retType       = varType | "void" ;
varType       = "int" | "bool" ;

bloque        = "{" { sentencia } "}" ;
sentencia     = varDecl | bloque | ifStmt | whileStmt | returnStmt
              | printStmt | readStmt | simpleStmt ;
ifStmt        = "if" "(" expr ")" sentencia [ "else" sentencia ] ;
whileStmt     = "while" "(" expr ")" sentencia ;
returnStmt    = "return" [ expr ] ";" ;
printStmt     = "print" "(" printArg { "," printArg } ")" ";" ;
printArg      = expr | STRING ;
readStmt      = "read" "(" IDENT ")" ";" ;
simpleStmt    = IDENT ( "=" expr | "(" [ args ] ")" ) ";" ;
args          = expr { "," expr } ;

expr          = orExpr ;
orExpr        = andExpr { "||" andExpr } ;
andExpr       = eqExpr  { "&&" eqExpr } ;
eqExpr        = relExpr { ( "==" | "!=" ) relExpr } ;
relExpr       = addExpr { ( "<" | "<=" | ">" | ">=" ) addExpr } ;
addExpr       = mulExpr { ( "+" | "-" ) mulExpr } ;
mulExpr       = unary   { ( "*" | "/" | "%" ) unary } ;
unary         = ( "-" | "!" ) unary | primary ;
primary       = INT | "true" | "false" | IDENT [ "(" [ args ] ")" ] | "(" expr ")" ;
```

## 2. Transformaciones para obtener una gramática LL(1)

El método de análisis es **descendente recursivo predictivo** con un símbolo de preanálisis.
Partiendo de la gramática natural se aplicaron:

1. **Eliminación de recursión izquierda.** La definición natural `E -> E + T | T` no puede
   analizarse de arriba hacia abajo (bucle infinito). Para cada nivel de precedencia se
   transforma en `E -> T E'`, `E' -> + T E' | ε`. En el parser la cola `E'` se implementa como un
   bucle `while`, y el árbol se construye con **asociatividad izquierda** (`a - b - c` =
   `(a - b) - c`). Se aplicó a `||`, `&&`, `==`/`!=`, relacionales, aditivos y multiplicativos.
2. **Factorización izquierda.** Una asignación `x = e;` y una llamada `f(a);` empiezan con
   `IDENT`; igualmente, `Primary` empieza con `IDENT` tanto para variable como para llamada. Se
   factorizó el prefijo común: `SimpleStmt -> ident SimpleRest ;`,
   `SimpleRest -> = Expr | ( ArgsOpt )`, `Primary -> ident PrimaryRest`,
   `PrimaryRest -> ( ArgsOpt ) | ε`.
3. **Distinción `VarType` / `RetType`.** `void` solo es válido como tipo de retorno. Separarlo en
   la gramática hace que `FIRST(VarDecl) = {int, bool}` no incluya `void` y que el parser pueda
   informar un error específico (`SIN003`) si aparece `void x;`.
4. **Expansión de EBNF a BNF.** Las repeticiones `{ }` y opciones `[ ]` se expanden con
   no terminales auxiliares (`...Tail`, `...Opt`) para poder calcular PRIMEROS/SIGUIENTES.
   La gramática BNF resultante tiene **50 no terminales y 92 producciones** (ver
   `tools/ll1_analyzer.py`).

## 3. El único conflicto LL(1): el `else` ambiguo

```
IfStmt  -> if ( Expr ) Stmt ElseOpt
ElseOpt -> else Stmt | ε
```

`else` pertenece a PRIMEROS(`else Stmt`) y también a SIGUIENTES(`ElseOpt`) (porque `Stmt` puede ser
otro `if`). Es la ambigüedad clásica del *dangling else*; `tools/ll1_analyzer.py` la reporta como
el **único** conflicto de toda la gramática. **Resolución:** el parser es *voraz*: si el
siguiente token es `else`, lo consume y lo asocia con el `if` más cercano, lo que coincide con C
y Java. La prueba `test_dangling_else_binds_to_nearest_if` verifica este comportamiento.

## 4. Método de análisis y recuperación de errores

* **Parser:** descendente recursivo, un método por no terminal (`src/parser/parser.py`).
* **Errores:** *modo pánico* con puntos de sincronización.
  * Dentro de un bloque, un error en una sentencia se captura, se descartan tokens hasta un `;`
    (consumido), un `}` que cierre el bloque dañado, o el inicio de una sentencia
    (`int bool if while return print read`), respetando las llaves anidadas; el análisis continúa
    con la sentencia siguiente.
  * En el nivel superior se descarta hasta la siguiente declaración (`func int bool`) fuera de
    llaves.
  * Un `;` o `)` omitido se reporta **justo después del token anterior**, que es donde el
    programador espera verlo.
  * Los errores léxicos no detienen al parser, de modo que se informan ambos tipos.

## 5. Tablas PRIMEROS / SIGUIENTES (calculadas)

Generadas con `python tools/ll1_analyzer.py --markdown`. `ε` no se lista en PRIMEROS; la columna
¿Anulable? indica si el no terminal deriva la cadena vacía.

| No terminal | ¿Anulable? | PRIMEROS | SIGUIENTES |
|---|---|---|---|
| Program | sí | bool, func, int | $ |
| DeclList | sí | bool, func, int | $ |
| Decl | no | bool, func, int | $, bool, func, int |
| FuncDecl | no | func | $, bool, func, int |
| RetType | no | bool, int, void | ident |
| VarType | no | bool, int | ident |
| ParamsOpt | sí | bool, int | ) |
| Params | no | bool, int | ) |
| ParamsTail | sí | , | ) |
| Param | no | bool, int | ), , |
| VarDecl | no | bool, int | $, bool, else, func, ident, if, int, print, read, return, while, {, } |
| InitOpt | sí | = | ; |
| Block | no | { | $, bool, else, func, ident, if, int, print, read, return, while, {, } |
| StmtList | sí | bool, ident, if, int, print, read, return, while, { | } |
| Stmt | no | bool, ident, if, int, print, read, return, while, { | bool, else, ident, if, int, print, read, return, while, {, } |
| IfStmt | no | if | bool, else, ident, if, int, print, read, return, while, {, } |
| ElseOpt | sí | else | bool, else, ident, if, int, print, read, return, while, {, } |
| WhileStmt | no | while | bool, else, ident, if, int, print, read, return, while, {, } |
| ReturnStmt | no | return | bool, else, ident, if, int, print, read, return, while, {, } |
| ExprOpt | sí | !, (, -, false, ident, intlit, true | ; |
| PrintStmt | no | print | bool, else, ident, if, int, print, read, return, while, {, } |
| PrintArgs | no | !, (, -, false, ident, intlit, string, true | ) |
| PrintArgsTail | sí | , | ) |
| PrintArg | no | !, (, -, false, ident, intlit, string, true | ), , |
| ReadStmt | no | read | bool, else, ident, if, int, print, read, return, while, {, } |
| SimpleStmt | no | ident | bool, else, ident, if, int, print, read, return, while, {, } |
| SimpleRest | no | (, = | ; |
| ArgsOpt | sí | !, (, -, false, ident, intlit, true | ) |
| Args | no | !, (, -, false, ident, intlit, true | ) |
| ArgsTail | sí | , | ) |
| Expr | no | !, (, -, false, ident, intlit, true | ), ,, ; |
| OrExpr | no | !, (, -, false, ident, intlit, true | ), ,, ; |
| OrTail | sí | \|\| | ), ,, ; |
| AndExpr | no | !, (, -, false, ident, intlit, true | ), ,, ;, \|\| |
| AndTail | sí | && | ), ,, ;, \|\| |
| EqExpr | no | !, (, -, false, ident, intlit, true | &&, ), ,, ;, \|\| |
| EqTail | sí | !=, == | &&, ), ,, ;, \|\| |
| EqOp | no | !=, == | !, (, -, false, ident, intlit, true |
| RelExpr | no | !, (, -, false, ident, intlit, true | !=, &&, ), ,, ;, ==, \|\| |
| RelTail | sí | <, <=, >, >= | !=, &&, ), ,, ;, ==, \|\| |
| RelOp | no | <, <=, >, >= | !, (, -, false, ident, intlit, true |
| AddExpr | no | !, (, -, false, ident, intlit, true | !=, &&, ), ,, ;, <, <=, ==, >, >=, \|\| |
| AddTail | sí | +, - | !=, &&, ), ,, ;, <, <=, ==, >, >=, \|\| |
| AddOp | no | +, - | !, (, -, false, ident, intlit, true |
| MulExpr | no | !, (, -, false, ident, intlit, true | !=, &&, ), +, ,, -, ;, <, <=, ==, >, >=, \|\| |
| MulTail | sí | %, *, / | !=, &&, ), +, ,, -, ;, <, <=, ==, >, >=, \|\| |
| MulOp | no | %, *, / | !, (, -, false, ident, intlit, true |
| Unary | no | !, (, -, false, ident, intlit, true | !=, %, &&, ), *, +, ,, -, /, ;, <, <=, ==, >, >=, \|\| |
| Primary | no | (, false, ident, intlit, true | !=, %, &&, ), *, +, ,, -, /, ;, <, <=, ==, >, >=, \|\| |
| PrimaryRest | sí | ( | !=, %, &&, ), *, +, ,, -, /, ;, <, <=, ==, >, >=, \|\| |


Conflictos LL(1) detectados: **1**
- `ElseOpt` con `else`: `ElseOpt -> else Stmt` frente a `ElseOpt -> ε` (resuelto con la regla voraz de la sección 3).
