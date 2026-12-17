import os
import re

POPUP_DIR = r"f:\office\main_project\frontend\src\components\AgentPopup"

AGENT_CONFIGS = [
    ("SPIAgentPopup.jsx",      8001, "spi",      "SPI Agent"),
    ("I2CAgentPopup.jsx",      8002, "i2c",      "I2C Agent"),
    ("CANAgentPopup.jsx",      8003, "can",      "CAN Agent"),
    ("GPIOAgentPopup.jsx",     8004, "gpio",     "GPIO Agent"),
    ("EthernetAgentPopup.jsx", 8005, "ethernet", "Ethernet Agent"),
    ("USBAgentPopup.jsx",      8006, "usb",      "USB Agent"),
    ("PCIeAgentPopup.jsx",     8007, "pcie",     "PCIe Agent"),
    ("EMMCAgentPopup.jsx",     8008, "emmc",     "eMMC Agent"),
    ("HDMIAgentPopup.jsx",     8009, "hdmi",     "HDMI Agent"),
    ("EDPAgentPopup.jsx",      8010, "edp",      "eDP Agent"),
    ("TFTAgentPopup.jsx",      8011, "tft",      "TFT Agent"),
]

for filename, port, proto, agent_name in AGENT_CONFIGS:
    filepath = os.path.join(POPUP_DIR, filename)
    if not os.path.exists(filepath):
        print(f"Skipping missing: {filename}")
        continue

    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    # 1. Add imports if not present
    if "GeneratedTestCasesView" not in content:
        content = content.replace(
            "import { X } from 'lucide-react';",
            "import { X, ListChecks, Layers } from 'lucide-react';\nimport GeneratedTestCasesView from './GeneratedTestCasesView';"
        )
        if "GeneratedTestCasesView" not in content:
            # Try alternate import pattern
            content = re.sub(
                r"import\s*\{\s*X\s*\}\s*from\s*['\"]lucide-react['\"];",
                "import { X, ListChecks, Layers } from 'lucide-react';\nimport GeneratedTestCasesView from './GeneratedTestCasesView';",
                content
            )

    # 2. Add activeTab and fetch state logic
    tab_state_code = f"""  const [activeTab, setActiveTab] = useState('tests'); // 'tests' | 'pipeline'
  const [fallbackCases, setFallbackCases] = useState([]);

  // Fetch test cases directly on mount so user sees them instantly
  React.useEffect(() => {{
    fetch('http://127.0.0.1:{port}/api/{proto}/pipeline-state')
      .then(r => r.json())
      .then(d => {{
        const tc = d.pipeline_state?.planning?.test_generation?.data?.test_cases;
        if (tc && tc.length > 0) setFallbackCases(tc);
      }})
      .catch(() => {{}});
  }}, []);

  const generatedCases = socketState.planning?.test_generation?.data?.test_cases || [];
  const testCases = generatedCases.length > 0 ? generatedCases : fallbackCases;
  const resultsData = socketState.results?.status_calc?.data || {{}};
  const targetMcu = socketState.planning?.bsp_analysis?.data?.mcu || "STM32F103xE";

  return ("""

    # Replace "  return (" before the JSX return
    if "const [activeTab, setActiveTab]" not in content:
        # Replace the last occurrence of "  return ("
        idx = content.rfind("  return (")
        if idx != -1:
            content = content[:idx] + tab_state_code + content[idx + len("  return ("):]

    # 3. Insert view switcher tabs & wrap pipeline container
    pipeline_container_pattern = r"(<Toolbar[\s\S]*?/>)\s*(<div className=\"pipeline-container\">[\s\S]*?<LearningBand\s*/>)"
    
    match = re.search(pipeline_container_pattern, content)
    if match and "popup-nav-tabs" not in content:
        toolbar_jsx = match.group(1)
        pipeline_block = match.group(2)
        
        replacement = f"""{toolbar_jsx}

        {{/* View Switcher Tabs */}}
        <div className="popup-nav-tabs">
          <button 
            className={{`popup-nav-tab ${{activeTab === 'tests' ? 'active' : ''}}`}}
            onClick={{() => setActiveTab('tests')}}
          >
            <ListChecks size={{16}} /> 
            <span>Generated Test Cases</span>
            {{testCases.length > 0 && <span className="popup-tab-badge">{{testCases.length}}</span>}}
          </button>
          <button 
            className={{`popup-nav-tab ${{activeTab === 'pipeline' ? 'active' : ''}}`}}
            onClick={{() => setActiveTab('pipeline')}}
          >
            <Layers size={{16}} /> 
            <span>4-Stage Pipeline Flow & Diagnostics</span>
          </button>
        </div>

        {{/* Tab 1: Generated Test Cases (Default on open) */}}
        {{activeTab === 'tests' ? (
          <GeneratedTestCasesView 
            testCases={{testCases}}
            resultsData={{resultsData}}
            evaluationState={{socketState.evaluation || {{}}}}
            agentName="{agent_name}"
            targetMcu={{targetMcu}}
            isRunning={{isRunning}}
            onRun={{handleRun}}
            onSwitchToPipeline={{() => setActiveTab('pipeline')}}
          />
        ) : (
          /* Tab 2: 4-Stage Diagnostic Pipeline */
          {pipeline_block}
        )}}"""

        content = content[:match.start()] + replacement + content[match.end():]

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"Successfully patched {filename}")

print("All agent popups patched!")
