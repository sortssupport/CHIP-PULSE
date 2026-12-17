import urllib.request
import json

payload = {
    "messages": [
        {"role": "user", "content": "How do I fix WinError 10013 and WinError 10048 socket errors in this MCU platform?"}
    ],
    "system_context": "Target MCU: STM32F103xE | Flasher: ST-Link V2"
}

req = urllib.request.Request(
    "http://localhost:8012/api/ai/rca/chat",
    data=json.dumps(payload).encode("utf-8"),
    headers={"Content-Type": "application/json"}
)

try:
    r = urllib.request.urlopen(req, timeout=15)
    res = json.loads(r.read())
    print("CHAT RESPONSE:")
    print(res["response"][:400] + "...")
    print("Provider:", res.get("provider"), "| Model:", res.get("model"))
except Exception as e:
    print("Error:", e)
