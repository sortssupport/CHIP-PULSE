import urllib.request
import json

ai_payload = {
    "language": "c",
    "target_mcu": "STM32F103xE",
    "active_file": "main.c",
    "code": "#include \"telemetry.h\"\nint main(void) {\n    send_ping()\n    return 0;\n}\n",
    "error_log": "main.c:3:16: error: expected ';' before 'return'",
    "files": {"main.c": "#include \"telemetry.h\"\nint main(void) {\n    send_ping()\n    return 0;\n}\n"}
}
req = urllib.request.Request("http://127.0.0.1:8012/api/ide/analyze-and-fix", data=json.dumps(ai_payload).encode("utf-8"), headers={"Content-Type": "application/json"})
res = urllib.request.urlopen(req)
d = json.loads(res.read().decode("utf-8"))
print("Keys:", list(d.keys()))
print("Output:", json.dumps(d, indent=2))

