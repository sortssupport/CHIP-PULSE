import os

target = r'f:/office/main_project/backend/agents/flasher-ai-agent/backend/ide_service.py'
with open(target, 'r', encoding='utf-8') as f:
    text = f.read()

idx1 = text.find('linker_content = f"""')
idx2 = text.find('with open(linker_path', idx1)
print('idx1:', idx1, 'idx2:', idx2)

new_code = '''linker_content = (
            "MEMORY\\n{\\n"
            f"  FLASH (rx)  : ORIGIN = 0x{vector_addr:08X}, LENGTH = {flash_kb}K\\n"
            f"  RAM   (rwx) : ORIGIN = 0x20000000, LENGTH = {ram_kb}K\\n"
            "}\\n\\n"
            "_estack = ORIGIN(RAM) + LENGTH(RAM);\\n\\n"
            "SECTIONS\\n{\\n"
            "  .isr_vector :\\n  {\\n    . = ALIGN(4);\\n    KEEP(*(.isr_vector))\\n    . = ALIGN(4);\\n  } >FLASH\\n\\n"
            "  .text :\\n  {\\n    . = ALIGN(4);\\n    *(.text)\\n    *(.text*)\\n    *(.rodata)\\n    *(.rodata*)\\n    . = ALIGN(4);\\n    _etext = .;\\n  } >FLASH\\n\\n"
            "  _sidata = LOADADDR(.data);\\n\\n"
            "  .data :\\n  {\\n    . = ALIGN(4);\\n    _sdata = .;\\n    *(.data)\\n    *(.data*)\\n    . = ALIGN(4);\\n    _edata = .;\\n  } >RAM AT> FLASH\\n\\n"
            "  .bss :\\n  {\\n    . = ALIGN(4);\\n    _sbss = .;\\n    *(.bss)\\n    *(.bss*)\\n    *(COMMON)\\n    . = ALIGN(4);\\n    _ebss = .;\\n  } >RAM\\n}\\n"
        )
        '''

if idx1 != -1 and idx2 != -1:
    updated = text[:idx1] + new_code + text[idx2:]
    with open(target, 'w', encoding='utf-8') as f:
        f.write(updated)
    print("PATCH SUCCESSFUL")
else:
    print("COULD NOT FIND INDICES")

