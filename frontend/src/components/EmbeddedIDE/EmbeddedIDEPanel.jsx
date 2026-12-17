import React, { useState, useEffect, useRef } from 'react';
import './embeddedIDE.css';
import {
  compileIDECode,
  dumpIDEFirmware,
  runIDEPython,
  analyzeAndFixIDECode,
  optimizeIDECode,
  getIDETemplates,
  getIDEMCUSpecs,
  runIDEPreflight,
  getDebugStatus,
  getDebugRegisters,
  controlDebugTarget,
  analyzeDebugFault,
  readDebugMemory,
  readDebugRTT,
  uploadDebugSVD,
  writeDebugRegister,
  sendDebugRTT,
  getDebugSWO,
  sampleDebugSignals,
  uploadPackOrSVD,
  getAgentTelemetrySamples,
  getAgentsList,
  scanConnectedBoard,
  fetchToolchains
} from '../../services/api';
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend
} from 'recharts';
import {
  Code2,
  Play,
  Hammer,
  Zap,
  Sparkles,
  Cpu,
  Layers,
  Terminal as TerminalIcon,
  HardDrive,
  CheckCircle2,
  AlertTriangle,
  FileCode,
  Maximize2,
  Minimize2,
  RefreshCw,
  FileText,
  Sliders,
  ShieldCheck,
  ChevronRight,
  Gauge,
  Plus,
  Trash2,
  Save,
  Download,
  Upload,
  X,
  File,
  AlertCircle,
  PanelRightClose,
  PanelRightOpen,
  Radio,
  Bug,
  Pause,
  StepForward,
  RotateCcw,
  Activity,
  Send,
  Package,
  Edit3
} from 'lucide-react';

const DEFAULT_PROJECT_FILES = {
  "main.c": `/* 
 * Embedded Application Entrypoint
 * Target: STM32F103xE (ARM Cortex-M3 @ 72MHz)
 */
#include <stdint.h>
#include <stdbool.h>
#include "telemetry.h"

int main(void) {
    uart2_init(115200);
    delay_ms(100);

    uart2_send("[TELEMETRY] CLIENT_APP_INIT: Multi-File Firmware Online STATUS=PASS\\r\\n");

    while (1) {
        if (uart2_has_data()) {
            char rx = uart2_read_char();
            if (rx == '\\r' || rx == '\\n') {
                uart2_send("\\r\\n[TELEMETRY] PKT_ECHO: OK STATUS=PASS\\r\\n");
            } else {
                uart2_send_char(rx);
            }
        }
    }
    return 0;
}
`,
  "telemetry.h": `/*
 * Hardware Telemetry & Communication Subsystem
 */
#ifndef TELEMETRY_H
#define TELEMETRY_H

#include <stdint.h>
#include <stdbool.h>

void uart2_init(uint32_t baud);
void uart2_send(const char *str);
void uart2_send_char(char c);
char uart2_read_char(void);
bool uart2_has_data(void);
void delay_ms(uint32_t ms);

#endif // TELEMETRY_H
`,
  "telemetry.c": `/*
 * Hardware Telemetry Implementation for STM32F103
 */
#include "telemetry.h"

#define RCC_APB2ENR    (*(volatile uint32_t *)0x40021018)
#define RCC_APB1ENR    (*(volatile uint32_t *)0x4002101C)
#define GPIOA_CRL      (*(volatile uint32_t *)0x40010800)
#define USART2_SR      (*(volatile uint32_t *)0x40004400)
#define USART2_DR      (*(volatile uint32_t *)0x40004404)
#define USART2_BRR     (*(volatile uint32_t *)0x40004408)
#define USART2_CR1     (*(volatile uint32_t *)0x4000440C)

void delay_ms(uint32_t ms) {
    for (volatile uint32_t i = 0; i < ms * 7200; i++) {
        __asm__("nop");
    }
}

void uart2_init(uint32_t baud) {
    (void)baud;
    RCC_APB2ENR |= (1 << 2);   // Enable GPIOA Clock
    RCC_APB1ENR |= (1 << 17);  // Enable USART2 Clock

    // PA2: AF Push-Pull (TX), PA3: Input Floating (RX)
    GPIOA_CRL &= ~(0xFF00);
    GPIOA_CRL |=  (0x4B00);

    USART2_BRR = 0x0138;       // 115200 Baud @ 36MHz APB1
    USART2_CR1 |= (1 << 3) | (1 << 2) | (1 << 13); // TE | RE | UE
}

void uart2_send_char(char c) {
    while (!(USART2_SR & (1 << 7)));
    USART2_DR = (c & 0xFF);
}

void uart2_send(const char *str) {
    while (*str) {
        uart2_send_char(*str++);
    }
}

bool uart2_has_data(void) {
    return (USART2_SR & (1 << 5)) != 0;
}

char uart2_read_char(void) {
    while (!uart2_has_data());
    return (char)(USART2_DR & 0xFF);
}
`
};

export const cleanCodeFormatting = (code) => {
  if (!code || typeof code !== 'string') return "";
  let cleaned = code;
  const realNewlines = (cleaned.match(/\n/g) || []).length;
  // Only unescape double-escaped \n / \t / \" when an LLM serialized the entire code into a single line (0 real newlines)
  if (realNewlines === 0 && (cleaned.includes('\\n') || cleaned.includes('\\r'))) {
    cleaned = cleaned.replace(/\\r\\n/g, '\n').replace(/\\n/g, '\n').replace(/\\r/g, '\n');
    if (cleaned.includes('\\t')) {
      cleaned = cleaned.replace(/\\t/g, '    ');
    }
    if (cleaned.includes('\\"')) {
      cleaned = cleaned.replace(/\\"/g, '"');
    }
  }
  // Unescape malformed #include \"...\" directives only, preserving valid \" inside C/Python string literals
  cleaned = cleaned.replace(/^(\s*#\s*include\s*)\\"([^"\\]+)\\"/gm, '$1"$2"');
  cleaned = cleaned.replace(/^(\s*#\s*include\s*)\\"([^"\\]+)>/gm, '$1<$2>');
  // Strip outer markdown code blocks if wrapped
  cleaned = cleaned.replace(/^```[a-zA-Z0-9_-]*\s*\n?/m, '').replace(/\n?```\s*$/m, '');
  return cleaned.trim() + '\n';
};

export default function EmbeddedIDEPanel({ onOpenValidation, activeMcu = "STM32F103xE" }) {
  // ── Multi-File Project State ────────────────────────────────────────────────
  const [files, setFiles] = useState(() => {
    try {
      const saved = localStorage.getItem('mcu_ide_project_files_v2');
      if (saved) {
        const parsed = JSON.parse(saved);
        if (parsed && typeof parsed === 'object' && Object.keys(parsed).length > 0) {
          const sanitized = {};
          for (const [k, v] of Object.entries(parsed)) {
            sanitized[k] = cleanCodeFormatting(v);
          }
          return sanitized;
        }
      }
    } catch (e) {
      console.warn("Could not load saved project from localStorage:", e);
    }
    return DEFAULT_PROJECT_FILES;
  });

  const [activeFile, setActiveFile] = useState("main.c");
  const [dirtyFiles, setDirtyFiles] = useState(new Set());
  const [saveToast, setSaveToast] = useState("");
  const [showNewFileModal, setShowNewFileModal] = useState(false);
  const [newFileNameInput, setNewFileNameInput] = useState("");

  const [language, setLanguage] = useState("c");
  const [targetMcu, setTargetMcu] = useState(() => {
    return localStorage.getItem('mcu_ide_target_mcu') || activeMcu;
  });
  const [toolchainGrid, setToolchainGrid] = useState({});
  const [selectedToolchain, setSelectedToolchain] = useState('auto');
  const [optimization, setOptimization] = useState("-O2");
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [aiCollapsed, setAiCollapsed] = useState(false);

  // Connected Board State from Hardware Detector
  const [detectedBoard, setDetectedBoard] = useState(null);

  // Bottom Console Tabs: 'compiler' | 'memory' | 'flasher'
  const [bottomTab, setBottomTab] = useState("compiler");
  const [consoleOutput, setConsoleOutput] = useState("Ready. Press 'Build' (F7 / Ctrl+B) or 'Load to Board' (Ctrl+D).");
  const [memoryStats, setMemoryStats] = useState(null);
  const [buildArtifacts, setBuildArtifacts] = useState({ hexPath: null, binPath: null, elfPath: null });
  const buildArtifactsRef = useRef({ hexPath: null, binPath: null, elfPath: null });

  const [diagnosticsList, setDiagnosticsList] = useState([]);
  const [highlightedLine, setHighlightedLine] = useState(null);

  // Right AI Panel: 'resolver' | 'optimizer'
  const [aiTab, setAiTab] = useState("resolver");
  const [isAiLoading, setIsAiLoading] = useState(false);
  const [aiIssues, setAiIssues] = useState([]);
  const [aiSummary, setAiSummary] = useState("");
  const [aiFixedCode, setAiFixedCode] = useState(null);
  const [aiOptimizedCode, setAiOptimizedCode] = useState(null);
  const [optGoal, setOptGoal] = useState("speed");
  const [optGain, setOptGain] = useState("");
  const [optImprovements, setOptImprovements] = useState([]);

  // Templates & status
  const [templates, setTemplates] = useState({});
  const [isBuilding, setIsBuilding] = useState(false);
  const [isDumping, setIsDumping] = useState(false);

  // Pre-Flight Static Safety Audit & Python Target COM
  const [preflightReport, setPreflightReport] = useState(null);
  const [isPreflighting, setIsPreflighting] = useState(false);
  const [pythonTargetPort, setPythonTargetPort] = useState("HOST");
  const [availableComPorts, setAvailableComPorts] = useState([]);

  // SWD Debugger, Register Inspector, Fault Decoder & SEGGER RTT
  const [debugStatus, setDebugStatus] = useState(null);
  const [debugRegisters, setDebugRegisters] = useState(null);
  const [selectedPeripheral, setSelectedPeripheral] = useState("RCC");
  const [faultReport, setFaultReport] = useState(null);
  const [memoryAddr, setMemoryAddr] = useState("0x20000000");
  const [memoryDump, setMemoryDump] = useState(null);
  const [rttText, setRttText] = useState("");
  const [rttStatusMsg, setRttStatusMsg] = useState("");
  const [rttCmdInput, setRttCmdInput] = useState("");
  const [swoReport, setSwoReport] = useState(null);
  const [regWriteAddr, setRegWriteAddr] = useState("");
  const [regWriteVal, setRegWriteVal] = useState("");
  const [regVerifyReadback, setRegVerifyReadback] = useState(true);
  const [regWriteResult, setRegWriteResult] = useState(null);
  const [expandedRegIdx, setExpandedRegIdx] = useState(null);
  const [mcuSpecs, setMcuSpecs] = useState({});
  const [packUploadStatus, setPackUploadStatus] = useState("");
  const [isDebugBusy, setIsDebugBusy] = useState(false);
  const [debugError, setDebugError] = useState("");
  const svdInputRef = useRef(null);
  const packInputRef = useRef(null);

  // Live Telemetry Waveform Plotter & SWD Logic Timing Scope (Zero-Mock)
  const agentsList = getAgentsList();
  const [waveformSlug, setWaveformSlug] = useState("uart");
  const [waveformSamples, setWaveformSamples] = useState([]);
  const [waveformPolling, setWaveformPolling] = useState(false);
  const [waveformLoading, setWaveformLoading] = useState(false);

  const [logicAddr, setLogicAddr] = useState("0x4001100C");
  const [logicCount, setLogicCount] = useState(32);
  const [logicIntervalMs, setLogicIntervalMs] = useState(5);
  const [logicBitMask, setLogicBitMask] = useState("0xFFFF");
  const [logicCapture, setLogicCapture] = useState(null);
  const [logicLoading, setLogicLoading] = useState(false);
  const [logicPolling, setLogicPolling] = useState(false);
  const [logicError, setLogicError] = useState("");

  const textareaRef = useRef(null);
  const lineNumbersRef = useRef(null);
  const fileInputRef = useRef(null);

  // Auto-save project to localStorage
  useEffect(() => {
    try {
      localStorage.setItem('mcu_ide_project_files_v2', JSON.stringify(files));
    } catch (e) {
      console.warn("Failed to auto-save to localStorage", e);
    }
  }, [files]);

  // Persist target MCU selection
  useEffect(() => {
    try {
      localStorage.setItem('mcu_ide_target_mcu', targetMcu);
    } catch (e) { }
  }, [targetMcu]);

  // Load Multi-Architecture Toolchain Grid cross-compilers
  useEffect(() => {
    fetchToolchains()
      .then(tc => {
        if (tc && typeof tc === 'object') setToolchainGrid(tc);
      })
      .catch(() => {});
  }, []);

  // Hardware Discovery: query flasher status & listen to live board-stream
  useEffect(() => {
    // 1. Initial status fetch
    fetch('http://127.0.0.1:8012/api/flasher/status')
      .then(r => r.json())
      .then(data => {
        const board = data.activeBoard || data.board;
        if (board && board.targetMcu && board.targetMcu !== 'Scanning...' && board.targetMcu !== 'None (Hardware Disconnected)') {
          setDetectedBoard(board);
          setTargetMcu(board.targetMcu);
        }
      })
      .catch(() => { });

    // 2. SSE subscription to hot-plug board events
    let sse;
    try {
      sse = new EventSource('http://127.0.0.1:8012/api/flasher/board-stream');
      sse.onmessage = (event) => {
        try {
          const board = JSON.parse(event.data);
          if (board && board.targetMcu && board.targetMcu !== 'Scanning...' && board.targetMcu !== 'None (Hardware Disconnected)') {
            setDetectedBoard(board);
            setTargetMcu(board.targetMcu);
          } else {
            setDetectedBoard(null);
          }
        } catch (e) { }
      };
    } catch (e) { }

    return () => {
      if (sse) sse.close();
    };
  }, []);

  // Load Templates & Dynamic MCU Specs from backend + inspect serial ports
  useEffect(() => {
    getIDETemplates().then(d => {
      if (d.templates) setTemplates(d.templates);
    }).catch(() => { });
    getIDEMCUSpecs().then(d => {
      if (d?.specs && typeof d.specs === 'object') setMcuSpecs(d.specs);
    }).catch(() => { });
    scanConnectedBoard().then(b => {
      const ports = [];
      if (Array.isArray(b?.availablePorts)) ports.push(...b.availablePorts);
      else if (b?.comPort && b.comPort !== 'N/A' && b.comPort !== 'Disconnected' && !b.comPort.startsWith('SWD')) ports.push(b.comPort);
      setAvailableComPorts(Array.from(new Set(ports)));
    }).catch(() => { });
  }, []);

  // Poll live hardware telemetry samples & optional logic scope when Waveform tab is active
  const fetchWaveformSamples = async (slug = waveformSlug) => {
    const agentObj = agentsList.find(a => a.slug === slug);
    if (!agentObj) return;
    setWaveformLoading(true);
    try {
      const res = await getAgentTelemetrySamples(agentObj.slug, agentObj.port);
      setWaveformSamples(Array.isArray(res?.samples) ? res.samples : []);
    } catch (e) {
      setWaveformSamples([]);
    } finally {
      setWaveformLoading(false);
    }
  };

  const handleCaptureLogicScope = async () => {
    setLogicLoading(true);
    setLogicError("");
    try {
      const addrs = String(logicAddr || "0x4001100C")
        .split(",")
        .map(s => s.trim())
        .filter(Boolean);
      const parsedMask = /^0x/i.test(String(logicBitMask).trim())
        ? parseInt(String(logicBitMask).trim(), 16)
        : (parseInt(String(logicBitMask).trim(), 10) || 0xFFFF);
      const res = await sampleDebugSignals({
        addresses: addrs.length > 0 ? addrs : ["0x4001100C"],
        sampleCount: Number(logicCount) || 32,
        intervalMs: Number(logicIntervalMs) || 5.0,
        bitMask: Number.isNaN(parsedMask) ? 0xFFFF : parsedMask
      });
      if (!res?.target_connected && res?.error) {
        setLogicError(res.error);
      } else if (res?.error) {
        setLogicError(res.error);
      } else {
        setLogicCapture(res);
      }
    } catch (e) {
      setLogicError(e.message);
    } finally {
      setLogicLoading(false);
    }
  };

  useEffect(() => {
    if (bottomTab !== 'waveform') return;
    fetchWaveformSamples(waveformSlug);
    if (!waveformPolling) return;
    const iv = setInterval(() => fetchWaveformSamples(waveformSlug), 2000);
    return () => clearInterval(iv);
  }, [bottomTab, waveformSlug, waveformPolling]);

  useEffect(() => {
    if (bottomTab !== 'waveform' || !logicPolling) return;
    handleCaptureLogicScope();
    const iv = setInterval(() => {
      handleCaptureLogicScope();
    }, Math.max(800, Number(logicCount || 32) * Number(logicIntervalMs || 5) + 400));
    return () => clearInterval(iv);
  }, [bottomTab, logicPolling, logicAddr, logicCount, logicIntervalMs, logicBitMask]);

  // Update active file if it was deleted
  useEffect(() => {
    if (!files[activeFile]) {
      const keys = Object.keys(files);
      if (keys.length > 0) {
        setActiveFile(keys[0]);
      }
    }
  }, [files, activeFile]);

  // Sync line numbers scroll with textarea
  const handleScroll = (e) => {
    if (lineNumbersRef.current) {
      lineNumbersRef.current.scrollTop = e.target.scrollTop;
    }
  };

  // Wheel over line numbers forwards to code textarea
  const handleGutterWheel = (e) => {
    e.preventDefault();
    if (textareaRef.current) {
      textareaRef.current.scrollTop += e.deltaY;
      if (lineNumbersRef.current) {
        lineNumbersRef.current.scrollTop = textareaRef.current.scrollTop;
      }
    }
  };

  // Editor content changer
  const handleCodeChange = (newCode) => {
    setFiles(prev => ({ ...prev, [activeFile]: newCode }));
    setDirtyFiles(prev => new Set(prev).add(activeFile));
  };

  // Keyboard Shortcuts: Ctrl+S (Save), Ctrl+B (Build), Ctrl+D (Dump)
  const handleKeyDown = (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key === 's') {
      e.preventDefault();
      handleSaveActiveFile();
    } else if (e.key === 'Tab') {
      e.preventDefault();
      const start = e.target.selectionStart;
      const end = e.target.selectionEnd;
      const val = e.target.value;
      const newVal = val.substring(0, start) + "    " + val.substring(end);
      handleCodeChange(newVal);
      setTimeout(() => {
        if (textareaRef.current) {
          textareaRef.current.selectionStart = textareaRef.current.selectionEnd = start + 4;
        }
      }, 0);
    } else if ((e.ctrlKey || e.metaKey) && e.key === 'b') {
      e.preventDefault();
      handleCompile();
    } else if ((e.ctrlKey || e.metaKey) && e.key === 'd') {
      e.preventDefault();
      handleDump();
    }
  };

  // ── File Management Actions ─────────────────────────────────────────────────
  const handleSaveActiveFile = () => {
    setDirtyFiles(prev => {
      const next = new Set(prev);
      next.delete(activeFile);
      return next;
    });
    setSaveToast(`Saved "${activeFile}"`);
    setTimeout(() => setSaveToast(""), 2000);
  };

  const handleCreateNewFile = () => {
    let name = newFileNameInput.trim();
    if (!name) return;
    if (!name.includes('.')) {
      name = name + (language === 'python' ? '.py' : '.c');
    }
    if (files[name]) {
      alert(`File "${name}" already exists.`);
      return;
    }
    setFiles(prev => ({
      ...prev,
      [name]: name.endsWith('.h')
        ? `#ifndef ${name.replace(/[^a-zA-Z0-9]/g, '_').toUpperCase()}\n#define ${name.replace(/[^a-zA-Z0-9]/g, '_').toUpperCase()}\n\n// Header declarations\n\n#endif\n`
        : `// ${name}\n`
    }));
    setActiveFile(name);
    setNewFileNameInput("");
    setShowNewFileModal(false);
  };

  const handleDeleteFile = (fileName, e) => {
    e.stopPropagation();
    if (Object.keys(files).length <= 1) {
      alert("Cannot delete the only remaining file in the project.");
      return;
    }
    if (window.confirm(`Delete "${fileName}"? This cannot be undone.`)) {
      setFiles(prev => {
        const next = { ...prev };
        delete next[fileName];
        return next;
      });
      setDirtyFiles(prev => {
        const next = new Set(prev);
        next.delete(fileName);
        return next;
      });
    }
  };

  const handleFileUpload = (e) => {
    const uploaded = e.target.files;
    if (!uploaded || uploaded.length === 0) return;

    const isSingleUpload = uploaded.length === 1;
    Array.from(uploaded).forEach(file => {
      const reader = new FileReader();
      reader.onload = (event) => {
        const content = event.target.result;
        const isStandaloneC = isSingleUpload && /\b(int|void)\s+main\s*\(/.test(String(content)) && !/telemetry\.h/.test(String(content));
        setFiles(prev => {
          const next = { ...prev, [file.name]: content };
          if (isStandaloneC && !dirtyFiles.has('telemetry.c')) {
            delete next['telemetry.c'];
            delete next['telemetry.h'];
          }
          return next;
        });
        setActiveFile(file.name);
      };
      reader.readAsText(file);
    });

    e.target.value = null;
    setSaveToast("Files imported into workspace!");
    setTimeout(() => setSaveToast(""), 2500);
  };

  const handleExportProject = () => {
    const activeContent = files[activeFile] || "";
    const blob = new Blob([activeContent], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = activeFile;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleTemplateSelect = (key) => {
    const tmpl = templates[key];
    if (tmpl) {
      setLanguage(tmpl.language);
      setTargetMcu(tmpl.target_mcu || targetMcu);
      if (tmpl.files && typeof tmpl.files === 'object') {
        setFiles(tmpl.files);
        const keys = Object.keys(tmpl.files);
        setActiveFile(keys.includes("main.c") ? "main.c" : keys[0]);
      } else if (tmpl.code) {
        setFiles({ [tmpl.filename || "main.c"]: tmpl.code });
        setActiveFile(tmpl.filename || "main.c");
      }
      setDirtyFiles(new Set());
      setConsoleOutput(`Loaded project template: "${tmpl.title}". Ready to compile.`);
    }
  };

  // ── 1. Compile / Build (Multi-file aware, returns compile result) ───────────
  const handleCompile = async (overrideFiles = null) => {
    const projectToCompile = (overrideFiles && typeof overrideFiles === 'object' && !(overrideFiles instanceof Event) && !overrideFiles.nativeEvent)
      ? overrideFiles
      : files;
    setIsBuilding(true);
    setBottomTab("compiler");
    setHighlightedLine(null);
    setConsoleOutput(`[BUILD] Invoking cross-compilation pipeline for ${targetMcu} across ${Object.keys(projectToCompile).length} project file(s)...\nTarget MCU: ${targetMcu}\nOptimization: ${optimization}`);

    try {
      const res = await compileIDECode({
        files: projectToCompile,
        code: projectToCompile[activeFile] || "",
        language,
        target_mcu: targetMcu,
        optimization,
        filename: activeFile
      });

      setPreflightReport(res.preflight || null);
      if (res.success) {
        setConsoleOutput(res.output || "[SUCCESS] Unified compilation completed with 0 errors.");
        setMemoryStats(res.memory_stats);
        const artifacts = { hexPath: res.hex_path, binPath: res.bin_path, elfPath: res.elf_path };
        setBuildArtifacts(artifacts);
        buildArtifactsRef.current = artifacts;
        setDiagnosticsList([]);
        setDirtyFiles(new Set());
        return res;
      } else {
        const diags = res.diagnostics || [];
        setDiagnosticsList(diags);
        setConsoleOutput(
          `[COMPILATION FAILED]\n${res.output}\n\n` +
          `[ERRORS DETECTED: ${res.errors?.length || diags.length || 1}]\n` +
          `Click on any error below to jump directly to the defect in the code editor, or click 'AI Error Resolver' to auto-fix.`
        );
        if (diags.length > 0) {
          const firstDiag = diags[0];
          if (firstDiag.file && projectToCompile[firstDiag.file]) {
            setActiveFile(firstDiag.file);
            setHighlightedLine(firstDiag.line);
          }
        }
        return res;
      }
    } catch (e) {
      setConsoleOutput(`[BUILD ERROR] ${e.message}`);
      return { success: false, error: e.message };
    } finally {
      setIsBuilding(false);
    }
  };

  // ── 2. Dump / Flash to MCU (Auto-compiles first if uncompiled/dirty) ─────────
  const handleDump = async () => {
    let hexPath = buildArtifactsRef.current.hexPath;
    let binPath = buildArtifactsRef.current.binPath;

    // If no binary built yet, or user modified code, compile fresh firmware first!
    if (!hexPath || dirtyFiles.size > 0) {
      setBottomTab("compiler");
      setConsoleOutput("[DUMP] Compiling latest project code before dumping to MCU...");
      const compileRes = await handleCompile();
      if (!compileRes || !compileRes.success) {
        setConsoleOutput("[DUMP ABORTED] Compilation failed with errors. Fix code defects before flashing.");
        return;
      }
      hexPath = compileRes.hex_path;
      binPath = compileRes.bin_path;
    }

    setIsDumping(true);
    setBottomTab("flasher");
    setConsoleOutput(`[FLASHER] Initializing direct MCU hardware dump on target ${targetMcu}...\nFirmware File: ${hexPath || binPath}`);

    try {
      const res = await dumpIDEFirmware({
        hex_path: hexPath,
        bin_path: binPath,
        target_mcu: targetMcu
      });

      if (res.success) {
        setConsoleOutput(
          `[DUMP SUCCESS] Firmware successfully flashed to ${targetMcu} in ${res.duration_s}s!\n` +
          (res.logs ? res.logs.join('\n') : '') +
          `\n\nTarget silicon is now running your compiled application!`
        );
      } else {
        setConsoleOutput(`[DUMP FAILED] ${res.message}\n` + (res.logs ? res.logs.join('\n') : ''));
      }
    } catch (e) {
      setConsoleOutput(`[DUMP ERROR] ${e.message}`);
    } finally {
      setIsDumping(false);
    }
  };

  // ── 3. Run Python (Host CPython or MicroPython Raw REPL) ────────────────────
  const handleRunPython = async () => {
    setBottomTab("compiler");
    const targetDesc = pythonTargetPort && pythonTargetPort !== "HOST"
      ? `MicroPython MCU Raw REPL (${pythonTargetPort})`
      : "Host CPython Runtime";
    setConsoleOutput(`[RUN] Executing ${activeFile} via ${targetDesc}...`);
    try {
      const res = await runIDEPython({
        code: files[activeFile] || "",
        files,
        filename: activeFile,
        target_port: pythonTargetPort
      });
      if (res.success) {
        setConsoleOutput(
          `[PYTHON EXECUTION SUCCESS] (${res.execution_mode || targetDesc})\nSTDOUT:\n${res.stdout || '(empty output)'}` +
          (res.stderr ? `\nSTDERR:\n${res.stderr}` : '')
        );
      } else {
        setConsoleOutput(
          `[PYTHON EXECUTION FAILED] (${res.execution_mode || targetDesc})\nSTDERR:\n${res.stderr || ''}\nSTDOUT:\n${res.stdout || ''}`
        );
      }
    } catch (e) {
      setConsoleOutput(`[PYTHON ERROR] ${e.message}`);
    }
  };

  // ── 3b. Pre-Flight Hardware Safety Audit ───────────  ─────────────────────────
  const handleRunPreflight = async () => {
    setIsPreflighting(true);
    setBottomTab("compiler");
    try {
      const res = await runIDEPreflight({
        files,
        code: files[activeFile] || "",
        filename: activeFile,
        language,
        target_mcu: targetMcu
      });
      setPreflightReport(res);
      setConsoleOutput(
        `[PRE-FLIGHT AUDIT] Target: ${res.target_mcu} (Assumed Clock: ${res.clock_assumed_mhz || '?'} MHz)\n` +
        `Critical: ${res.critical || 0} | Warnings: ${res.warnings || 0} | Status: ${res.passed ? 'PASS' : 'CRITICAL HAZARDS FOUND'}`
      );
    } catch (e) {
      setConsoleOutput(`[PRE-FLIGHT ERROR] ${e.message}`);
    } finally {
      setIsPreflighting(false);
    }
  };

  // ── 3c. SWD Live Debugger, Fault Decoder & SEGGER RTT Handlers ──────────────
  const refreshDebugState = async (periph = selectedPeripheral) => {
    setIsDebugBusy(true);
    setDebugError("");
    try {
      const [st, regs] = await Promise.all([
        getDebugStatus(),
        getDebugRegisters(periph, true).catch(err => ({ target_connected: false, error: err.message }))
      ]);
      setDebugStatus(st);
      setDebugRegisters(regs);
      if (st?.target_connected) {
        // Auto-check Cortex-M HardFault registers (CFSR/HFSR/PC/backtrace)
        analyzeDebugFault(buildArtifactsRef.current.elfPath)
          .then(fault => {
            if (fault && fault.target_connected) setFaultReport(fault);
          })
          .catch(() => { });
      }
      if (regs?.error && !regs?.target_connected) {
        setDebugError(regs.error);
      } else if (st?.error && !st?.target_connected) {
        setDebugError(st.error);
      }
    } catch (e) {
      setDebugError(e.message);
    } finally {
      setIsDebugBusy(false);
    }
  };

  const handleDebugControl = async (action) => {
    setIsDebugBusy(true);
    setDebugError("");
    try {
      const res = await controlDebugTarget(action);
      if (!res.success && res.error) {
        setDebugError(res.error);
      } else {
        await refreshDebugState(selectedPeripheral);
      }
    } catch (e) {
      setDebugError(e.message);
    } finally {
      setIsDebugBusy(false);
    }
  };

  const handleInspectFault = async () => {
    setIsDebugBusy(true);
    setDebugError("");
    try {
      const res = await analyzeDebugFault(buildArtifactsRef.current.elfPath);
      setFaultReport(res);
      if (!res.target_connected && res.error) setDebugError(res.error);
    } catch (e) {
      setDebugError(e.message);
    } finally {
      setIsDebugBusy(false);
    }
  };

  const handleReadMemory = async () => {
    setIsDebugBusy(true);
    setDebugError("");
    try {
      const res = await readDebugMemory(memoryAddr || '0x20000000', 16);
      setMemoryDump(res);
      if (!res.target_connected && res.error) setDebugError(res.error);
    } catch (e) {
      setDebugError(e.message);
    } finally {
      setIsDebugBusy(false);
    }
  };

  const handleReadRTT = async () => {
    setIsDebugBusy(true);
    setDebugError("");
    try {
      const res = await readDebugRTT();
      if (res.data) {
        setRttText(prev => prev + res.data);
      }
      setRttStatusMsg(
        res.rtt_found
          ? `RTT CB @ ${res.cb_addr} (${res.buffer_size || 0}B buffer)`
          : (res.message || res.error || "No RTT Control Block found in target SRAM.")
      );
    } catch (e) {
      setDebugError(e.message);
    } finally {
      setIsDebugBusy(false);
    }
  };

  const handleSVDUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setIsDebugBusy(true);
    setDebugError("");
    try {
      const res = await uploadDebugSVD(file);
      getIDEMCUSpecs().then(d => {
        if (d?.specs) setMcuSpecs(d.specs);
      }).catch(() => { });
      if (res.peripherals?.length > 0) {
        setSelectedPeripheral(res.peripherals[0]);
        await refreshDebugState(res.peripherals[0]);
      }
    } catch (err) {
      setDebugError(err.message);
    } finally {
      setIsDebugBusy(false);
      e.target.value = "";
    }
  };

  const handlePackUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setIsDebugBusy(true);
    setPackUploadStatus(`Importing ${file.name}...`);
    try {
      const res = await uploadPackOrSVD(file);
      if (res?.specs && typeof res.specs === 'object') {
        setMcuSpecs(res.specs);
      }
      const nextMcu = res?.primary_mcu || res?.device;
      if (nextMcu) setTargetMcu(nextMcu);
      if (Array.isArray(res?.peripherals) && res.peripherals.length > 0) {
        setSelectedPeripheral(res.peripherals[0]);
      }
      setPackUploadStatus(`Loaded ${nextMcu || file.name} (${res?.peripheral_count || 0} peripherals)`);
      setConsoleOutput(
        `[PACK / SVD IMPORTED] Device: ${nextMcu || 'Unknown'} (${res?.source_type || 'svd'})\n` +
        `Peripherals Parsed: ${res?.peripheral_count || 0} | Bitfield Registers: ${res?.registers_count || 0}\n` +
        `Memory Origins & SVD registers are now active for compilation, pre-flight audit, and SWD register view.`
      );
      setTimeout(() => setPackUploadStatus(""), 5000);
    } catch (err) {
      setPackUploadStatus(`Import failed: ${err.message}`);
      setDebugError(err.message);
    } finally {
      setIsDebugBusy(false);
      e.target.value = "";
    }
  };

  const handleWriteRegister = async (e) => {
    if (e?.preventDefault) e.preventDefault();
    if (!regWriteAddr.trim() || !regWriteVal.trim()) return;
    setIsDebugBusy(true);
    setDebugError("");
    try {
      const res = await writeDebugRegister(regWriteAddr.trim(), regWriteVal.trim(), regVerifyReadback);
      setRegWriteResult(res);
      if (!res.target_connected && res.error) {
        setDebugError(res.error);
      } else {
        await refreshDebugState(selectedPeripheral);
      }
    } catch (err) {
      setDebugError(err.message);
    } finally {
      setIsDebugBusy(false);
    }
  };

  const handleSendRTT = async (e) => {
    if (e?.preventDefault) e.preventDefault();
    if (!rttCmdInput) return;
    setIsDebugBusy(true);
    setDebugError("");
    try {
      const line = rttCmdInput.endsWith("\n") ? rttCmdInput : `${rttCmdInput}\n`;
      const res = await sendDebugRTT(line);
      if (res.bytes_written > 0) {
        setRttText(prev => prev + `> ${rttCmdInput}\n`);
        setRttCmdInput("");
        setRttStatusMsg(`Sent ${res.bytes_written}B to RTT DownBuffer[0] @ ${res.cb_addr}`);
      } else {
        setRttStatusMsg(res.error || "No bytes written to RTT DownBuffer[0]");
        if (res.error) setDebugError(res.error);
      }
    } catch (err) {
      setDebugError(err.message);
    } finally {
      setIsDebugBusy(false);
    }
  };

  const handleCheckSWO = async (enable = false) => {
    setIsDebugBusy(true);
    setDebugError("");
    try {
      const res = await getDebugSWO(enable);
      setSwoReport(res);
      if (!res.target_connected && res.error) setDebugError(res.error);
    } catch (err) {
      setDebugError(err.message);
    } finally {
      setIsDebugBusy(false);
    }
  };

  const jumpToResolvedLocation = (resolvedText) => {
    const m = String(resolvedText || "").match(/([^\\/:]+?\.(?:c|cpp|h|py)):(\d+)/i);
    if (!m) return;
    const baseName = m[1];
    const lineNo = parseInt(m[2], 10);
    const matchedKey = Object.keys(files).find(k => k.toLowerCase() === baseName.toLowerCase() || k.toLowerCase().endsWith('/' + baseName.toLowerCase()));
    if (matchedKey) {
      handleJumpToDiagnostic({ file: matchedKey, line: lineNo });
    }
  };

  // ── 4. AI Error Resolver & 1-Click Fix ──────────────────────────────────────
  const handleAIAnalyze = async (customErrorLog = null) => {
    setIsAiLoading(true);
    setAiTab("resolver");
    setAiFixedCode(null);
    setAiIssues([]);
    setAiSummary("");
    const effectiveErrorLog =
      typeof customErrorLog === "string" && customErrorLog.trim()
        ? customErrorLog
        : consoleOutput;
    try {
      const res = await analyzeAndFixIDECode({
        files,
        code: files[activeFile] || "",
        active_file: activeFile,
        language,
        target_mcu: targetMcu,
        error_log: effectiveErrorLog
      });
      setAiIssues(res.issues || []);
      setAiSummary(res.summary || "Analysis complete.");
      const cleanFixed = res.fixed_code ? cleanCodeFormatting(res.fixed_code) : null;
      const currentCode = cleanCodeFormatting(files[activeFile] || "");
      setAiFixedCode(cleanFixed && cleanFixed.trim() !== currentCode.trim() ? cleanFixed : null);
    } catch (e) {
      setAiSummary(`AI Analysis Error: ${e.message}`);
      setAiFixedCode(null);
    } finally {
      setIsAiLoading(false);
    }
  };

  const handleApplyAIFix = () => {
    if (aiFixedCode) {
      const clean = cleanCodeFormatting(aiFixedCode);
      const updatedFiles = { ...files, [activeFile]: clean };
      setFiles(updatedFiles);
      setDirtyFiles(prev => new Set(prev).add(activeFile));
      setConsoleOutput(`[AI PATCH APPLIED] Patched code applied to "${activeFile}". Verifying build...`);
      setAiFixedCode(null);
      setHighlightedLine(null);
      setDiagnosticsList([]);
      handleCompile(updatedFiles);
    }
  };

  // ── 5. AI Optimizer ─────────────────────────────────────────────────────────
  const handleAIOptimize = async () => {
    setIsAiLoading(true);
    setAiTab("optimizer");
    setAiOptimizedCode(null);
    setOptImprovements([]);
    setOptGain("");
    try {
      const res = await optimizeIDECode({
        files,
        code: files[activeFile] || "",
        active_file: activeFile,
        language,
        target_mcu: targetMcu,
        goal: optGoal
      });
      setOptGain(res.projected_gain || "");
      setOptImprovements(res.optimizations || []);
      const cleanOpt = res.optimized_code ? cleanCodeFormatting(res.optimized_code) : null;
      setAiOptimizedCode(cleanOpt);
    } catch (e) {
      setOptGain(`Optimization Error: ${e.message}`);
      setAiOptimizedCode(null);
    } finally {
      setIsAiLoading(false);
    }
  };

  const handleApplyAIOptimization = () => {
    if (aiOptimizedCode) {
      const clean = cleanCodeFormatting(aiOptimizedCode);
      const updatedFiles = { ...files, [activeFile]: clean };
      setFiles(updatedFiles);
      setDirtyFiles(prev => new Set(prev).add(activeFile));
      setConsoleOutput(`[OPTIMIZATION APPLIED] Optimized code written to "${activeFile}". Rebuilding...`);
      setAiOptimizedCode(null);
      handleCompile(updatedFiles);
    }
  };

  // Jump to specific error line from diagnostic tag
  const handleJumpToDiagnostic = (diag) => {
    if (diag.file && files[diag.file]) {
      setActiveFile(diag.file);
    }
    setHighlightedLine(diag.line);
    if (textareaRef.current) {
      const linesArr = (files[diag.file] || files[activeFile] || "").split("\n");
      let charPos = 0;
      for (let i = 0; i < Math.min(diag.line - 1, linesArr.length); i++) {
        charPos += linesArr[i].length + 1;
      }
      textareaRef.current.focus();
      textareaRef.current.setSelectionRange(charPos, charPos + (linesArr[diag.line - 1]?.length || 0));
      // Scroll to that line smoothly
      const lineHeightPx = 20;
      textareaRef.current.scrollTop = Math.max(0, (diag.line - 5) * lineHeightPx);
      if (lineNumbersRef.current) {
        lineNumbersRef.current.scrollTop = textareaRef.current.scrollTop;
      }
    }
  };

  const currentCode = files[activeFile] || "";
  const linesCount = currentCode.split('\n').length;

  return (
    <div className={`embedded-ide-container ${isFullscreen ? 'ide-fullscreen' : ''}`}>
      {/* ── Top Header Toolbar ───────────────────────────────────────────────── */}
      <div className="ide-header">
        <div className="ide-title-group">
          <div className="ide-icon-badge">
            <Code2 size={20} color="var(--accent-color)" />
          </div>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
              <h3 className="ide-heading">Code Editor</h3>
              <span className="ide-tag">Many files</span>
              {detectedBoard ? (
                <span className="ide-board-live-badge" title="Hardware automatically identified over SWD debug probe">
                  <span className="live-dot" /> {detectedBoard.targetMcu || "Hardware Connected"} (SWD)
                </span>
              ) : (
                <span className="ide-board-standalone-badge">
                  Standalone Mode
                </span>
              )}
              {saveToast && (
                <span className="ide-save-toast">
                  <CheckCircle2 size={12} /> {saveToast}
                </span>
              )}
            </div>
            <div className="ide-subheading">
              Write C or Python, build it, and load it onto your board
            </div>
          </div>
        </div>

        <div className="ide-actions-group">
          {/* Target MCU Selector */}
          <div className="ide-select-wrapper" title="Target Microcontroller (Auto-detected if physical hardware is connected)">
            <Cpu size={14} color="var(--accent-color)" />
            <select
              className="ide-select"
              value={targetMcu}
              onChange={(e) => setTargetMcu(e.target.value)}
            >
              <optgroup label="STMicroelectronics (STM32)">
                <option value="STM32F103xE">STM32F103xE (Cortex-M3 512KB)</option>
                <option value="STM32F103C8">STM32F103C8 Blue-Pill (64KB)</option>
                <option value="STM32F401RE">STM32F401RE Nucleo (Cortex-M4F 512KB)</option>
                <option value="STM32F411CE">STM32F411CE Black-Pill (Cortex-M4F 512KB)</option>
                <option value="STM32F407VG">STM32F407VG Discovery (Cortex-M4F 1MB)</option>
                <option value="STM32H743ZI">STM32H743ZI High-Performance (Cortex-M7 2MB)</option>
                <option value="STM32G071RB">STM32G071RB Low-Power (Cortex-M0+ 128KB)</option>
                <option value="STM32G474RE">STM32G474RE Mixed-Signal (Cortex-M4F 512KB)</option>
              </optgroup>
              <optgroup label="Raspberry Pi Silicon">
                <option value="RP2040">Raspberry Pi RP2040 Pico (Cortex-M0+ 2MB)</option>
                <option value="RP2350">Raspberry Pi RP2350 Pico 2 (Cortex-M33 / RISC-V 4MB)</option>
              </optgroup>
              <optgroup label="Nordic Semiconductor">
                <option value="NRF52840">Nordic nRF52840 BLE/Thread (Cortex-M4F 1MB)</option>
                <option value="NRF52832">Nordic nRF52832 BLE (Cortex-M4F 512KB)</option>
              </optgroup>
              <optgroup label="NXP Semiconductors">
                <option value="LPC1768">NXP LPC1768 (Cortex-M3 512KB)</option>
              </optgroup>
              <optgroup label="Microchip / Atmel">
                <option value="SAMD21G18">Microchip SAMD21 (Cortex-M0+ 256KB)</option>
              </optgroup>
              <optgroup label="Texas Instruments (TI)">
                <option value="MSPM0G3507">TI MSPM0G3507 (Cortex-M0+ 128KB)</option>
              </optgroup>
              <optgroup label="Espressif (ESP32)">
                <option value="ESP32">ESP32 (Xtensa LX6 Dual-Core 4MB)</option>
                <option value="ESP32-S3">ESP32-S3 (Xtensa LX7 AI 8MB)</option>
                <option value="ESP32-C3">ESP32-C3 (RISC-V 32-bit 4MB)</option>
              </optgroup>
              <optgroup label="AVR / 8-bit">
                <option value="ATmega328P">Microchip ATmega328P (AVR 32KB)</option>
              </optgroup>
              <optgroup label="Universal">
                <option value="Generic Cortex-M">Universal ARM Cortex-M Target</option>
              </optgroup>
              {Object.entries(mcuSpecs).some(([, s]) => s?.custom) && (
                <optgroup label="Custom Imported (.pack / .svd)">
                  {Object.entries(mcuSpecs)
                    .filter(([, s]) => s?.custom)
                    .map(([name, s]) => (
                      <option key={name} value={name}>
                        {name} ({s.arch || 'ARM Cortex-M'} {s.flash_kb || 256}KB)
                      </option>
                    ))}
                </optgroup>
              )}
            </select>
          </div>

          <input
            type="file"
            ref={packInputRef}
            accept=".pack,.svd,.xml,.zip"
            style={{ display: 'none' }}
            onChange={handlePackUpload}
          />
          <button
            type="button"
            className="btn ide-btn-sm ide-btn-pack"
            onClick={() => packInputRef.current?.click()}
            disabled={isDebugBusy}
            title={packUploadStatus || "Import CMSIS .pack / .svd for any custom or proprietary MCU"}
          >
            <Package size={14} color="var(--c-sky)" />
            <span>{packUploadStatus ? "Loaded Pack" : "+ Pack/SVD"}</span>
          </button>

          {/* Toolchain Grid Selector */}
          <div className="ide-select-wrapper" title="Multi-Architecture Toolchain Grid (ARM, RISC-V, Xtensa, AVR)">
            <Hammer size={14} color="var(--c-violet)" />
            <select
              className="ide-select"
              value={selectedToolchain}
              onChange={(e) => setSelectedToolchain(e.target.value)}
            >
              <option value="auto">Toolchain: Auto-Select</option>
              {Object.entries(toolchainGrid).map(([archKey, tc]) => (
                <option key={archKey} value={archKey}>
                  {tc.is_installed ? '' : '⚪'} {archKey.toUpperCase()} ({tc.name})
                </option>
              ))}
              {!Object.keys(toolchainGrid).length && (
                <>
                  <option value="arm">ARM (arm-none-eabi-gcc)</option>
                  <option value="riscv">RISC-V (riscv-none-elf-gcc)</option>
                  <option value="xtensa">Xtensa (xtensa-esp32-elf-gcc)</option>
                  <option value="avr">AVR (avr-gcc)</option>
                </>
              )}
            </select>
          </div>

          {/* Optimization Level */}
          <div className="ide-select-wrapper" title="GCC Optimization Level: -O2 is production standard">
            <Sliders size={14} color="var(--text-secondary)" />
            <select
              className="ide-select"
              value={optimization}
              onChange={(e) => setOptimization(e.target.value)}
            >
              <option value="-O2">-O2 (Recommended)</option>
              <option value="-O3">-O3 (Max Speed)</option>
              <option value="-Os">-Os (Min Size)</option>
              <option value="-O0">-O0 (Debug / No Opt)</option>
            </select>
          </div>

          {/* Project Starter Templates */}
          <div className="ide-select-wrapper" title="Starter Templates">
            <Layers size={14} color="var(--text-secondary)" />
            <select
              className="ide-select"
              defaultValue=""
              onChange={(e) => {
                if (e.target.value) handleTemplateSelect(e.target.value);
                e.target.value = "";
              }}
            >
              <option value="" disabled>Load Project Template...</option>
              <optgroup label="ARM Cortex-M (STM32 & RP2040)">
                <option value="c_stm32_multifile">Multi-File Modular HAL (main + telemetry)</option>
                <option value="c_stm32_uart_echo">STM32 C: UART Polling & Telemetry Echo</option>
                <option value="c_stm32_gpio_dma">STM32 C: GPIO Blink & Telemetry Heartbeat</option>
                <option value="c_rp2040_pico">Raspberry Pi RP2040: SIO & UART Telemetry</option>
              </optgroup>
              <optgroup label="RISC-V Silicon">
                <option value="c_ch32v_riscv">WCH CH32V: Bare-Metal RISC-V Blinky & Telemetry</option>
              </optgroup>
              <optgroup label="Xtensa Dual-Core (ESP32)">
                <option value="c_esp32_xtensa">ESP32-S3: Xtensa LX7 Multi-Core Application</option>
              </optgroup>
              <optgroup label="Python Test Benches">
                <option value="python_mcu_test_bench">Python: Real-Time Hardware Test Bench</option>
              </optgroup>
            </select>
          </div>

          {/* Python Runtime Target Selector (visible for .py files or Python mode) */}
          {(language === 'python' || activeFile.endsWith('.py')) && (
            <div className="ide-select-wrapper" title="Execute Python on Host CPython or attached MicroPython COM port (Raw REPL)">
              <TerminalIcon size={14} color="var(--accent-color)" />
              <select
                className="ide-select"
                value={pythonTargetPort}
                onChange={(e) => setPythonTargetPort(e.target.value)}
              >
                <option value="HOST">Host CPython</option>
                {availableComPorts.map(p => (
                  <option key={p} value={p}>MCU MicroPython ({p})</option>
                ))}
              </select>
            </div>
          )}

          {/* Save Button */}
          <button
            className="btn btn-secondary ide-btn-sm"
            onClick={handleSaveActiveFile}
            title="Save Active File (Ctrl+S)"
          >
            <Save size={14} />
            <span>Save</span>
          </button>

          {/* File Import Input */}
          <input
            type="file"
            multiple
            ref={fileInputRef}
            style={{ display: 'none' }}
            accept=".c,.h,.cpp,.py,.txt"
            onChange={handleFileUpload}
          />
          <button
            className="btn btn-secondary ide-btn-sm"
            onClick={() => fileInputRef.current?.click()}
            title="Import local files into IDE"
          >
            <Upload size={14} />
            <span>Import</span>
          </button>

          <button
            className="btn btn-secondary ide-btn-sm"
            onClick={handleExportProject}
            title="Download Active File"
          >
            <Download size={14} />
            <span>Export</span>
          </button>

          {/* AI Panel Toggle */}
          <button
            className={`btn btn-secondary ide-btn-sm ${!aiCollapsed ? 'active-ai-toggle' : ''}`}
            onClick={() => setAiCollapsed(!aiCollapsed)}
            title={aiCollapsed ? "Open AI Error Resolver & Optimizer Panel" : "Collapse AI Panel to maximize editor space"}
          >
            <Sparkles size={14} color={aiCollapsed ? "var(--text-secondary)" : "var(--accent-color)"} />
            <span>{aiCollapsed ? "AI Panel" : "Hide AI"}</span>
          </button>

          {/* Pre-Flight Safety Audit Button */}
          <button
            className="btn btn-secondary ide-btn-sm"
            onClick={handleRunPreflight}
            disabled={isPreflighting}
            title="Run Static Hardware Safety Audit (RCC Clock Gating, SWD Pin Lockout, Baud Math, volatile MMIO)"
          >
            <ShieldCheck size={14} color="var(--c-green)" />
            <span>{isPreflighting ? "Checking..." : "Safety Check"}</span>
          </button>

          {/* Run Python Button when in Python context */}
          {(language === 'python' || activeFile.endsWith('.py')) && (
            <button
              className="btn btn-secondary ide-btn-sm"
              onClick={handleRunPython}
              title="Run Python script on Host CPython or MicroPython Raw REPL"
            >
              <Play size={14} color="var(--c-sky)" />
              <span>Run Python</span>
            </button>
          )}

          {/* Compile Button */}
          <button
            className="btn btn-primary ide-btn-compile"
            onClick={handleCompile}
            disabled={isBuilding}
            title="Cross-compile all C/C++ files and link into firmware.elf/hex (F7 or Ctrl+B)"
          >
            <Hammer size={15} className={isBuilding ? "spin" : ""} />
            <span>{isBuilding ? "Building..." : "Build"}</span>
          </button>

          {/* Dump to MCU Button */}
          <button
            className="btn btn-dump"
            onClick={handleDump}
            disabled={isDumping || isBuilding}
            title="Compile & Flash unified firmware directly into target MCU silicon (Ctrl+D)"
          >
            <Zap size={15} className={isDumping ? "spin" : ""} />
            <span>{isDumping ? "Loading..." : "Load to Board"}</span>
          </button>

          {/* Fullscreen Toggle */}
          <button
            className="btn btn-icon ide-btn-icon"
            onClick={() => setIsFullscreen(!isFullscreen)}
            title={isFullscreen ? "Exit Fullscreen (Esc)" : "Fullscreen Mode"}
          >
            {isFullscreen ? <Minimize2 size={16} /> : <Maximize2 size={16} />}
          </button>
        </div>
      </div>

      {/* ── Multi-File Tab Bar ───────────────────────────────────────────────── */}
      <div className="ide-file-tabs-bar">
        <div className="ide-file-tabs-scroll">
          {Object.keys(files).map((fileName) => {
            const isActive = fileName === activeFile;
            const isDirty = dirtyFiles.has(fileName);
            return (
              <div
                key={fileName}
                className={`ide-file-tab ${isActive ? 'active' : ''}`}
                onClick={() => {
                  setActiveFile(fileName);
                  setHighlightedLine(null);
                }}
              >
                <FileCode size={13} color={isActive ? "var(--accent-color)" : "var(--text-secondary)"} />
                <span className="ide-file-tab-name">{fileName}</span>
                {isDirty && <span className="ide-tab-dirty-dot" title="Unsaved changes">●</span>}
                {Object.keys(files).length > 1 && (
                  <button
                    className="ide-tab-close-btn"
                    onClick={(e) => handleDeleteFile(fileName, e)}
                    title={`Close ${fileName}`}
                  >
                    <X size={12} />
                  </button>
                )}
              </div>
            );
          })}
        </div>

        <div className="ide-file-tabs-actions">
          <button
            className="ide-new-file-btn"
            onClick={() => setShowNewFileModal(true)}
            title="Add New File (e.g., data.c, data.h, sensor.py)"
          >
            <Plus size={14} />
            <span>New File</span>
          </button>
        </div>
      </div>

      {/* ── New File Inline Dialog ───────────────────────────────────────────── */}
      {showNewFileModal && (
        <div className="ide-modal-backdrop" onClick={() => setShowNewFileModal(false)}>
          <div className="ide-modal-card" onClick={(e) => e.stopPropagation()}>
            <div className="ide-modal-header">
              <h4>Create New Project File</h4>
              <button className="ide-modal-close" onClick={() => setShowNewFileModal(false)}>
                <X size={16} />
              </button>
            </div>
            <div className="ide-modal-body">
              <label>Filename (e.g. <code>data.c</code>, <code>board_config.h</code>, <code>script.py</code>):</label>
              <input
                type="text"
                className="ide-input"
                autoFocus
                placeholder="filename.c"
                value={newFileNameInput}
                onChange={(e) => setNewFileNameInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') handleCreateNewFile();
                  if (e.key === 'Escape') setShowNewFileModal(false);
                }}
              />
            </div>
            <div className="ide-modal-footer">
              <button className="btn btn-secondary" onClick={() => setShowNewFileModal(false)}>Cancel</button>
              <button className="btn btn-primary" onClick={handleCreateNewFile}>Create File</button>
            </div>
          </div>
        </div>
      )}

      {/* ── Main IDE Workspace Grid: Editor + AI Inspector ─────────────────── */}
      <div className={`ide-workspace-grid ${aiCollapsed ? 'ai-collapsed' : ''}`}>
        {/* Left: Code Editor Container */}
        <div className="ide-editor-container">
          <div className="ide-editor-scroll-wrapper">
            {/* Line numbers gutter with wheel event listener */}
            <div
              className="ide-line-numbers"
              ref={lineNumbersRef}
              onWheel={handleGutterWheel}
            >
              {Array.from({ length: linesCount }, (_, i) => {
                const lineNum = i + 1;
                const isError = highlightedLine === lineNum;
                return (
                  <div
                    key={lineNum}
                    className={`ide-line-number ${isError ? 'line-error-marker' : ''}`}
                    title={isError ? `Compiler diagnostic at line ${lineNum}` : undefined}
                  >
                    {isError ? "▶" : lineNum}
                  </div>
                );
              })}
            </div>

            {/* Code Textarea with native smooth scrolling & custom scrollbars */}
            <textarea
              ref={textareaRef}
              className="ide-code-textarea"
              value={currentCode}
              onChange={(e) => handleCodeChange(e.target.value)}
              onScroll={handleScroll}
              onKeyDown={handleKeyDown}
              spellCheck="false"
              autoCapitalize="off"
              autoComplete="off"
            />
          </div>

          {/* Quick Language / Status Bar */}
          <div className="ide-editor-statusbar">
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
              <span className="ide-status-item">
                <FileText size={12} /> {activeFile} ({linesCount} lines)
              </span>
              <span className="ide-status-item">
                Target: <strong>{targetMcu}</strong>
              </span>
              <span className="ide-status-item">
                Opt: <strong>{optimization}</strong>
              </span>
              {dirtyFiles.has(activeFile) ? (
                <span className="ide-status-item" style={{ color: 'var(--c-amber)' }}>
                  ● Unsaved edits (auto-saves or Ctrl+S)
                </span>
              ) : (
                <span className="ide-status-item" style={{ color: 'var(--c-green)' }}>
                  Clean / Saved
                </span>
              )}
            </div>

            <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
              <span className="ide-hotkey-hint">Ctrl+S: Save</span>
              <span className="ide-hotkey-hint">Ctrl+B: Compile</span>
              <span className="ide-hotkey-hint">Ctrl+D: Dump</span>
            </div>
          </div>
        </div>

        {/* Right: AI Intelligence Panel (Collapsible) ─────────────────────────── */}
        {!aiCollapsed && (
          <div className="ide-ai-panel">
            <div className="ide-ai-tabs">
              <button
                className={`ide-ai-tab ${aiTab === 'resolver' ? 'active' : ''}`}
                onClick={() => setAiTab('resolver')}
              >
                <Sparkles size={14} />
                <span>AI Fix</span>
              </button>
              <button
                className={`ide-ai-tab ${aiTab === 'optimizer' ? 'active' : ''}`}
                onClick={() => setAiTab('optimizer')}
              >
                <Zap size={14} />
                <span>AI Improve</span>
              </button>
            </div>

            <div className="ide-ai-content">
              {aiTab === 'resolver' ? (
                <div className="ide-ai-resolver">
                  <div className="ide-ai-desc">
                    Inspects active file <strong>{activeFile}</strong> in the context of the entire project for syntax errors, missing semicolons, hardware register faults, and ISR race conditions.
                  </div>

                  <button
                    className="btn btn-primary ide-ai-action-btn"
                    onClick={() => handleAIAnalyze()}
                    disabled={isAiLoading}
                  >
                    <Sparkles size={15} className={isAiLoading ? "spin" : ""} />
                    <span>{isAiLoading ? "Checking..." : `Fix ${activeFile}`}</span>
                  </button>

                  {aiSummary && (
                    <div className="ide-ai-summary-box">
                      <strong>Diagnosis:</strong> {aiSummary}
                    </div>
                  )}

                  {aiIssues.length > 0 && (
                    <div className="ide-ai-issues-list">
                      {aiIssues.map((issue, idx) => (
                        <div key={idx} className={`ide-ai-issue-card severity-${issue.severity || 'warning'}`}>
                          <div className="ide-ai-issue-title" style={{ flexWrap: 'wrap', gap: '0.35rem' }}>
                            <AlertTriangle size={14} />
                            {issue.error_id && (
                              <span style={{ fontSize: '0.68rem', padding: '0.1rem 0.35rem', borderRadius: '4px', background: 'rgba(99,102,241,0.2)', color: '#a5b4fc', fontFamily: 'monospace' }}>
                                {issue.error_id}
                              </span>
                            )}
                            <span>{issue.title}</span>
                            {issue.line && <span className="ide-issue-line">Line {issue.line}</span>}
                          </div>
                          {(issue.error_stage || issue.classification || issue.category) && (
                            <div style={{ fontSize: '0.7rem', color: 'var(--ink-3)', marginBottom: '0.25rem' }}>
                              {[issue.category, issue.error_stage ? `Stage: ${issue.error_stage}` : null, issue.classification].filter(Boolean).join(' • ')}
                            </div>
                          )}
                          <div className="ide-ai-issue-desc">{issue.description}</div>
                          <div className="ide-ai-issue-fix">
                            <strong>Fix:</strong> {issue.fix}
                          </div>
                        </div>
                      ))}
                    </div>
                  )}

                  {aiFixedCode && aiFixedCode.trim() !== (files[activeFile] || "").trim() && (
                    <div className="ide-ai-patch-box">
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                        <span className="ide-patch-title">Corrected Code Ready to Apply:</span>
                        <button className="btn btn-primary ide-btn-sm" onClick={handleApplyAIFix}>
                          Apply 1-Click Patch
                        </button>
                      </div>
                      <pre className="ide-patch-preview">
                        {aiFixedCode.substring(0, 300)}...
                      </pre>
                    </div>
                  )}
                </div>
              ) : (
                <div className="ide-ai-optimizer">
                  <div className="ide-ai-desc">
                    Applies hardware-level optimizations for target silicon: throughput acceleration, Flash section inlining, low-power sleep modes, and DMA circular buffering.
                  </div>

                  <div className="ide-goal-selector">
                    <label>Optimization Target:</label>
                    <select
                      className="ide-select"
                      value={optGoal}
                      onChange={(e) => setOptGoal(e.target.value)}
                    >
                      <option value="speed">Max Execution Speed (+Throughput)</option>
                      <option value="size">Minimum Flash/RAM Footprint (-Size)</option>
                      <option value="power">Low Power / Battery Conservation</option>
                      <option value="dma">Direct Memory Access (Zero CPU Overhead)</option>
                    </select>
                  </div>

                  <button
                    className="btn btn-primary ide-ai-action-btn"
                    onClick={handleAIOptimize}
                    disabled={isAiLoading}
                  >
                    <Zap size={15} className={isAiLoading ? "spin" : ""} />
                    <span>{isAiLoading ? "Optimizing..." : `Optimize ${activeFile}`}</span>
                  </button>

                  {optGain && (
                    <div className="ide-ai-summary-box">
                      <strong>Projected Gain:</strong> {optGain}
                    </div>
                  )}

                  {optImprovements.length > 0 && (
                    <div className="ide-ai-issues-list">
                      {optImprovements.map((imp, idx) => (
                        <div key={idx} className="ide-ai-issue-card severity-info">
                          <div className="ide-ai-issue-title">
                            <CheckCircle2 size={14} color="var(--c-green)" />
                            <span>{imp.technique}</span>
                            <span className="ide-issue-gain">{imp.impact}</span>
                          </div>
                          <div className="ide-ai-issue-desc">{imp.explanation}</div>
                        </div>
                      ))}
                    </div>
                  )}

                  {aiOptimizedCode && (
                    <div className="ide-ai-patch-box">
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                        <span className="ide-patch-title">Optimized Code Ready:</span>
                        <button className="btn btn-primary ide-btn-sm" onClick={handleApplyAIOptimization}>
                          Apply & Compile
                        </button>
                      </div>
                      <pre className="ide-patch-preview">
                        {aiOptimizedCode.substring(0, 300)}...
                      </pre>
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        )}
      </div>

      {/* ── Bottom Console & Diagnostics Dock ────────────────────────────────── */}
      <div className={`ide-bottom-dock ${bottomTab !== 'compiler' && bottomTab !== 'flasher' ? 'expanded-dock' : ''}`}>
        <div className="ide-dock-tabs">
          <button
            className={`ide-dock-tab ${bottomTab === 'compiler' ? 'active' : ''}`}
            onClick={() => setBottomTab('compiler')}
          >
            <TerminalIcon size={14} />
            <span>Build Output</span>
            {diagnosticsList.length > 0 && (
              <span className="ide-tab-badge error">{diagnosticsList.length}</span>
            )}
          </button>
          <button
            className={`ide-dock-tab ${bottomTab === 'flasher' ? 'active' : ''}`}
            onClick={() => setBottomTab('flasher')}
          >
            <Zap size={14} />
            <span>Load Log</span>
          </button>
          <button
            className={`ide-dock-tab ${bottomTab === 'memory' ? 'active' : ''}`}
            onClick={() => setBottomTab('memory')}
          >
            <HardDrive size={14} />
            <span>Memory Use</span>
          </button>
          <button
            className={`ide-dock-tab ${bottomTab === 'debug' ? 'active' : ''}`}
            onClick={() => {
              setBottomTab('debug');
              if (!debugStatus) refreshDebugState(selectedPeripheral);
            }}
          >
            <Bug size={14} />
            <span>Debugger</span>
          </button>
          <button
            className={`ide-dock-tab ${bottomTab === 'waveform' ? 'active' : ''}`}
            onClick={() => setBottomTab('waveform')}
          >
            <Activity size={14} />
            <span>Live Graph</span>
          </button>
        </div>

        <div className="ide-dock-content">
          {bottomTab === 'compiler' && (
            <div className="ide-console-view">
              {/* Pre-Flight Safety Audit Results */}
              {preflightReport && Array.isArray(preflightReport.checks) && preflightReport.checks.length > 0 && (
                <div className={`ide-preflight-banner ${preflightReport.critical > 0 ? 'has-critical' : ''}`}>
                  <div className="ide-diagnostics-header">
                    <ShieldCheck size={15} color={preflightReport.critical > 0 ? "var(--c-amber)" : "var(--c-green)"} />
                    <strong>
                      Pre-Flight Safety Audit ({preflightReport.target_mcu} @ {preflightReport.clock_assumed_mhz || '?'} MHz) —
                      {' '}{preflightReport.critical || 0} Critical, {preflightReport.warnings || 0} Warning(s)
                    </strong>
                  </div>
                  <div className="ide-diagnostics-list">
                    {preflightReport.checks.map((chk, idx) => (
                      <button
                        key={idx}
                        className={`ide-preflight-chip severity-${chk.severity || 'info'}`}
                        onClick={() => handleJumpToDiagnostic({ file: chk.file, line: chk.line || 1 })}
                        title={`Click to jump to ${chk.file}:${chk.line || 1}`}
                      >
                        <span className="chip-file">[{String(chk.severity || 'info').toUpperCase()}] {chk.rule} ({chk.file}:{chk.line})</span>
                        <span className="chip-msg">{chk.message}</span>
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {/* Interactive Diagnostic Badges */}
              {diagnosticsList.length > 0 && (
                <div className="ide-diagnostics-banner">
                  <div className="ide-diagnostics-header" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.5rem' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
                      <AlertCircle size={15} color="var(--c-red)" />
                      <strong>Detected {diagnosticsList.length} Compiler Error(s) — Click any error to jump to line:</strong>
                    </div>
                    <button
                      className="btn btn-primary ide-btn-sm"
                      onClick={() => { setAiCollapsed(false); handleAIAnalyze(); }}
                      disabled={isAiLoading}
                      title="Open AI Error Resolver and automatically diagnose & repair compiler errors"
                    >
                      <Sparkles size={13} className={isAiLoading ? "spin" : ""} />
                      <span>{isAiLoading ? "Fixing..." : "Auto-Fix with AI Agent"}</span>
                    </button>
                  </div>
                  <div className="ide-diagnostics-list">
                    {diagnosticsList.map((d, i) => (
                      <button
                        key={i}
                        className="ide-diagnostic-chip"
                        onClick={() => handleJumpToDiagnostic(d)}
                        title={`Click to open ${d.file} at line ${d.line}`}
                      >
                        <span className="chip-file">{d.file}:{d.line}:{d.column}</span>
                        <span className="chip-msg">{d.message}</span>
                      </button>
                    ))}
                  </div>
                </div>
              )}
              <pre className="ide-terminal-text">{consoleOutput}</pre>
            </div>
          )}

          {bottomTab === 'flasher' && (
            <div className="ide-console-view">
              <pre className="ide-terminal-text">{consoleOutput}</pre>
            </div>
          )}

          {bottomTab === 'memory' && (
            <div className="ide-memory-view">
              {memoryStats ? (
                <>
                  <div className="ide-memory-grid">
                    <div className="ide-mem-card">
                      <div className="ide-mem-label">Flash Memory Usage</div>
                      <div className="ide-mem-value">
                        {(memoryStats.flash_used / 1024).toFixed(2)} KB / {(memoryStats.flash_total / 1024).toFixed(0)} KB
                      </div>
                      <div className="ide-progress-bar">
                        <div
                          className="ide-progress-fill"
                          style={{ width: `${Math.min(100, memoryStats.flash_pct || 0)}%` }}
                        />
                      </div>
                      <div className="ide-mem-sub">
                        {memoryStats.flash_pct}% of total Flash ({memoryStats.measurement_source || 'ELF size'})
                      </div>
                    </div>

                    <div className="ide-mem-card">
                      <div className="ide-mem-label">SRAM Memory Usage</div>
                      <div className="ide-mem-value">
                        {(memoryStats.ram_used / 1024).toFixed(2)} KB / {(memoryStats.ram_total / 1024).toFixed(0)} KB
                      </div>
                      <div className="ide-progress-bar">
                        <div
                          className="ide-progress-fill ram"
                          style={{ width: `${Math.min(100, memoryStats.ram_pct || 0)}%` }}
                        />
                      </div>
                      <div className="ide-mem-sub">{memoryStats.ram_pct}% of total SRAM</div>
                    </div>

                    <div className="ide-mem-card">
                      <div className="ide-mem-label">ELF Section Breakdown (Bytes)</div>
                      <div className="ide-mem-artifact">.text: {memoryStats.text_bytes ?? 0} B | .rodata: {memoryStats.rodata_bytes ?? 0} B</div>
                      <div className="ide-mem-artifact">.isr_vector: {memoryStats.vector_bytes ?? 0} B</div>
                      <div className="ide-mem-artifact">.data: {memoryStats.data_bytes ?? 0} B | .bss: {memoryStats.bss_bytes ?? 0} B</div>
                    </div>

                    <div className="ide-mem-card">
                      <div className="ide-mem-label">Generated Artifacts</div>
                      <div className="ide-mem-artifact">ELF: {buildArtifacts.elfPath || "None"}</div>
                      <div className="ide-mem-artifact">HEX: {buildArtifacts.hexPath || "None"}</div>
                      <div className="ide-mem-artifact">BIN: {buildArtifacts.binPath || "None"}</div>
                    </div>

                    <div className="ide-mem-card">
                      <div className="ide-mem-label">Worst-Case Call Frame (-fstack-usage)</div>
                      <div className="ide-mem-value">{memoryStats.max_stack_bytes ?? 0} Bytes</div>
                      <div className="ide-mem-sub">
                        {Array.isArray(memoryStats.stack_usage)
                          ? `${memoryStats.stack_usage.length} function stack frame(s) measured by GCC`
                          : 'Compile with GCC -fstack-usage to inspect per-function stack bytes'}
                      </div>
                    </div>
                  </div>

                  {Array.isArray(memoryStats.stack_usage) && memoryStats.stack_usage.length > 0 && (
                    <div className="ide-symbol-section">
                      <div className="ide-mem-label" style={{ marginBottom: '0.4rem' }}>
                        Per-Function Stack Usage (gcc -fstack-usage .su — click any row to open source line)
                      </div>
                      <table className="ide-symbol-table">
                        <thead>
                          <tr>
                            <th>Function</th>
                            <th>Source Location</th>
                            <th>Stack Bytes</th>
                            <th>Qualifier</th>
                          </tr>
                        </thead>
                        <tbody>
                          {memoryStats.stack_usage.map((su, idx) => (
                            <tr
                              key={idx}
                              style={{ cursor: 'pointer' }}
                              onClick={() => jumpToResolvedLocation(`${su.file}:${su.line}`)}
                              title={`Jump to ${su.file}:${su.line}`}
                            >
                              <td className="mono">{su.function}</td>
                              <td className="mono">{su.file}:{su.line}</td>
                              <td className="mono">{su.bytes} B</td>
                              <td className="mono">{su.qualifier}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}

                  {Array.isArray(memoryStats.top_symbols) && memoryStats.top_symbols.length > 0 && (
                    <div className="ide-symbol-section">
                      <div className="ide-mem-label" style={{ marginBottom: '0.4rem' }}>
                        Largest ELF Symbols (arm-none-eabi-nm --size-sort)
                      </div>
                      <table className="ide-symbol-table">
                        <thead>
                          <tr>
                            <th>Symbol</th>
                            <th>Address</th>
                            <th>Type</th>
                            <th>Size (Bytes)</th>
                          </tr>
                        </thead>
                        <tbody>
                          {memoryStats.top_symbols.map((sym, idx) => (
                            <tr key={idx}>
                              <td className="mono">{sym.name}</td>
                              <td className="mono">{sym.address}</td>
                              <td className="mono">{sym.type}</td>
                              <td className="mono">{sym.size} B</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </>
              ) : (
                <div style={{ color: 'var(--text-secondary)', padding: '1rem' }}>
                  No compilation stats available. Press "Build" to see how much memory the code uses.
                </div>
              )}
            </div>
          )}

          {bottomTab === 'debug' && (
            <div className="ide-debug-layout">
              {/* Probe & Control Toolbar */}
              <div className="ide-debug-toolbar">
                <div className="ide-debug-status-pill">
                  <span className={`live-dot ${debugStatus?.target_connected ? '' : 'offline'}`} />
                  <span>
                    {debugStatus?.target_connected
                      ? `${debugStatus.probe?.name || 'SWD Probe'} | IDCODE ${debugStatus.idcode || 'N/A'} | ${debugStatus.halted ? 'HALTED' : 'RUNNING'} ${debugStatus.pc ? `@ ${debugStatus.pc}` : ''}`
                      : 'No Live SWD Target Attached'}
                  </span>
                  {debugStatus?.custom_svd && (
                    <span className="ide-svd-badge">SVD: {debugStatus.custom_svd}</span>
                  )}
                </div>

                <div className="ide-debug-actions">
                  <button className="btn btn-secondary ide-btn-sm" onClick={() => refreshDebugState(selectedPeripheral)} disabled={isDebugBusy}>
                    <RefreshCw size={13} className={isDebugBusy ? "spin" : ""} /> Refresh
                  </button>
                  <button className="btn btn-secondary ide-btn-sm" onClick={() => handleDebugControl('halt')} disabled={isDebugBusy}>
                    <Pause size={13} /> Halt
                  </button>
                  <button className="btn btn-secondary ide-btn-sm" onClick={() => handleDebugControl('resume')} disabled={isDebugBusy}>
                    <Play size={13} /> Resume
                  </button>
                  <button className="btn btn-secondary ide-btn-sm" onClick={() => handleDebugControl('step')} disabled={isDebugBusy}>
                    <StepForward size={13} /> Step
                  </button>
                  <button className="btn btn-secondary ide-btn-sm" onClick={() => handleDebugControl('reset_halt')} disabled={isDebugBusy}>
                    <RotateCcw size={13} /> Reset & Halt
                  </button>
                  <button className="btn btn-secondary ide-btn-sm" onClick={handleInspectFault} disabled={isDebugBusy} title="Inspect CFSR/HFSR/BFAR + Stack Frame + ELF addr2line">
                    <AlertTriangle size={13} color="var(--c-amber)" /> Decode Fault (addr2line)
                  </button>
                  <input
                    type="file"
                    ref={svdInputRef}
                    accept=".svd,.xml"
                    style={{ display: 'none' }}
                    onChange={handleSVDUpload}
                  />
                  <button className="btn btn-secondary ide-btn-sm" onClick={() => svdInputRef.current?.click()} disabled={isDebugBusy}>
                    <Upload size={13} /> Load CMSIS .SVD
                  </button>
                </div>
              </div>

              {debugError && (
                <div className="ide-debug-error">{debugError}</div>
              )}

              {/* HardFault / Stack Frame / addr2line Decoder Results */}
              {faultReport && (
                <div className={faultReport.fault_detected ? "ide-fault-banner" : "ide-debug-card"}>
                  <div className="ide-debug-card-title" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.4rem' }}>
                    <span style={{ color: faultReport.fault_detected ? 'var(--c-red)' : undefined }}>
                      {faultReport.fault_detected ? 'AUTOMATIC HARDFAULT CRASH DETECTED' : 'Cortex-M Fault Registers — Healthy (No Active Fault)'}
                      {' '}(CFSR: {faultReport.cfsr || 'N/A'}, HFSR: {faultReport.hfsr || 'N/A'}, VECTACTIVE: {faultReport.vectactive ?? 0})
                    </span>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', flexWrap: 'wrap' }}>
                      {faultReport.fault_location && (
                        <button
                          className="ide-diagnostic-chip"
                          onClick={() => jumpToResolvedLocation(faultReport.fault_location)}
                          title="Jump editor directly to faulting instruction line"
                        >
                          <AlertTriangle size={12} /> Jump to Fault Line: {faultReport.fault_location}
                        </button>
                      )}
                      {faultReport.fault_detected && (
                        <button
                          className="btn btn-primary ide-btn-sm"
                          onClick={() => {
                            const faultContext = [
                              `Cortex-M Hardware Fault Detected: ${faultReport.fault_summary || 'HardFault'}`,
                              `CFSR=${faultReport.cfsr || 'N/A'}, HFSR=${faultReport.hfsr || 'N/A'}, VECTACTIVE=${faultReport.vectactive ?? 0}`,
                              faultReport.mmfar ? `MMFAR=${faultReport.mmfar}` : '',
                              faultReport.bfar ? `BFAR=${faultReport.bfar}` : '',
                              faultReport.fault_location ? `Fault Location: ${faultReport.fault_location}` : '',
                              Array.isArray(faultReport.fault_flags) && faultReport.fault_flags.length > 0
                                ? `Flags: ${faultReport.fault_flags.join(', ')}`
                                : '',
                            ].filter(Boolean).join('\n');
                            setAiCollapsed(false);
                            handleAIAnalyze(faultContext);
                          }}
                          disabled={isAiLoading}
                          title="Send hardware fault register diagnosis to AI Error Resolver"
                        >
                          <Sparkles size={12} /> Diagnose & Fix Fault with AI
                        </button>
                      )}
                    </div>
                  </div>
                  {faultReport.fault_summary && (
                    <div className="ide-mem-sub" style={{ color: faultReport.fault_detected ? '#fecaca' : 'var(--ink-3)', marginBottom: '0.35rem' }}>
                      {faultReport.fault_summary}
                      {faultReport.mmfar ? ` | MMFAR=${faultReport.mmfar}` : ''}
                      {faultReport.bfar ? ` | BFAR=${faultReport.bfar}` : ''}
                    </div>
                  )}
                  {Array.isArray(faultReport.fault_flags) && faultReport.fault_flags.length > 0 && (
                    <div className="ide-diagnostics-list" style={{ marginBottom: '0.4rem' }}>
                      {faultReport.fault_flags.map((fl, i) => (
                        <span key={i} className="ide-diagnostic-chip">{fl}</span>
                      ))}
                    </div>
                  )}
                  {faultReport.resolved_locations && Object.keys(faultReport.resolved_locations).length > 0 && (
                    <div className="ide-diagnostics-list">
                      {Object.entries(faultReport.resolved_locations).map(([addr, loc]) => (
                        <button
                          key={addr}
                          className="ide-preflight-chip severity-info"
                          onClick={() => jumpToResolvedLocation(loc)}
                          title="Click to open source file at line"
                        >
                          <span className="chip-file">{addr}</span>
                          <span className="chip-msg">{loc}</span>
                        </button>
                      ))}
                    </div>
                  )}
                  {faultReport.stacked_frame && Object.keys(faultReport.stacked_frame).length > 0 && (
                    <div className="ide-mem-artifact" style={{ marginTop: '0.35rem' }}>
                      Exception Stack Frame: {Object.entries(faultReport.stacked_frame).map(([k, v]) => `${k}=${v}`).join(' | ')}
                    </div>
                  )}
                </div>
              )}

              {/* Core + Peripheral Register Grid + RTT / SRAM */}
              <div className="ide-debug-panels-grid">
                <div className="ide-debug-card">
                  <div className="ide-debug-card-title">Cortex-M Core & SCB Registers</div>
                  {debugRegisters?.core_registers ? (
                    <div className="ide-reg-mini-grid">
                      {Object.entries(debugRegisters.core_registers).map(([reg, val]) => (
                        <div key={reg} className="ide-reg-cell">
                          <span className="reg-name">{reg}</span>
                          <span className="reg-val">{val}</span>
                        </div>
                      ))}
                      {debugRegisters.scb_registers && Object.entries(debugRegisters.scb_registers).map(([reg, val]) => (
                        <div key={reg} className="ide-reg-cell scb">
                          <span className="reg-name">{reg}</span>
                          <span className="reg-val">{val}</span>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <div className="ide-mem-sub">Click "Refresh" with an attached SWD probe to read live CPU core registers.</div>
                  )}
                </div>

                <div className="ide-debug-card">
                  <div className="ide-debug-card-title" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <span>Peripheral MMIO / SVD Registers</span>
                    <select
                      className="ide-select"
                      value={selectedPeripheral}
                      onChange={(e) => {
                        setExpandedRegIdx(null);
                        setSelectedPeripheral(e.target.value);
                        refreshDebugState(e.target.value);
                      }}
                    >
                      {(debugRegisters?.available_peripherals || debugStatus?.available_peripherals || ['RCC', 'GPIOA', 'GPIOC', 'USART2', 'SPI1', 'I2C1']).map(p => (
                        <option key={p} value={p}>{p}</option>
                      ))}
                    </select>
                  </div>

                  {/* Live 32-bit MMIO Register Write Bar */}
                  <form onSubmit={handleWriteRegister} style={{ display: 'flex', gap: '0.35rem', marginBottom: '0.45rem', flexWrap: 'wrap', alignItems: 'center' }}>
                    <input
                      type="text"
                      className="ide-input"
                      style={{ width: '115px', padding: '0.2rem 0.4rem', fontSize: '0.72rem' }}
                      placeholder="Addr 0x400..."
                      value={regWriteAddr}
                      onChange={(e) => setRegWriteAddr(e.target.value)}
                    />
                    <input
                      type="text"
                      className="ide-input"
                      style={{ width: '115px', padding: '0.2rem 0.4rem', fontSize: '0.72rem' }}
                      placeholder="Val 0x0000..."
                      value={regWriteVal}
                      onChange={(e) => setRegWriteVal(e.target.value)}
                    />
                    <label style={{ display: 'inline-flex', alignItems: 'center', gap: '0.2rem', fontSize: '0.68rem', color: 'var(--ink-3)' }}>
                      <input type="checkbox" checked={regVerifyReadback} onChange={(e) => setRegVerifyReadback(e.target.checked)} />
                      Verify
                    </label>
                    <button type="submit" className="btn btn-secondary ide-btn-sm" disabled={isDebugBusy || !regWriteAddr || !regWriteVal}>
                      Write MMIO
                    </button>
                  </form>

                  {regWriteResult && (
                    <div className="ide-mem-sub" style={{ marginBottom: '0.35rem', color: regWriteResult.verified ? 'var(--c-green)' : 'var(--c-amber)' }}>
                      {regWriteResult.address}: {regWriteResult.previous_value} → {regWriteResult.readback_value} ({regWriteResult.verified ? 'Readback Verified' : 'Readback Mismatch'})
                    </div>
                  )}

                  {debugRegisters?.peripherals && debugRegisters.peripherals[selectedPeripheral] ? (
                    <table className="ide-symbol-table">
                      <thead>
                        <tr><th>Register</th><th>Addr</th><th>Hex / Bitfields</th><th></th></tr>
                      </thead>
                      <tbody>
                        {debugRegisters.peripherals[selectedPeripheral].map((r, i) => {
                          const hasFields = Array.isArray(r.field_details) && r.field_details.length > 0;
                          const isExpanded = expandedRegIdx === i;
                          return (
                            <React.Fragment key={i}>
                              <tr
                                title={r.binary ? `Binary: ${r.binary} (${r.access || 'read-write'})` : (r.error || '')}
                                style={{ cursor: hasFields ? 'pointer' : 'default' }}
                                onClick={() => hasFields && setExpandedRegIdx(isExpanded ? null : i)}
                              >
                                <td className="mono">
                                  {r.name}
                                  {r.access && <span style={{ fontSize: '0.62rem', color: 'var(--ink-3)', marginLeft: '0.3rem' }}>({r.access})</span>}
                                </td>
                                <td className="mono">{r.address}</td>
                                <td className="mono">
                                  {r.value || r.error || '-'}
                                  {hasFields && (
                                    <span style={{ fontSize: '0.64rem', color: 'var(--c-sky)', marginLeft: '0.35rem' }}>
                                      [{r.field_details.length} fields {isExpanded ? '▾' : '▸'}]
                                    </span>
                                  )}
                                </td>
                                <td>
                                  <button
                                    type="button"
                                    className="btn btn-secondary ide-btn-sm"
                                    style={{ padding: '0.1rem 0.35rem', fontSize: '0.65rem' }}
                                    title={`Edit ${r.name} (${r.address})`}
                                    onClick={(e) => {
                                      e.stopPropagation();
                                      setRegWriteAddr(r.address || '');
                                      setRegWriteVal(r.value || '0x00000000');
                                    }}
                                  >
                                    <Edit3 size={10} />
                                  </button>
                                </td>
                              </tr>
                              {hasFields && isExpanded && (
                                <tr>
                                  <td colSpan={4} style={{ background: 'var(--surface-sunk)' }}>
                                    <div className="ide-field-chip-list">
                                      {r.field_details.map((f, fi) => (
                                        <span
                                          key={fi}
                                          className={`ide-field-badge ${f.enum_name ? 'enum' : ''}`}
                                          title={f.description || `${f.name} [${f.bit_offset + f.bit_width - 1}:${f.bit_offset}]`}
                                        >
                                          {f.name}[{f.bit_offset + f.bit_width - 1}:{f.bit_offset}]={f.value}
                                          {f.enum_name ? ` (${f.enum_name})` : ''}
                                        </span>
                                      ))}
                                    </div>
                                  </td>
                                </tr>
                              )}
                            </React.Fragment>
                          );
                        })}
                      </tbody>
                    </table>
                  ) : (
                    <div className="ide-mem-sub">Select a peripheral and click "Refresh" to read live MMIO registers over SWD.</div>
                  )}
                </div>

                <div className="ide-debug-card">
                  <div className="ide-debug-card-title" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <span>SEGGER RTT (Up+Down) & SRAM</span>
                    <div style={{ display: 'flex', gap: '0.35rem', alignItems: 'center' }}>
                      <button className="btn btn-secondary ide-btn-sm" onClick={handleReadRTT} disabled={isDebugBusy}>Read RTT</button>
                      <button className="btn btn-secondary ide-btn-sm" onClick={() => setRttText("")}>Clear</button>
                    </div>
                  </div>
                  <form onSubmit={handleSendRTT} style={{ display: 'flex', gap: '0.35rem', marginBottom: '0.4rem' }}>
                    <input
                      type="text"
                      className="ide-input"
                      style={{ flex: 1, padding: '0.2rem 0.45rem', fontSize: '0.75rem' }}
                      value={rttCmdInput}
                      onChange={(e) => setRttCmdInput(e.target.value)}
                      placeholder="Send RTT DownBuffer cmd (e.g. CMD:PING)"
                    />
                    <button type="submit" className="btn btn-secondary ide-btn-sm" disabled={isDebugBusy || !rttCmdInput}>
                      <Send size={11} /> Send RTT
                    </button>
                  </form>
                  <div style={{ display: 'flex', gap: '0.35rem', marginBottom: '0.4rem' }}>
                    <input
                      type="text"
                      className="ide-input"
                      style={{ flex: 1, padding: '0.2rem 0.45rem', fontSize: '0.75rem' }}
                      value={memoryAddr}
                      onChange={(e) => setMemoryAddr(e.target.value)}
                      placeholder="0x20000000"
                    />
                    <button className="btn btn-secondary ide-btn-sm" onClick={handleReadMemory} disabled={isDebugBusy}>Read SRAM (16W)</button>
                  </div>
                  {rttStatusMsg && <div className="ide-mem-sub" style={{ marginBottom: '0.3rem' }}>{rttStatusMsg}</div>}
                  {rttText && <pre className="ide-terminal-text" style={{ maxHeight: '100px', overflowY: 'auto' }}>{rttText}</pre>}
                  {memoryDump?.words && (
                    <div className="ide-reg-mini-grid" style={{ marginTop: '0.35rem' }}>
                      {memoryDump.words.map((w, idx) => (
                        <div key={idx} className="ide-reg-cell">
                          <span className="reg-name">{w.addr}</span>
                          <span className="reg-val">{w.hex}</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                <div className="ide-debug-card">
                  <div className="ide-debug-card-title" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <span>CoreSight SWO / ITM Trace</span>
                    <div style={{ display: 'flex', gap: '0.35rem' }}>
                      <button className="btn btn-secondary ide-btn-sm" onClick={() => handleCheckSWO(false)} disabled={isDebugBusy}>Inspect</button>
                      <button className="btn btn-secondary ide-btn-sm" onClick={() => handleCheckSWO(true)} disabled={isDebugBusy}>Enable ITM</button>
                    </div>
                  </div>
                  {swoReport ? (
                    <>
                      <div className="ide-reg-mini-grid" style={{ marginBottom: '0.35rem' }}>
                        <div className="ide-reg-cell">
                          <span className="reg-name">TRCENA / ITM</span>
                          <span className="reg-val">{swoReport.trcena ? 'ON' : 'OFF'} / {swoReport.itm_enabled ? 'ON' : 'OFF'}</span>
                        </div>
                        <div className="ide-reg-cell">
                          <span className="reg-name">Probe SWO</span>
                          <span className="reg-val">{swoReport.probe_swo_stream_supported ? 'Yes' : '2-Wire SWD'}</span>
                        </div>
                        {swoReport.registers && Object.entries(swoReport.registers).map(([k, v]) => (
                          <div key={k} className="ide-reg-cell">
                            <span className="reg-name">{k}</span>
                            <span className="reg-val">{v}</span>
                          </div>
                        ))}
                      </div>
                      {swoReport.note && <div className="ide-mem-sub">{swoReport.note}</div>}
                    </>
                  ) : (
                    <div className="ide-mem-sub">Click "Inspect" or "Enable ITM" to query CoreSight DEMCR/TPIU/ITM trace registers over SWD.</div>
                  )}
                </div>
              </div>
            </div>
          )}

          {bottomTab === 'waveform' && (() => {
            const ANALOG_SERIES = [
              { key: 'voltage_mv', name: 'Voltage (mV)', color: 'var(--c-amber)' },
              { key: 'adc_raw', name: 'ADC Raw', color: 'var(--c-teal)' },
              { key: 'dac_mv', name: 'DAC (mV)', color: 'var(--c-rose)' },
              { key: 'freq_hz', name: 'Freq (Hz)', color: '#a3e635' },
              { key: 'duty_pct', name: 'Duty (%)', color: '#fb923c' },
              { key: 'temp_c', name: 'Temp (C)', color: 'var(--c-red)' },
              { key: 'elapsed_us', name: 'Elapsed (us)', color: 'var(--c-violet)' }
            ];
            const presentAnalogKeys = ANALOG_SERIES.filter(s =>
              waveformSamples.some(row => row && row[s.key] !== undefined && row[s.key] !== null)
            );

            const rawSamples = Array.isArray(logicCapture?.samples) ? logicCapture.samples : [];
            const allChannels = Array.isArray(logicCapture?.channels) ? logicCapture.channels : [];
            const togglingChannels = allChannels.filter(ch => {
              const vals = rawSamples.map(s => s[ch.key]);
              return vals.length > 1 && vals.some(v => v !== vals[0]);
            });
            const activeChannels = (togglingChannels.length > 0 ? togglingChannels : allChannels).slice(0, 8);
            const CHANNEL_COLORS = ['var(--c-sky)', 'var(--c-green)', 'var(--c-amber)', 'var(--c-violet)', 'var(--c-rose)', 'var(--c-teal)', '#f97316', 'var(--c-amber)'];
            const logicChartData = rawSamples.map((s) => {
              const pt = {
                t_us: s.t_us,
                idx: s.idx,
                primary_hex: s.primary_val !== undefined ? `0x${Number(s.primary_val).toString(16).toUpperCase().padStart(8, '0')}` : ''
              };
              activeChannels.forEach((ch, laneIdx) => {
                const bit = s[ch.key] ? 1 : 0;
                pt[ch.key] = (activeChannels.length - 1 - laneIdx) * 2 + bit * 0.8 + 0.1;
                pt[`_raw_${ch.key}`] = bit;
              });
              return pt;
            });

            return (
              <div className="ide-waveform-wrap">
                {/* 1. Real-Time Agent & Analog Signal Telemetry Plotter */}
                <div className="ide-debug-toolbar">
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
                    <span className="ide-mem-label">Telemetry Agent Source:</span>
                    <select
                      className="ide-select"
                      value={waveformSlug}
                      onChange={(e) => setWaveformSlug(e.target.value)}
                    >
                      {agentsList.map(a => (
                        <option key={a.slug} value={a.slug}>{a.name} ({a.port})</option>
                      ))}
                    </select>
                    <button
                      className="btn btn-secondary ide-btn-sm"
                      onClick={() => fetchWaveformSamples(waveformSlug)}
                      disabled={waveformLoading}
                    >
                      <RefreshCw size={13} className={waveformLoading ? "spin" : ""} /> Refresh
                    </button>
                    <button
                      className={`btn btn-secondary ide-btn-sm ${waveformPolling ? 'active-ai-toggle' : ''}`}
                      onClick={() => setWaveformPolling(!waveformPolling)}
                    >
                      <Radio size={13} color={waveformPolling ? 'var(--c-green)' : undefined} />
                      <span>{waveformPolling ? 'Live Poll (2s)' : 'Start Live Poll'}</span>
                    </button>
                  </div>
                  <div className="ide-mem-sub">
                    Samples: {waveformSamples.length}{presentAnalogKeys.length > 0 ? ` | Analog Channels: ${presentAnalogKeys.map(k => k.key).join(', ')}` : ''} (100% real hardware telemetry)
                  </div>
                </div>

                {waveformSamples.length > 0 ? (
                  <div style={{ display: 'grid', gridTemplateColumns: presentAnalogKeys.length > 0 ? '1fr 1fr' : '1fr', gap: '0.75rem' }}>
                    <div className="ide-debug-card" style={{ height: 210 }}>
                      <div className="ide-debug-card-title">Bus Latency & Throughput (RTT ms / TX / RX Bytes)</div>
                      <ResponsiveContainer width="100%" height={165}>
                        <LineChart data={waveformSamples} margin={{ top: 4, right: 16, left: 0, bottom: 2 }}>
                          <CartesianGrid strokeDasharray="3 3" stroke="var(--line-strong)" />
                          <XAxis dataKey="test_id" stroke="var(--ink-3)" tick={{ fontSize: 10 }} />
                          <YAxis yAxisId="left" stroke="var(--c-sky)" tick={{ fontSize: 10 }} />
                          <YAxis yAxisId="right" orientation="right" stroke="var(--c-green)" tick={{ fontSize: 10 }} />
                          <Tooltip contentStyle={{ backgroundColor: 'var(--surface-2)', borderColor: 'var(--line-strong)', fontSize: '0.72rem' }} />
                          <Legend wrapperStyle={{ fontSize: '0.7rem' }} />
                          <Line yAxisId="left" type="monotone" dataKey="rtt_ms" name="RTT (ms)" stroke="var(--c-sky)" strokeWidth={2} dot={{ r: 2 }} />
                          <Line yAxisId="right" type="monotone" dataKey="tx_bytes" name="TX B" stroke="var(--c-green)" strokeWidth={1.5} dot={false} />
                          <Line yAxisId="right" type="monotone" dataKey="rx_bytes" name="RX B" stroke="var(--c-violet)" strokeWidth={1.5} dot={false} />
                        </LineChart>
                      </ResponsiveContainer>
                    </div>

                    {presentAnalogKeys.length > 0 && (
                      <div className="ide-debug-card" style={{ height: 210 }}>
                        <div className="ide-debug-card-title">Analog / Signal Hardware Telemetry</div>
                        <ResponsiveContainer width="100%" height={165}>
                          <LineChart data={waveformSamples} margin={{ top: 4, right: 16, left: 0, bottom: 2 }}>
                            <CartesianGrid strokeDasharray="3 3" stroke="var(--line-strong)" />
                            <XAxis dataKey="test_id" stroke="var(--ink-3)" tick={{ fontSize: 10 }} />
                            <YAxis stroke="var(--c-amber)" tick={{ fontSize: 10 }} />
                            <Tooltip contentStyle={{ backgroundColor: 'var(--surface-2)', borderColor: 'var(--line-strong)', fontSize: '0.72rem' }} />
                            <Legend wrapperStyle={{ fontSize: '0.7rem' }} />
                            {presentAnalogKeys.map((s) => (
                              <Line key={s.key} type="monotone" dataKey={s.key} name={s.name} stroke={s.color} strokeWidth={2} dot={{ r: 2 }} connectNulls />
                            ))}
                          </LineChart>
                        </ResponsiveContainer>
                      </div>
                    )}
                  </div>
                ) : (
                  <div className="ide-mem-sub" style={{ padding: '0.4rem 0.2rem' }}>
                    No agent telemetry captured yet for {agentsList.find(a => a.slug === waveformSlug)?.name || waveformSlug}. Run the agent in Real Hardware mode to plot RTT & numeric signal telemetry.
                  </div>
                )}

                {/* 2. Real-Time SWD Hardware Logic Timing Scope (Zero-Mock MMIO Sampling) */}
                <div className="ide-debug-card">
                  <div className="ide-debug-card-title" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.45rem' }}>
                    <span>SWD Logic Timing Scope (Live MMIO Register Pin Sampling)</span>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', flexWrap: 'wrap' }}>
                      <select
                        className="ide-select"
                        value=""
                        onChange={(e) => {
                          if (e.target.value) setLogicAddr(e.target.value);
                        }}
                      >
                        <option value="" disabled>MMIO Preset...</option>
                        <option value="0x4001100C">GPIOC_ODR (0x4001100C — PC13 LED)</option>
                        <option value="0x40011008">GPIOC_IDR (0x40011008)</option>
                        <option value="0x40010808">GPIOA_IDR (0x40010808)</option>
                        <option value="0x40010C08">GPIOB_IDR (0x40010C08)</option>
                      </select>
                      <input
                        type="text"
                        className="ide-input"
                        style={{ width: '115px', padding: '0.2rem 0.4rem', fontSize: '0.72rem' }}
                        value={logicAddr}
                        onChange={(e) => setLogicAddr(e.target.value)}
                        title="Comma-separated 32-bit MMIO addresses"
                      />
                      <input
                        type="text"
                        className="ide-input"
                        style={{ width: '72px', padding: '0.2rem 0.4rem', fontSize: '0.72rem' }}
                        value={logicBitMask}
                        onChange={(e) => setLogicBitMask(e.target.value)}
                        title="Bit mask e.g. 0xFFFF or 0x2000 for bit 13"
                      />
                      <input
                        type="number"
                        className="ide-input"
                        style={{ width: '58px', padding: '0.2rem 0.35rem', fontSize: '0.72rem' }}
                        min={4}
                        max={128}
                        value={logicCount}
                        onChange={(e) => setLogicCount(e.target.value)}
                        title="Sample count (4-128)"
                      />
                      <input
                        type="number"
                        className="ide-input"
                        style={{ width: '58px', padding: '0.2rem 0.35rem', fontSize: '0.72rem' }}
                        min={1}
                        max={200}
                        value={logicIntervalMs}
                        onChange={(e) => setLogicIntervalMs(e.target.value)}
                        title="Sample interval (ms)"
                      />
                      <button
                        className="btn btn-secondary ide-btn-sm"
                        onClick={handleCaptureLogicScope}
                        disabled={logicLoading}
                      >
                        <Activity size={13} className={logicLoading ? "spin" : ""} /> Capture SWD
                      </button>
                      <button
                        className={`btn btn-secondary ide-btn-sm ${logicPolling ? 'active-ai-toggle' : ''}`}
                        onClick={() => setLogicPolling(!logicPolling)}
                      >
                        <Radio size={13} color={logicPolling ? 'var(--c-green)' : undefined} />
                        <span>{logicPolling ? 'Live Scope' : 'Auto Scope'}</span>
                      </button>
                    </div>
                  </div>

                  {logicError && <div className="ide-debug-error" style={{ marginBottom: '0.4rem' }}>{logicError}</div>}

                  {logicChartData.length > 0 ? (
                    <div>
                      <div className="ide-mem-sub" style={{ marginBottom: '0.35rem' }}>
                        Address: {logicCapture.primary_address} | Captured {logicCapture.sample_count} samples |
                        {togglingChannels.length > 0
                          ? ` Active toggling channels: ${togglingChannels.map(c => c.label).join(', ')}`
                          : ` Static rails (showing ${activeChannels.length} channels)`}
                      </div>
                      <div style={{ width: '100%', height: Math.max(160, activeChannels.length * 28 + 30) }}>
                        <ResponsiveContainer width="100%" height="100%">
                          <LineChart data={logicChartData} margin={{ top: 6, right: 16, left: 6, bottom: 4 }}>
                            <CartesianGrid strokeDasharray="2 2" stroke="var(--surface-2)" />
                            <XAxis dataKey="t_us" stroke="var(--ink-3)" tick={{ fontSize: 10 }} tickFormatter={(v) => `${v}us`} />
                            <YAxis
                              domain={[0, Math.max(2, activeChannels.length * 2)]}
                              ticks={activeChannels.map((_, i) => (activeChannels.length - 1 - i) * 2 + 0.5)}
                              tickFormatter={(val) => {
                                const idx = Math.round(activeChannels.length - 1 - (val - 0.5) / 2);
                                return activeChannels[idx]?.label || '';
                              }}
                              stroke="var(--ink-3)"
                              tick={{ fontSize: 10, fontFamily: 'monospace' }}
                              width={48}
                            />
                            <Tooltip
                              content={({ active, payload }) => {
                                if (!active || !payload || payload.length === 0) return null;
                                const row = payload[0].payload;
                                return (
                                  <div style={{ background: 'var(--surface-sunk)', border: '1px solid var(--line-strong)', padding: '0.4rem 0.6rem', fontSize: '0.7rem', fontFamily: 'monospace', borderRadius: '4px' }}>
                                    <div style={{ color: 'var(--c-sky)', marginBottom: '0.2rem' }}>t = {row.t_us} us | Word: {row.primary_hex}</div>
                                    {activeChannels.map((ch, idx) => (
                                      <div key={ch.key} style={{ color: CHANNEL_COLORS[idx % CHANNEL_COLORS.length] }}>
                                        {ch.label}: {row[`_raw_${ch.key}`] === 1 ? 'HIGH (1)' : 'LOW (0)'}
                                      </div>
                                    ))}
                                  </div>
                                );
                              }}
                            />
                            {activeChannels.map((ch, idx) => (
                              <Line
                                key={ch.key}
                                type="stepAfter"
                                dataKey={ch.key}
                                name={ch.label}
                                stroke={CHANNEL_COLORS[idx % CHANNEL_COLORS.length]}
                                strokeWidth={1.8}
                                dot={false}
                                isAnimationActive={false}
                              />
                            ))}
                          </LineChart>
                        </ResponsiveContainer>
                      </div>
                    </div>
                  ) : (
                    <div className="ide-mem-sub">
                      Click "Capture SWD" to sample live 32-bit GPIO/timer MMIO bits directly from silicon over ST-Link SWD (zero synthetic signals).
                    </div>
                  )}
                </div>
              </div>
            );
          })()}
        </div>
      </div>
    </div>
  );
}
