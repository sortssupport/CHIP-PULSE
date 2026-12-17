import urllib.request
import json

base_url = "http://127.0.0.1:8012"

print("--- 1. Testing Templates ---")
req = urllib.request.urlopen(f"{base_url}/api/ide/templates")
templates_resp = json.loads(req.read().decode("utf-8"))
assert "c_stm32_multifile" in templates_resp["templates"], "Missing c_stm32_multifile template"
print("SUCCESS: Retrieved templates, including multi-file modular HAL!")

print("\n--- 2. Testing Multi-File Compilation with arm-none-eabi-gcc ---")
compile_payload = {
    "language": "c",
    "target_mcu": "STM32F103xE",
    "optimization": "-O2",
    "files": {
        "telemetry.h": "#ifndef T_H\n#define T_H\nvoid send_ping(void);\n#endif\n",
        "telemetry.c": "#include \"telemetry.h\"\nvoid send_ping(void) {}\n",
        "main.c": "#include \"telemetry.h\"\nint main(void) { send_ping(); return 0; }\n"
    }
}
req = urllib.request.Request(
    f"{base_url}/api/ide/compile",
    data=json.dumps(compile_payload).encode("utf-8"),
    headers={"Content-Type": "application/json"}
)
res = urllib.request.urlopen(req)
compile_result = json.loads(res.read().decode("utf-8"))
assert compile_result["success"] is True, f"Compilation failed: {compile_result}"
assert compile_result["hex_path"] is not None, "hex_path is None"
assert compile_result["bin_path"] is not None, "bin_path is None"
assert "telemetry.c" in compile_result["files_compiled"], "telemetry.c not compiled"
print(f"SUCCESS: Multi-file project compiled with real toolchain: {compile_result['compiler']}")
print(f"HEX Artifact: {compile_result['hex_path']}")
print(f"BIN Artifact: {compile_result['bin_path']}")
print(f"Flash: {compile_result['memory_stats']['flash_used']} bytes, RAM: {compile_result['memory_stats']['ram_used']} bytes")

print("\n--- 3. Testing Intentional Error Detection ---")
error_payload = {
    "language": "c",
    "target_mcu": "STM32F103xE",
    "optimization": "-O2",
    "files": {
        "telemetry.h": "#ifndef T_H\n#define T_H\nvoid send_ping(void);\n#endif\n",
        "telemetry.c": "#include \"telemetry.h\"\nvoid send_ping(void) {}\n",
        "main.c": "#include \"telemetry.h\"\nint main(void) {\n    send_ping()\n    return 0;\n}\n"
    }
}
req = urllib.request.Request(
    f"{base_url}/api/ide/compile",
    data=json.dumps(error_payload).encode("utf-8"),
    headers={"Content-Type": "application/json"}
)
res = urllib.request.urlopen(req)
error_result = json.loads(res.read().decode("utf-8"))
assert error_result["success"] is False, "Expected compilation to fail with intentional error"
assert len(error_result["diagnostics"]) > 0, "No structured diagnostics produced"
first_diag = error_result["diagnostics"][0]
print(f"SUCCESS: Intentional error detected! File: {first_diag['file']}, Line: {first_diag['line']}, Msg: {first_diag['message']}")

print("\n--- 4. Testing AI Error Resolver with Multi-File Project ---")
ai_payload = {
    "language": "c",
    "target_mcu": "STM32F103xE",
    "active_file": "main.c",
    "code": error_payload["files"]["main.c"],
    "error_log": error_result["output"],
    "files": error_payload["files"]
}
req = urllib.request.Request(
    f"{base_url}/api/ide/analyze-and-fix",
    data=json.dumps(ai_payload).encode("utf-8"),
    headers={"Content-Type": "application/json"}
)
res = urllib.request.urlopen(req)
ai_result = json.loads(res.read().decode("utf-8"))
assert "fixed_code" in ai_result and ai_result["fixed_code"], "No fixed_code returned by AI"
print(f"SUCCESS: AI Error Resolver diagnosed defect: {ai_result.get('summary')}")
print(f"Fixed Code Preview: {ai_result['fixed_code'][:120]}...")

print("\n=======================================================")
print("ALL VERIFICATION CHECKS PASSED 100% CLEANLY!")
print("=======================================================")
