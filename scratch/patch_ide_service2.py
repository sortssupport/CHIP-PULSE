import os

target_path = r'f:/office/main_project/backend/agents/flasher-ai-agent/backend/ide_service.py'
with open(target_path, 'r', encoding='utf-8') as f:
    content = f.read()

# Replace the linker_content assignment in ide_service.py
old_snippet = '''        linker_content = f"""
MEMORY
{{
  FLASH (rx)  : ORIGIN = 0x{vector_addr:08X}, LENGTH = {flash_kb}K
  RAM   (rwx) : ORIGIN = 0x20000000, LENGTH = {ram_kb}K
}}

_estack = ORIGIN(RAM) + LENGTH(RAM);

SECTIONS
{{
  .isr_vector :
  {{
    . = ALIGN(4);
    KEEP(*(.isr_vector))
    . = ALIGN(4);
  }} >FLASH

  .text :
  {{
    . = ALIGN(4);
    *(.text)
    *(.text*)
    *(.rodata)
    *(.rodata*)
    . = ALIGN(4);
    _etext = .;
  }} >FLASH

  _sidata = LOADADDR(.data);

  .data :
  {{
    . = ALIGN(4);
    _sdata = .;
    *(.data)
    *(.data*)
    . = ALIGN(4);
    _edata = .;
  }} >RAM AT> FLASH

  .bss :
  {{
    . = ALIGN(4);
    _sbss = .;
    *(.bss)
    *(.bss*)
    *(COMMON)
    . = ALIGN(4);
    _ebss = .;
  }} >RAM
}}
"""'''

new_snippet = '''        linker_content = (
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
        )'''

content_norm = content.replace('\r\n', '\n')
old_snippet_norm = old_snippet.replace('\r\n', '\n')
assert old_snippet_norm in content_norm, "old_snippet not found!"

content_norm = content_norm.replace(old_snippet_norm, new_snippet.replace('\r\n', '\n'))

with open(target_path, 'w', encoding='utf-8', newline='\r\n') as f:
    f.write(content_norm)

print("Successfully replaced linker_content in ide_service.py!")

