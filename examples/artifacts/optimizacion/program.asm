; Código objetivo EduStack (máquina de pila) generado por MiniESC

.func calcula 1 4
    LOAD 0    ; x
    LOAD 0    ; x
    ADD
    STORE 1   ; %t7
    LOAD 0    ; x
    LOAD 1    ; %t7
    ADD
    STORE 2   ; %t9
    LOAD 2    ; %t9
    PUSH 10
    ADD
    STORE 3   ; %t10
    LOAD 3    ; %t10
    RET

.func main 0 2
    PUSH 7
    CALL calcula 1
    STORE 0   ; %t1
    LOAD 0    ; %t1
    PRINT_INT
    PRINT_NL
    PUSH -3
    CALL calcula 1
    STORE 1   ; %t3
    LOAD 1    ; %t3
    PRINT_INT
    PRINT_NL
    RETV
