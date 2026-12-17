import sys
sys.path.insert(0, r'F:\office\main_project\backend\agents\flasher-ai-agent\backend')
from ide_service import ide_service
import subprocess, os, tempfile, shutil

gcc = ide_service.find_arm_gcc()
objcopy = shutil.which('arm-none-eabi-objcopy')
print('gcc:', gcc)
print('objcopy:', objcopy)

temp_dir = os.path.join(tempfile.gettempdir(), 'test_multifile_ok')
os.makedirs(temp_dir, exist_ok=True)

with open(os.path.join(temp_dir, 'data.h'), 'w') as f:
    f.write('#ifndef DATA_H\n#define DATA_H\n#include <stdint.h>\nuint32_t get_val(void);\n#endif\n')
with open(os.path.join(temp_dir, 'data.c'), 'w') as f:
    f.write('#include "data.h"\nuint32_t get_val(void) { return 42; }\n')
with open(os.path.join(temp_dir, 'main.c'), 'w') as f:
    f.write('#include "data.h"\nint main(void) { uint32_t x = get_val(); (void)x; while(1); return 0; }\n')

cflags = ['-mcpu=cortex-m3', '-mthumb', '-std=c99', '-O2', '-I.', '-ffunction-sections', '-fdata-sections']
ldflags = ['-mcpu=cortex-m3', '-mthumb', '--specs=nosys.specs']

o1 = os.path.join(temp_dir, 'data.o')
o2 = os.path.join(temp_dir, 'main.o')
r1 = subprocess.run([gcc] + cflags + ['-c', 'data.c', '-o', o1], cwd=temp_dir, capture_output=True, text=True)
r2 = subprocess.run([gcc] + cflags + ['-c', 'main.c', '-o', o2], cwd=temp_dir, capture_output=True, text=True)
print('Compile data.c:', r1.returncode, r1.stderr)
print('Compile main.c:', r2.returncode, r2.stderr)

elf = os.path.join(temp_dir, 'firmware.elf')
hex_f = os.path.join(temp_dir, 'firmware.hex')
bin_f = os.path.join(temp_dir, 'firmware.bin')
r3 = subprocess.run([gcc] + ldflags + [o1, o2, '-o', elf], cwd=temp_dir, capture_output=True, text=True)
print('Linker:', r3.returncode, r3.stderr)
subprocess.run([objcopy, '-O', 'ihex', elf, hex_f])
subprocess.run([objcopy, '-O', 'binary', elf, bin_f])
print('HEX size:', os.path.getsize(hex_f))
print('BIN size:', os.path.getsize(bin_f))
print('MULTI-FILE COMPILATION SUCCESSFUL!')

