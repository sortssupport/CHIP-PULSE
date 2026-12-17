import os

agents = [
    'can-ai-agent', 'emmc-ai-agent', 'ethernet-ai-agent',
    'gpio-ai-agent', 'i2c-ai-agent', 'pcie-ai-agent',
    'spi-ai-agent', 'uart-ai-agent', 'usb-ai-agent'
]

for a in agents:
    p = os.path.join(r"f:\office\main_project", a, "backend", "main.py")
    with open(p, "r", encoding="utf-8") as f:
        c = f.read()

    # The broken string has client_spec = "\n".join...
    broken = 'client_spec = "\n".join(page.get_text() for page in doc)[:50000]'
    fixed = 'client_spec = "\\n".join(page.get_text() for page in doc)[:50000]'
    
    if broken in c:
        c = c.replace(broken, fixed)
        with open(p, "w", encoding="utf-8") as f:
            f.write(c)
        print(f"Fixed {a}")
    else:
        # Try regex
        import re
        c_new = re.sub(r'client_spec = "[\r\n]+"\.join', r'client_spec = "\\n".join', c)
        if c_new != c:
            with open(p, "w", encoding="utf-8") as f:
                f.write(c_new)
            print(f"Regex fixed {a}")
        else:
            print(f"Could not find broken pattern in {a}")
