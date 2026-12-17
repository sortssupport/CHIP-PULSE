import importlib.util
import os

agents = [
    ("I2C", "i2c-ai-agent"),
    ("UART", "uart-ai-agent"),
    ("SPI", "spi-ai-agent"),
    ("CAN", "can-ai-agent"),
    ("GPIO", "gpio-ai-agent"),
    ("USB", "usb-ai-agent"),
    ("PCIe", "pcie-ai-agent"),
    ("Ethernet", "ethernet-ai-agent"),
    ("eMMC", "emmc-ai-agent"),
]

display_agents = [
    ("HDMI", "hdmi-ai-agent"),
    ("eDP", "edp-ai-agent"),
    ("TFT", "tft-ai-agent")
]

print("=== VERIFYING 9 PERIPHERAL AGENTS ===")
for name, folder in agents:
    path = os.path.join(folder, "backend", "rule_engine.py")
    spec = importlib.util.spec_from_file_location(f"re_{name}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    res = mod.RuleEngine.generate_test_cases()
    tc = res.get("test_cases", [])
    cats = sorted(list(set(t.get("category") for t in tc)))
    print(f"[{name:8}] Count: {len(tc):3d} | Categories ({len(cats)}): {', '.join(cats)} | First: {tc[0]['id']} | Last: {tc[-1]['id']}")
    assert len(tc) == 510, f"Expected 510 for {name}, got {len(tc)}"

print("\n=== VERIFYING 3 DISPLAY AGENTS RESTORATION ===")
for name, folder in display_agents:
    main_path = os.path.join(folder, "backend", "main.py")
    with open(main_path, "r", encoding="utf-8") as f:
        content = f.read()
    assert "test_generator_core" not in content, f"Found test_generator_core in {name}"
    # check assertion count in main.py
    if name == "HDMI":
        assert "total\": 12" in content or "total\":12" in content
        print(f"[{name:8}] Verified restored: 12 assertions, 0 test_generator_core references")
    elif name == "eDP":
        assert "total\": 14" in content or "total\":14" in content
        print(f"[{name:8}] Verified restored: 14 assertions, 0 test_generator_core references")
    elif name == "TFT":
        assert "total\": 10" in content or "total\":10" in content
        print(f"[{name:8}] Verified restored: 10 assertions, 0 test_generator_core references")

print("\nALL VERIFICATIONS PASSED SUCCESSFULLY!")
