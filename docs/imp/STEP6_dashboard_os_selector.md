# STEP 6 — Dashboard OS/Runtime Selector UI

**Files to modify:** React components in `mcu-validation-dashboard/src/`

---

## What to Add

A runtime environment selector in the board configuration panel so the user
can manually override auto-detected runtime, and an SSH config form for Linux boards.

---

## 1. RuntimeSelector Component (new file)

Create: `mcu-validation-dashboard/src/components/RuntimeSelector.jsx`

```jsx
import React from "react";

const RUNTIME_OPTIONS = [
  { value: "bare-metal",   label: "Bare-Metal",   icon: "chip",   color: "#4ade80" },
  { value: "freertos",     label: "FreeRTOS",     icon: "rotate", color: "#60a5fa" },
  { value: "zephyr",       label: "Zephyr RTOS",  icon: "layers", color: "#a78bfa" },
  { value: "linux",        label: "Linux (SSH)",  icon: "server", color: "#f97316" },
  { value: "micropython",  label: "MicroPython",  icon: "code",   color: "#facc15" },
  { value: "rt-thread",    label: "RT-Thread",    icon: "cpu",    color: "#f87171" },
];

export default function RuntimeSelector({ value, onChange }) {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
      <label style={{ color: "#94a3b8", fontSize: "12px", fontWeight: 600,
                      letterSpacing: "0.05em", textTransform: "uppercase" }}>
        Runtime Environment
      </label>
      <div style={{ display: "flex", flexWrap: "wrap", gap: "8px" }}>
        {RUNTIME_OPTIONS.map((opt) => (
          <button
            key={opt.value}
            onClick={() => onChange(opt.value)}
            style={{
              padding: "6px 14px",
              borderRadius: "20px",
              border: `1.5px solid ${value === opt.value ? opt.color : "#334155"}`,
              background: value === opt.value
                ? `${opt.color}22`
                : "transparent",
              color: value === opt.value ? opt.color : "#64748b",
              fontSize: "13px",
              fontWeight: value === opt.value ? 700 : 400,
              cursor: "pointer",
              transition: "all 0.15s ease",
            }}
          >
            {opt.label}
          </button>
        ))}
      </div>
    </div>
  );
}
```

---

## 2. SSHConfigPanel Component (new file)

Create: `mcu-validation-dashboard/src/components/SSHConfigPanel.jsx`

```jsx
import React from "react";

export default function SSHConfigPanel({ config, onChange }) {
  const field = (key, placeholder, type = "text") => (
    <input
      type={type}
      placeholder={placeholder}
      value={config[key] || ""}
      onChange={(e) => onChange({ ...config, [key]: e.target.value })}
      style={{
        background: "#0f172a",
        border: "1px solid #334155",
        borderRadius: "6px",
        color: "#e2e8f0",
        padding: "8px 12px",
        fontSize: "13px",
        width: "100%",
        outline: "none",
      }}
    />
  );

  return (
    <div style={{
      background: "#f97316" + "11",
      border: "1px solid #f97316" + "44",
      borderRadius: "10px",
      padding: "14px",
      display: "flex",
      flexDirection: "column",
      gap: "10px",
      marginTop: "8px",
    }}>
      <span style={{ color: "#f97316", fontWeight: 700, fontSize: "13px" }}>
        SSH Connection (Linux Board)
      </span>
      {field("sshHost", "Host (e.g. 192.168.1.100 or raspberrypi.local)")}
      <div style={{ display: "flex", gap: "8px" }}>
        {field("sshUser", "Username (default: pi)")}
        {field("sshPassword", "Password", "password")}
        {field("sshPort", "Port (22)")}
      </div>
    </div>
  );
}
```

---

## 3. Wire into Flasher/Board Config Panel

In your existing board config modal (e.g. FlasherAgentPopup or AgentCard):

```jsx
import RuntimeSelector from "./RuntimeSelector";
import SSHConfigPanel from "./SSHConfigPanel";

// In component state:
const [runtime, setRuntime] = useState(
  detectedBoard?.runtimeEnvironment || "bare-metal"
);
const [sshConfig, setSshConfig] = useState({
  sshHost: "", sshUser: "pi", sshPassword: "", sshPort: "22"
});

// In JSX:
<RuntimeSelector value={runtime} onChange={setRuntime} />

{runtime === "linux" && (
  <SSHConfigPanel config={sshConfig} onChange={setSshConfig} />
)}
```

---

## 4. Include runtime in API calls

When calling the flasher/analyze endpoints, include runtime info:

```js
const payload = {
  ...boardInfo,
  runtimeEnvironment: runtime,
  ...(runtime === "linux" ? sshConfig : {}),
};

await fetch("http://localhost:8012/api/flasher/compile-and-flash", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(payload),
});
```

---

## 5. Show Runtime Badge on AgentCard

In `AgentCard.jsx`, add a small badge showing detected runtime:

```jsx
const RUNTIME_COLORS = {
  "bare-metal":  "#4ade80",
  "freertos":    "#60a5fa",
  "zephyr":      "#a78bfa",
  "linux":       "#f97316",
  "micropython": "#facc15",
};

// In render:
{boardInfo?.runtimeEnvironment && (
  <span style={{
    background: RUNTIME_COLORS[boardInfo.runtimeEnvironment] + "22",
    color: RUNTIME_COLORS[boardInfo.runtimeEnvironment],
    border: `1px solid ${RUNTIME_COLORS[boardInfo.runtimeEnvironment]}44`,
    borderRadius: "12px",
    padding: "2px 10px",
    fontSize: "11px",
    fontWeight: 700,
  }}>
    {boardInfo.runtimeEnvironment.toUpperCase()}
  </span>
)}
```
