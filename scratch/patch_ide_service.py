import os

target_path = r'f:/office/main_project/backend/agents/flasher-ai-agent/backend/ide_service.py'
with open(target_path, 'r', encoding='utf-8') as f:
    content = f.read()

old_block = '''    async def _compile_multi_file_gcc(self, gcc_bin: str, project_files: Dict[str, str], temp_dir: str, req: CompileRequest, spec: dict) -> Dict[str, Any]:
        """Compiles each C/C++ file into an object file, links them into firmware.elf, and converts to HEX and BIN."""
        objcopy_bin = shutil.which("arm-none-eabi-objcopy")
        elf_path = os.path.join(temp_dir, "firmware.elf")
        hex_path = os.path.join(temp_dir, "firmware.hex")
        bin_path = os.path.join(temp_dir, "firmware.bin")

        arch_flags = ["-mcpu=cortex-m3", "-mthumb"]
        if "cortex-m4" in spec["arch"].lower():
            arch_flags = ["-mcpu=cortex-m4", "-mthumb", "-mfloat-abi=soft"]
        elif "cortex-m0" in spec["arch"].lower():
            arch_flags = ["-mcpu=cortex-m0plus", "-mthumb"]

        # Identify source files (.c and .cpp)
        c_sources = [fn for fn in project_files.keys() if fn.endswith(".c") or fn.endswith(".cpp")]
        if not c_sources:
            return {
                "success": False,
                "compiler": "arm-none-eabi-gcc",
                "output": "No C/C++ source files found to compile (e.g. main.c).",
                "errors": ["Missing source files"],
                "warnings": [],
                "diagnostics": [],
                "memory_stats": {"flash_used": 0, "flash_total": spec["flash_kb"] * 1024, "ram_used": 0, "ram_total": spec["ram_kb"] * 1024}
            }'''

new_block = '''    async def _compile_multi_file_gcc(self, gcc_bin: str, project_files: Dict[str, str], temp_dir: str, req: CompileRequest, spec: dict) -> Dict[str, Any]:
        """Compiles each C/C++ file into an object file, links them with hardware linker script into firmware.elf, and converts to HEX and BIN."""
        objcopy_bin = shutil.which("arm-none-eabi-objcopy")
        if not objcopy_bin and gcc_bin:
            candidate = os.path.join(os.path.dirname(gcc_bin), "arm-none-eabi-objcopy.exe")
            if os.path.exists(candidate):
                objcopy_bin = candidate

        elf_path = os.path.join(temp_dir, "firmware.elf")
        hex_path = os.path.join(temp_dir, "firmware.hex")
        bin_path = os.path.join(temp_dir, "firmware.bin")

        arch_flags = ["-mcpu=cortex-m3", "-mthumb"]
        if "cortex-m4" in spec["arch"].lower():
            arch_flags = ["-mcpu=cortex-m4", "-mthumb", "-mfloat-abi=soft"]
        elif "cortex-m0" in spec["arch"].lower():
            arch_flags = ["-mcpu=cortex-m0plus", "-mthumb"]

        # Synthesize target-specific linker script (.ld) mapped to real Flash address (0x08000000 on STM32)
        flash_kb = spec.get("flash_kb", 512)
        ram_kb = spec.get("ram_kb", 64)
        vector_addr = spec.get("vector_addr", 0x08000000)
        linker_path = os.path.join(temp_dir, "linker.ld")

        linker_content = f"""
MEMORY
{{{{
  FLASH (rx)  : ORIGIN = 0x{{vector_addr:08X}}, LENGTH = {{flash_kb}}K
  RAM   (rwx) : ORIGIN = 0x20000000, LENGTH = {{ram_kb}}K
}}}}

_estack = ORIGIN(RAM) + LENGTH(RAM);

SECTIONS
{{{{
  .isr_vector :
  {{{{
    . = ALIGN(4);
    KEEP(*(.isr_vector))
    . = ALIGN(4);
  }}}} >FLASH

  .text :
  {{{{
    . = ALIGN(4);
    *(.text)
    *(.text*)
    *(.rodata)
    *(.rodata*)
    . = ALIGN(4);
    _etext = .;
  }}}} >FLASH

  _sidata = LOADADDR(.data);

  .data :
  {{{{
    . = ALIGN(4);
    _sdata = .;
    *(.data)
    *(.data*)
    . = ALIGN(4);
    _edata = .;
  }}}} >RAM AT> FLASH

  .bss :
  {{{{
    . = ALIGN(4);
    _sbss = .;
    *(.bss)
    *(.bss*)
    *(COMMON)
    . = ALIGN(4);
    _ebss = .;
  }}}} >RAM
}}}}
"""
        with open(linker_path, "w", encoding="utf-8") as lf:
            lf.write(linker_content)

        # Identify source files (.c and .cpp)
        c_sources = [fn for fn in project_files.keys() if fn.endswith(".c") or fn.endswith(".cpp")]
        if not c_sources:
            return {
                "success": False,
                "compiler": "arm-none-eabi-gcc",
                "output": "No C/C++ source files found to compile (e.g. main.c).",
                "errors": ["Missing source files"],
                "warnings": [],
                "diagnostics": [],
                "memory_stats": {"flash_used": 0, "flash_total": spec["flash_kb"] * 1024, "ram_used": 0, "ram_total": spec["ram_kb"] * 1024}
            }

        # Check if project contains explicit vector table or Reset_Handler
        has_custom_startup = any(
            ("g_pfnVectors" in c or "Reset_Handler" in c or "Vector_Table" in c)
            for c in project_files.values()
        )
        if not has_custom_startup:
            startup_path = os.path.join(temp_dir, "_ide_startup.c")
            startup_content = """#include <stdint.h>

extern uint32_t _estack;
extern uint32_t _sidata;
extern uint32_t _sdata;
extern uint32_t _edata;
extern uint32_t _sbss;
extern uint32_t _ebss;

extern int main(void);

void Default_Handler(void) { while (1); }

void Reset_Handler(void) {
    uint32_t *src = &_sidata;
    uint32_t *dst = &_sdata;
    while (dst < &_edata) {
        *dst++ = *src++;
    }

    dst = &_sbss;
    while (dst < &_ebss) {
        *dst++ = 0;
    }

    main();

    while (1);
}

__attribute__((section(".isr_vector"), used))
void (* const g_pfnVectors[])(void) = {
    (void (*)(void))((uint32_t)&_estack),
    Reset_Handler,
    Default_Handler,
    Default_Handler,
    Default_Handler,
    Default_Handler,
    Default_Handler,
    0, 0, 0, 0,
    Default_Handler,
    Default_Handler,
    0,
    Default_Handler,
    Default_Handler
};
"""
            with open(startup_path, "w", encoding="utf-8") as sf:
                sf.write(startup_content)
            c_sources.append("_ide_startup.c")'''

old_link = '''            # 2. Link all object files into firmware.elf
            cmd_link = [
                gcc_bin,
                *obj_files,
                "-o", elf_path,
                "--specs=nosys.specs",
                "-Wl,--gc-sections"
            ] + arch_flags'''

new_link = '''            # 2. Link all object files into firmware.elf using hardware linker script
            cmd_link = [
                gcc_bin,
                *obj_files,
                "-nostartfiles",
                "-T", linker_path,
                "-o", elf_path,
                "-Wl,--gc-sections"
            ] + arch_flags'''

# Normalize newlines
content_norm = content.replace('\r\n', '\n')
old_block_norm = old_block.replace('\r\n', '\n')
old_link_norm = old_link.replace('\r\n', '\n')

assert old_block_norm in content_norm, "old_block not found in content"
assert old_link_norm in content_norm, "old_link not found in content"

content_norm = content_norm.replace(old_block_norm, new_block.replace('\r\n', '\n'))
content_norm = content_norm.replace(old_link_norm, new_link.replace('\r\n', '\n'))

with open(target_path, 'w', encoding='utf-8', newline='\r\n') as f:
    f.write(content_norm)

print("Successfully patched ide_service.py!")

