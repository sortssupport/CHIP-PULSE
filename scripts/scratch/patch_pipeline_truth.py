import os

root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "backend", "agents"))
old_path = '_VAL_FW_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "validation-firmware"))'
new_path = '''def _resolve_fw_dir():
    cur = os.path.dirname(os.path.abspath(__file__))
    for _ in range(8):
        for name in ("firmware", "validation-firmware"):
            cand = os.path.join(cur, name)
            if os.path.isdir(os.path.join(cand, "hal")):
                return cand
        parent = os.path.dirname(cur)
        if parent == cur:
            break
        cur = parent
    return os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "firmware"))

_VAL_FW_DIR = _resolve_fw_dir()'''
old_pass = '                    _result_counters["passed"] = completed_count'
new_pass = '                    _result_counters["passed"] = _result_counters.get("passed", 0)'
old_mcu = 'await kb_db.save_results(eval_results, run_id, "MockMCU")'
new_mcu = 'await kb_db.save_results(eval_results, run_id, str((self.board_context or {}).get("targetMcu") or "Unknown MCU"))'

for dirpath, _, files in os.walk(root):
    if "main.py" not in files:
        continue
    path = os.path.join(dirpath, "main.py")
    raw = open(path, "rb").read()
    crlf = b"\r\n" in raw
    text = raw.decode("utf-8").replace("\r\n", "\n")
    orig = text
    text = text.replace(old_path, new_path)
    text = text.replace(old_pass, new_pass)
    text = text.replace(old_mcu, new_mcu)
    if text != orig:
        out = text.replace("\n", "\r\n") if crlf else text
        open(path, "wb").write(out.encode("utf-8"))
        print("patched", os.path.relpath(path, root))
