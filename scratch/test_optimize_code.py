import asyncio, sys, os
sys.path.insert(0, r'F:\office\main_project\backend\agents\flasher-ai-agent\backend')
from ide_service import EmbeddedIDEService, AIOptimizeRequest

code = open(r'C:\Users\koluk\AppData\Local\Temp\mcu_ide_builds\build_1794982041782\main.c', encoding='utf-8').read()
ide = EmbeddedIDEService()
req = AIOptimizeRequest(code=code, language='c', target_mcu='STM32F103xE', active_file='main.c', goal='speed')

async def run():
    res = await ide.optimize_code(req)
    oc = res.get('optimized_code', '')
    print('SOURCE:', res.get('source'))
    print('OC REPR:', repr(oc[:200]))
    print('HAS REAL NEWLINE?', '\n' in oc)
    print('HAS LITERAL BACKSLASH N?', '\\n' in oc)
    print('HAS LITERAL ESCAPED QUOTE?', '\\"' in oc)

asyncio.run(run())
