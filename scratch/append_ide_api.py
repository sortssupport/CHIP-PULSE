import os

api_path = r'frontend/src/services/api.js'
with open(api_path, 'r', encoding='utf-8') as f:
    content = f.read().replace('\r\n', '\n')

ide_api_code = """
// ─────────────────────────────────────────────────────────────────────────────
// Embedded IDE, Compilation & AI Code Intelligence API
// ─────────────────────────────────────────────────────────────────────────────

export const compileIDECode = async (payload) => {
  try {
    const res = await fetch(`${API_BASE}:8012/api/ide/compile`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
      signal: AbortSignal.timeout(15000)
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || `HTTP ${res.status}`);
    }
    return await res.json();
  } catch (e) {
    return { success: false, output: `Compilation Request Failed: ${e.message}`, errors: [e.message], warnings: [] };
  }
};

export const dumpIDEFirmware = async (payload) => {
  try {
    const res = await fetch(`${API_BASE}:8012/api/ide/dump`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
      signal: AbortSignal.timeout(20000)
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || `HTTP ${res.status}`);
    }
    return await res.json();
  } catch (e) {
    return { success: false, message: `Dump Failed: ${e.message}`, logs: [`[ERROR] ${e.message}`] };
  }
};

export const runIDEPython = async (payload) => {
  try {
    const res = await fetch(`${API_BASE}:8012/api/ide/run-python`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
      signal: AbortSignal.timeout(12000)
    });
    return await res.json();
  } catch (e) {
    return { success: false, stdout: '', stderr: e.message, return_code: -1 };
  }
};

export const analyzeAndFixIDECode = async (payload) => {
  try {
    const res = await fetch(`${API_BASE}:8012/api/ide/analyze-and-fix`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
      signal: AbortSignal.timeout(25000)
    });
    return await res.json();
  } catch (e) {
    return { issues: [{ title: "Analysis Connection Error", severity: "warning", description: e.message }], summary: "Could not reach AI engine.", fixed_code: payload.code };
  }
};

export const optimizeIDECode = async (payload) => {
  try {
    const res = await fetch(`${API_BASE}:8012/api/ide/optimize`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
      signal: AbortSignal.timeout(25000)
    });
    return await res.json();
  } catch (e) {
    return { improvements: ["Optimization request timed out"], estimated_gain: "N/A", explanation: e.message, optimized_code: payload.code };
  }
};

export const getIDETemplates = async () => {
  try {
    const res = await fetch(`${API_BASE}:8012/api/ide/templates`, { signal: AbortSignal.timeout(3000) });
    if (res.ok) return await res.json();
  } catch (e) {}
  return { templates: {} };
};

export const getIDEMCUSpecs = async () => {
  try {
    const res = await fetch(`${API_BASE}:8012/api/ide/mcu-specs`, { signal: AbortSignal.timeout(3000) });
    if (res.ok) return await res.json();
  } catch (e) {}
  return { specs: {} };
};
"""

if "compileIDECode" not in content:
    content += "\n" + ide_api_code
    with open(api_path, 'w', encoding='utf-8', newline='\r\n') as f:
        f.write(content.replace('\n', '\r\n'))
    print("SUCCESS: Appended IDE API functions to frontend/src/services/api.js")
else:
    print("ALREADY PRESENT")

