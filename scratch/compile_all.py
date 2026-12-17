import glob
import py_compile
import sys

files = glob.glob('backend/**/*.py', recursive=True)
failed = []

for f in files:
    try:
        py_compile.compile(f, doraise=True)
    except Exception as e:
        print(f"Error compiling {f}: {e}")
        failed.append(f)

print(f"Compiled {len(files)} Python files successfully. Errors: {len(failed)}")
sys.exit(1 if failed else 0)
