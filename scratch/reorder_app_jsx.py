path = "frontend/src/App.jsx"
with open(path, "r", encoding="utf-8") as f:
    lines = f.readlines()

# Extract lines 166 to 179 (0-indexed: 165 to 179)
ide_block_lines = lines[166:180]

# Check that ide_block_lines contains section-ide
assert any("section-ide" in l for l in ide_block_lines), "Failed to match section-ide block"

# Remove ide_block_lines from their current place
del lines[166:180]

# Find the end of grid-2 (where className="grid-2" is closed)
grid_close_idx = -1
for i, l in enumerate(lines):
    if 'className="grid-2"' in l:
        # Find closing </div> of grid-2
        div_count = 1
        for j in range(i+1, len(lines)):
            if '<div' in lines[j]:
                div_count += 1
            if '</div' in lines[j]:
                div_count -= 1
                if div_count == 0:
                    grid_close_idx = j
                    break
        break

assert grid_close_idx != -1, "Failed to find grid-2 closing"
print(f"grid-2 closes at line {grid_close_idx+1}")

# Insert ide_block_lines after grid_close_idx
for idx, l in enumerate(ide_block_lines):
    lines.insert(grid_close_idx + 1 + idx, l)

with open(path, "w", encoding="utf-8") as f:
    f.writelines(lines)

print("App.jsx updated: Embedded Studio moved to bottom successfully!")

