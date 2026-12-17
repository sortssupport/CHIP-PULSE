s = r'#include <stdint.h>\n#include \"telemetry.h\"\n\nvoid loop() {\n    telemetry_send_uart("AX: 1.43\r\n");\n}'
print('Original repr:', repr(s))

# If code is collapsed into 1 or 2 lines but has literal \n
if (r'\n' in s or r'\r' in s) and (s.count('\n') < 3 or r'\n#include' in s or r'\nvoid' in s or r'\nint' in s or r'\n//' in s):
    # If the user string contains \\n (which was an intended \n inside a C string), protect it
    res = s.replace(r'\\n', '__SLASH_N__').replace(r'\\r', '__SLASH_R__')
    res = res.replace(r'\r\n', '\n').replace(r'\n', '\n').replace(r'\r', '\n')
    res = res.replace('__SLASH_N__', r'\n').replace('__SLASH_R__', r'\r')
else:
    res = s

if r'\"' in res:
    res = res.replace(r'\"', '"')

print('Result:\n' + res)
print('Line count:', len(res.splitlines()))
