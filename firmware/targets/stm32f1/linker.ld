/**
 * linker.ld — STM32F103xE memory layout
 *
 * Flash: 256KB at 0x08000000
 * RAM:   64KB  at 0x20000000
 */
MEMORY
{
    FLASH (rx)  : ORIGIN = 0x08000000, LENGTH = 256K
    RAM   (rwx) : ORIGIN = 0x20000000, LENGTH = 64K
}

ENTRY(Reset_Handler)

SECTIONS
{
    /* ── Vectors + code in flash ─────────────────────────── */
    .vectors :
    {
        KEEP(*(.vectors))
    } > FLASH

    .text :
    {
        *(.text*)
        *(.rodata*)
        . = ALIGN(4);
    } > FLASH

    /* ── Initialised data: stored in flash, copied to RAM ── */
    _data_load = LOADADDR(.data);

    .data :
    {
        _data_start = .;
        *(.data*)
        . = ALIGN(4);
        _data_end = .;
    } > RAM AT > FLASH

    /* ── Zero-init BSS in RAM ──────────────────────────────  */
    .bss :
    {
        _bss_start = .;
        *(.bss*)
        *(COMMON)
        . = ALIGN(4);
        _bss_end = .;
    } > RAM

    /* ── Stack at top of RAM ─────────────────────────────── */
    .stack (NOLOAD) :
    {
        *(.stack)
    } > RAM

    /* ── Symbols used by startup.s ───────────────────────── */
    _stack_top = ORIGIN(RAM) + LENGTH(RAM);
}
