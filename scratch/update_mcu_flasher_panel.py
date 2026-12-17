import os

flasher_path = r'frontend/src/components/MCUFlasherPanel.jsx'
with open(flasher_path, 'r', encoding='utf-8') as f:
    content = f.read().replace('\r\n', '\n')

target_block = """            <button
              className="btn btn-primary"
              onClick={handleGenerateAndDump}
              disabled={isFlashing || isGenerating}
              style={{ width: '100%', padding: '0.75rem', fontSize: '0.9rem', fontWeight: 'bold', background: '#2563eb', display: 'flex', justifyContent: 'center', alignItems: 'center', gap: '0.5rem' }}
            >
              <Code2 size={18} />
              {isGenerating ? 'Compiling & Flashing AI Test Suite...' : 'Generate C Code, Compile .HEX & Dump to MCU'}
            </button>"""

replacement_block = """            <button
              className="btn btn-primary"
              onClick={handleGenerateAndDump}
              disabled={isFlashing || isGenerating}
              style={{ width: '100%', padding: '0.75rem', fontSize: '0.9rem', fontWeight: 'bold', background: '#2563eb', display: 'flex', justifyContent: 'center', alignItems: 'center', gap: '0.5rem' }}
            >
              <Code2 size={18} />
              {isGenerating ? 'Compiling & Flashing AI Test Suite...' : 'Generate C Code, Compile .HEX & Dump to MCU'}
            </button>

            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => {
                const el = document.getElementById('section-ide');
                if (el) el.scrollIntoView({ behavior: 'smooth' });
              }}
              style={{ width: '100%', padding: '0.6rem', fontSize: '0.85rem', fontWeight: 600, display: 'flex', justifyContent: 'center', alignItems: 'center', gap: '0.5rem', background: 'linear-gradient(135deg, rgba(168,85,247,0.15) 0%, rgba(99,102,241,0.15) 100%)', borderColor: '#a855f7', color: '#c084fc' }}
              title="Open the Embedded C/C++ & Python IDE to edit, compile, optimize and dump code"
            >
              <Code2 size={16} />
              Open in Embedded Studio IDE (Write, Optimize & Dump)
            </button>"""

if target_block in content:
    content = content.replace(target_block, replacement_block, 1)
    with open(flasher_path, 'w', encoding='utf-8', newline='\r\n') as f:
        f.write(content.replace('\n', '\r\n'))
    print("SUCCESS: Updated MCUFlasherPanel.jsx with IDE shortcut button")
else:
    print("FAILED to find target_block in MCUFlasherPanel.jsx")

