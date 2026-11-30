; Código objetivo EduStack (máquina de pila) generado por MiniESC
.string 0 "es primo"
.string 1 "total:"
.string 2 "¿hay más de 10?"
.global 0 contados

.func __init 0 0
    PUSH 0
    GSTORE 0  ; contados
    RETV

.func es_primo 1 7
    LOAD 0    ; n
    PUSH 2
    LT
    STORE 1   ; %t1
    LOAD 1    ; %t1
    JZ L1
    PUSH 0
    RET
L1:
    PUSH 2
    STORE 2   ; d
L2:
    LOAD 2    ; d
    LOAD 2    ; d
    MUL
    STORE 3   ; %t2
    LOAD 3    ; %t2
    LOAD 0    ; n
    LE
    STORE 4   ; %t3
    LOAD 4    ; %t3
    JZ L3
    LOAD 0    ; n
    LOAD 2    ; d
    MOD
    STORE 5   ; %t4
    LOAD 5    ; %t4
    PUSH 0
    EQ
    STORE 6   ; %t5
    LOAD 6    ; %t5
    JZ L4
    PUSH 0
    RET
L4:
    LOAD 2    ; d
    PUSH 1
    ADD
    STORE 2   ; d
    JMP L2
L3:
    PUSH 1
    RET

.func main 0 10
    PUSH 30
    STORE 0   ; limite
    PUSH 2
    STORE 1   ; n
L5:
    LOAD 1    ; n
    LOAD 0    ; limite
    LE
    STORE 2   ; %t1
    LOAD 2    ; %t1
    JZ L6
    LOAD 1    ; n
    CALL es_primo 1
    STORE 3   ; %t4
    LOAD 3    ; %t4
    JZ L9
    LOAD 1    ; n
    PUSH 2
    MOD
    STORE 4   ; %t5
    LOAD 4    ; %t5
    PUSH 1
    EQ
    STORE 5   ; %t6
    LOAD 5    ; %t6
    JZ L9
    PUSH 1
    STORE 6   ; %t3
    JMP L10
L9:
    PUSH 0
    STORE 6   ; %t3
L10:
    LOAD 6    ; %t3
    JNZ L7
    LOAD 1    ; n
    PUSH 2
    EQ
    STORE 7   ; %t7
    LOAD 7    ; %t7
    JNZ L7
    PUSH 0
    STORE 8   ; %t2
    JMP L8
L7:
    PUSH 1
    STORE 8   ; %t2
L8:
    LOAD 8    ; %t2
    JZ L11
    LOAD 1    ; n
    PRINT_INT
    PRINT_SP
    PRINT_STR 0
    PRINT_NL
    GLOAD 0   ; contados
    PUSH 1
    ADD
    GSTORE 0  ; contados
L11:
    LOAD 1    ; n
    PUSH 1
    ADD
    STORE 1   ; n
    JMP L5
L6:
    PRINT_STR 1
    PRINT_SP
    GLOAD 0   ; contados
    PRINT_INT
    PRINT_NL
    PRINT_STR 2
    PRINT_SP
    GLOAD 0   ; contados
    PUSH 10
    GT
    STORE 9   ; %t10
    LOAD 9    ; %t10
    PRINT_BOOL
    PRINT_NL
    RETV
