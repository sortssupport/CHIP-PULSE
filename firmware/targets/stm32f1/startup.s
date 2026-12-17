/**
 * startup.s — ARM Cortex-M3 startup for STM32F103xE
 *
 * Sets up vector table, copies .data from flash to RAM,
 * zeros .bss, then calls main().
 */
    .syntax unified
    .cpu cortex-m3
    .thumb

/* ── Stack ─────────────────────────────────────────────────── */
    .section .stack, "aw", %nobits
    .align 3
    .globl _stack_end
_stack_start:
    .space 0x2000          /* 8KB stack */
_stack_end:

/* ── Vector table ─────────────────────────────────────────── */
    .section .vectors, "ax"
    .align 2
    .globl _vectors
_vectors:
    .word  _stack_end          /* Initial Stack Pointer */
    .word  Reset_Handler       /* Reset */
    .word  Default_Handler     /* NMI */
    .word  Default_Handler     /* HardFault */
    .word  Default_Handler     /* MemManage */
    .word  Default_Handler     /* BusFault */
    .word  Default_Handler     /* UsageFault */
    .word  0                   /* Reserved */
    .word  0
    .word  0
    .word  0
    .word  Default_Handler     /* SVCall */
    .word  Default_Handler     /* Debug Monitor */
    .word  0
    .word  Default_Handler     /* PendSV */
    .word  SysTick_Handler     /* SysTick */
    /* External IRQs — fill with Default_Handler */
    .rept  68
    .word  Default_Handler
    .endr

/* ── Reset handler ─────────────────────────────────────────── */
    .section .text
    .thumb_func
    .globl Reset_Handler
Reset_Handler:
    /* Copy .data from flash (LMA) to RAM (VMA) */
    ldr  r0, =_data_start
    ldr  r1, =_data_end
    ldr  r2, =_data_load
    b    copy_check
copy_loop:
    ldr  r3, [r2], #4
    str  r3, [r0], #4
copy_check:
    cmp  r0, r1
    blt  copy_loop

    /* Zero .bss */
    ldr  r0, =_bss_start
    ldr  r1, =_bss_end
    mov  r2, #0
    b    bss_check
bss_loop:
    str  r2, [r0], #4
bss_check:
    cmp  r0, r1
    blt  bss_loop

    /* Call main */
    bl   main

    /* Hang if main returns */
hang:
    b    hang

/* ── Default IRQ handler (infinite loop) ──────────────────── */
    .thumb_func
    .globl Default_Handler
Default_Handler:
    b    Default_Handler

/* ── SysTick_Handler declared weak — overridden in system_hal.c */
    .thumb_func
    .weak SysTick_Handler
SysTick_Handler:
    b    SysTick_Handler

    .end
