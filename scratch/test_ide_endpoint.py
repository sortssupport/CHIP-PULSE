import urllib.request
import json

# Test 1: Successful Multi-File Build
req_data = {
    "language": "c",
    "target_mcu": "STM32F103xE",
    "optimization": "-O2",
    "files": {
        "telemetry.h": "#ifndef T_H\n#define T_H\nvoid send_ping(void);\n#endif\n",
        "telemetry.c": "#include \"telemetry.h\"\nvoid send_ping(void) {}\n",
        "main.c": "#include \"telemetry.h\"\nint main(void) { send_ping(); return 0; }\n"
    }
}
data = json.dumps(req_data).encode("utf-8")
req = urllib.request.Request("http://127.0.0.1:8012/api/ide/compile", data=data, headers={"Content-Type": "application/json"})
res = urllib.request.urlopen(req)
resp1 = json.loads(res.read().decode("utf-8"))
print("=== TEST 1: Multi-file valid build ===")
print("Success:", resp1.get("success"))
print("Compiler:", resp1.get("compiler"))
print("Files compiled:", resp1.get("files_compiled"))
print("Hex path:", resp1.get("hex_path"))
print("Bin path:", resp1.get("bin_path"))
print("Errors:", resp1.get("errors"))

# Test 2: Intentional error in main.c (missing semicolon or syntax error)
req_error_data = {
    "language": "c",
    "target_mcu": "STM32F103xE",
    "optimization": "-O2",
    "files": {
        "telemetry.h": "#ifndef T_H\n#define T_H\nvoid send_ping(void);\n#endif\n",
        "telemetry.c": "#include \"telemetry.h\"\nvoid send_ping(void) {}\n",
        "main.c": "#include \"telemetry.h\"\nint main(void) {\n    send_ping()\n    return 0;\n}\n"
    }
}
data_err = json.dumps(req_error_data).encode("utf-8")
req2 = urllib.request.Request("http://127.0.0.1:8012/api/ide/compile", data=data_err, headers={"Content-Type": "application/json"})
res2 = urllib.request.urlopen(req2)
resp2 = json.loads(res2.read().decode("utf-8"))
print("\n=== TEST 2: Intentional Error Detection ===")
print("Success:", resp2.get("success"))
print("Failed file:", resp2.get("failed_file"))
print("Errors detected:", resp2.get("errors"))
print("Diagnostics:", resp2.get("diagnostics"))

