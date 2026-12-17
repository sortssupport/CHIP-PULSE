import asyncio, sys, os
sys.path.insert(0, r'F:\office\main_project\backend\agents\flasher-ai-agent\backend')
from ide_service import EmbeddedIDEService, AIAnalyzeRequest

code = open(r'C:\Users\koluk\AppData\Local\Temp\mcu_ide_builds\build_1794982041782\main.c', encoding='utf-8').read()
ide = EmbeddedIDEService()
req = AIAnalyzeRequest(code=code, language='c', target_mcu='STM32F103xE', active_file='main.c')

async def run():
    res = await ide.analyze_and_fix(req)
    fc = res.get('fixed_code', '')
    print('SOURCE:', res.get('source'))
    print('FC REPR:', repr(fc[:200]))
    print('HAS REAL NEWLINE?', '\n' in fc)
    print('HAS LITERAL BACKSLASH N?', '\\n' in fc)
    print('HAS LITERAL ESCAPED QUOTE?', '\\"' in fc)

asyncio.run(run())
