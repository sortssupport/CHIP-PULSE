import glob

popups = glob.glob('frontend/src/components/AgentPopup/*Popup.jsx')
for p in popups:
    with open(p, 'r', encoding='utf-8') as f:
        txt = f.read()

    changed = False
    if "useState('simulation')" in txt:
        txt = txt.replace("useState('simulation')", "useState('real')")
        changed = True
    if 'useState("simulation")' in txt:
        txt = txt.replace('useState("simulation")', 'useState("real")')
        changed = True

    if changed:
        with open(p, 'w', encoding='utf-8') as f:
            f.write(txt)
        print(f"[OK] Upgraded {p} -> default mode: 'real'")

