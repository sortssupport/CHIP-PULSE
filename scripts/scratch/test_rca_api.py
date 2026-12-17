import urllib.request
import json

payload = {
    "error_message": "PIPELINE [global]: could not open port 'loop://': OSError(22, 'The filename, directory name, or volume label syntax is incorrect.', None, 123)",
    "error_log": "15:55:06 [UART Agent] UART1 ERROR PIPELINE [global]: could not open port 'loop://': OSError(22, 'The filename, directory name, or volume label syntax is incorrect.', None, 123)\n15:55:06 [UART Agent] UART1 INFO EXECUTION [driver]: {'port':'loop://','baud':115200,'parity':'N','stop_bits':1,'data_bits':8,'mode':'real'}",
    "target_mcu": "STM32F103xE",
    "affected_ip": "UART Agent"
}

req = urllib.request.Request(
    "http://localhost:8012/api/ai/rca/analyze",
    data=json.dumps(payload).encode("utf-8"),
    headers={"Content-Type": "application/json"}
)

try:
    r = urllib.request.urlopen(req, timeout=30)
    res = json.loads(r.read())
    print("AI RCA RESULT:")
    print(json.dumps(res, indent=2))
except Exception as e:
    print("Error:", e)
