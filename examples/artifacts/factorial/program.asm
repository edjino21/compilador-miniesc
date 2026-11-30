; Código objetivo EduStack (máquina de pila) generado por MiniESC
.string 0 "factorial de"
.string 1 "="

.func factorial 1 5
    LOAD 0    ; n
    PUSH 1
    LE
    STORE 1   ; %t1
    LOAD 1    ; %t1
    JZ L1
    PUSH 1
    RET
L1:
    LOAD 0    ; n
    PUSH 1
    SUB
    STORE 2   ; %t2
    LOAD 2    ; %t2
    CALL factorial 1
    STORE 3   ; %t3
    LOAD 0    ; n
    LOAD 3    ; %t3
    MUL
    STORE 4   ; %t4
    LOAD 4    ; %t4
    RET

.func factorial_iter 1 4
    PUSH 1
    STORE 1   ; acc
    PUSH 2
    STORE 2   ; i
L2:
    LOAD 2    ; i
    LOAD 0    ; n
    LE
    STORE 3   ; %t1
    LOAD 3    ; %t1
    JZ L3
    LOAD 1    ; acc
    LOAD 2    ; i
    MUL
    STORE 1   ; acc
    LOAD 2    ; i
    PUSH 1
    ADD
    STORE 2   ; i
    JMP L2
L3:
    LOAD 1    ; acc
    RET

.func main 0 4
    PUSH 1
    STORE 0   ; k
L4:
    LOAD 0    ; k
    PUSH 10
    LE
    STORE 1   ; %t1
    LOAD 1    ; %t1
    JZ L5
    PRINT_STR 0
    PRINT_SP
    LOAD 0    ; k
    PRINT_INT
    PRINT_SP
    PRINT_STR 1
    PRINT_SP
    LOAD 0    ; k
    CALL factorial 1
    STORE 2   ; %t2
    LOAD 2    ; %t2
    PRINT_INT
    PRINT_SP
    LOAD 0    ; k
    CALL factorial_iter 1
    STORE 3   ; %t3
    LOAD 3    ; %t3
    PRINT_INT
    PRINT_NL
    LOAD 0    ; k
    PUSH 1
    ADD
    STORE 0   ; k
    JMP L4
L5:
    RETV
