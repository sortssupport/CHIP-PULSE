path = "backend/agents/flasher-ai-agent/backend/main.py"
with open(path, "r", encoding="utf-8") as f:
    content = f.read()

old_block = """@app.post("/api/ide/dump")
async def ide_dump(req: DumpRequest):
    target_file = req.hex_path or req.bin_path
    if not target_file or not os.path.exists(target_file):
        raise HTTPException(status_code=400, detail="Binary or HEX file path not found. Please compile first.")"""

new_block = """@app.post("/api/ide/dump")
async def ide_dump(req: DumpRequest):
    target_file = req.hex_path or req.bin_path
    if not target_file or not os.path.exists(target_file):
        # Auto-resolve latest build artifact from mcu_ide_builds if not explicitly passed
        import glob
        builds_dir = os.path.join(tempfile.gettempdir(), "mcu_ide_builds")
        hex_candidates = glob.glob(os.path.join(builds_dir, "*", "firmware.hex"))
        bin_candidates = glob.glob(os.path.join(builds_dir, "*", "firmware.bin"))
        all_candidates = hex_candidates + bin_candidates
        if all_candidates:
            all_candidates.sort(key=os.path.getmtime, reverse=True)
            target_file = all_candidates[0]
            logger.info(f"Auto-resolved latest compiled firmware artifact: {target_file}")

    if not target_file or not os.path.exists(target_file):
        raise HTTPException(status_code=400, detail="Binary or HEX file path not found. Please click 'Build & Compile' first.")"""

if old_block in content:
    content = content.replace(old_block, new_block)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    print("main.py ide_dump fallback patched successfully!")
else:
    print("Could not find exact old_block, checking whitespace/newlines")
    # Try normalized newlines
    import re
    pat = r'@app\.post\("/api/ide/dump"\)\s*async def ide_dump\(req: DumpRequest\):\s*target_file = req\.hex_path or req\.bin_path\s*if not target_file or not os\.path\.exists\(target_file\):\s*raise HTTPException\(status_code=400, detail="Binary or HEX file path not found\. Please compile first\."\)'
    if re.search(pat, content):
        content = re.sub(pat, new_block, content)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        print("main.py ide_dump patched using regex!")
    else:
        print("Regex failed to match old_block")

