; Código objetivo EduStack (máquina de pila) generado por MiniESC
.string 0 "suma ="
.string 1 "máximo ="
.string 2 "promedio ="
.string 3 "sin datos"

.func maximo 2 3
    LOAD 0    ; a
    LOAD 1    ; b
    GT
    STORE 2   ; %t1
    LOAD 2    ; %t1
    JZ L1
    LOAD 0    ; a
    RET
L1:
    LOAD 1    ; b
    RET

.func main 0 8
    PUSH 0
    STORE 0   ; n
    READ
    STORE 0   ; n
    PUSH 0
    STORE 1   ; suma
    PUSH -2147483647
    STORE 2   ; mayor
    PUSH 0
    STORE 3   ; i
L2:
    LOAD 3    ; i
    LOAD 0    ; n
    LT
    STORE 4   ; %t2
    LOAD 4    ; %t2
    JZ L3
    PUSH 0
    STORE 5   ; v
    READ
    STORE 5   ; v
    LOAD 1    ; suma
    LOAD 5    ; v
    ADD
    STORE 1   ; suma
    LOAD 2    ; mayor
    LOAD 5    ; v
    CALL maximo 2
    STORE 2   ; mayor
    LOAD 3    ; i
    PUSH 1
    ADD
    STORE 3   ; i
    JMP L2
L3:
    PRINT_STR 0
    PRINT_SP
    LOAD 1    ; suma
    PRINT_INT
    PRINT_NL
    PRINT_STR 1
    PRINT_SP
    LOAD 2    ; mayor
    PRINT_INT
    PRINT_NL
    LOAD 0    ; n
    PUSH 0
    GT
    STORE 6   ; %t6
    LOAD 6    ; %t6
    JZ L5
    PRINT_STR 2
    PRINT_SP
    LOAD 1    ; suma
    LOAD 0    ; n
    DIV
    STORE 7   ; %t7
    LOAD 7    ; %t7
    PRINT_INT
    PRINT_NL
    JMP L4
L5:
    PRINT_STR 3
    PRINT_NL
L4:
    RETV
