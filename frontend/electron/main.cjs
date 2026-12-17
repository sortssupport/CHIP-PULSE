const { app, BrowserWindow, ipcMain } = require('electron');
const path = require('path');
const { spawn, execSync } = require('child_process');
const fs = require('fs');
const net = require('net');
const http = require('http');

let mainWindow = null;
let backendProcess = null;
let backendLogStream = null;
let isAppQuitting = false;
let backendStopped = false;
let backendStartingPromise = null;

// Prevent duplicate Electron instances when user clicks shortcut twice
const gotTheLock = app.requestSingleInstanceLock();
if (!gotTheLock) {
  app.quit();
} else {
  app.on('second-instance', () => {
    if (mainWindow) {
      if (mainWindow.isMinimized()) mainWindow.restore();
      mainWindow.focus();
    }
  });
}

// Resolve application root directory (works in development, portable dist_electron, and installed production)
const isPackaged = app.isPackaged;
const APP_INSTALL_DIR = path.dirname(process.execPath);
const DEV_ROOT_DIR = path.resolve(__dirname, '../../');
const PORTABLE_ROOT_DIR = path.resolve(APP_INSTALL_DIR, '../../');

function hasBackendScripts(dir) {
  return (
    fs.existsSync(path.join(dir, 'start_all_agents.py')) ||
    fs.existsSync(path.join(dir, 'backend', 'start_all_agents.py')) ||
    fs.existsSync(path.join(dir, 'mcu_backend', 'mcu_backend.exe'))
  );
}

const ROOT_DIR = [APP_INSTALL_DIR, DEV_ROOT_DIR, PORTABLE_ROOT_DIR].find(hasBackendScripts) || DEV_ROOT_DIR;

const ICON_PATH = [
  path.join(ROOT_DIR, 'app_icon.ico'),
  path.join(ROOT_DIR, 'packaging', 'app_icon.ico'),
  path.join(__dirname, '../dist/app_icon.ico')
].find(p => fs.existsSync(p)) || path.join(__dirname, '../dist/app_icon.ico');

const START_AGENTS_SCRIPT = [
  path.join(ROOT_DIR, 'backend', 'start_all_agents.py'),
  path.join(ROOT_DIR, 'start_all_agents.py')
].find(p => fs.existsSync(p)) || path.join(ROOT_DIR, 'backend', 'start_all_agents.py');

function checkPortActive(port, timeout = 400) {
  return new Promise((resolve) => {
    const sock = new net.Socket();
    sock.setTimeout(timeout);
    sock.on('connect', () => {
      sock.destroy();
      resolve(true);
    });
    sock.on('timeout', () => {
      sock.destroy();
      resolve(false);
    });
    sock.on('error', () => {
      sock.destroy();
      resolve(false);
    });
    sock.connect(port, '127.0.0.1');
  });
}

function checkBackendHttpReady(port = 8012, timeout = 800) {
  return new Promise((resolve) => {
    const req = http.get(
      { host: '127.0.0.1', port, path: '/api/flasher/status', timeout },
      (res) => {
        res.resume();
        resolve(res.statusCode === 200);
      }
    );
    req.on('timeout', () => {
      req.destroy();
      resolve(false);
    });
    req.on('error', () => {
      resolve(false);
    });
  });
}

async function waitForBackendReady(port = 8012, maxWaitMs = 10000) {
  const deadline = Date.now() + maxWaitMs;
  while (Date.now() < deadline && !isAppQuitting) {
    if (await checkBackendHttpReady(port, 600)) {
      return true;
    }
    await new Promise(r => setTimeout(r, 250));
  }
  return false;
}

function ensureLogStream() {
  if (backendLogStream) return backendLogStream;
  const logPath = path.join(process.env.TEMP || 'C:\\Temp', 'mcu_electron_backend.log');
  try {
    backendLogStream = fs.createWriteStream(logPath, { flags: 'a' });
  } catch (e) {
    backendLogStream = null;
  }
  return backendLogStream;
}

function logMsg(msg) {
  const entry = `[${new Date().toISOString()}] [ELECTRON] ${msg}\n`;
  console.log(entry.trim());
  const stream = ensureLogStream();
  if (stream) {
    try { stream.write(entry); } catch (e) {}
  }
}

function ensureLocalOllamaRunning() {
  checkPortActive(11434, 300).then((alive) => {
    if (alive) return;
    const candidates = process.platform === 'win32'
      ? [
          path.join(process.env.LOCALAPPDATA || '', 'Programs', 'Ollama', 'ollama.exe'),
          'C:\\Program Files\\Ollama\\ollama.exe',
          'ollama.exe'
        ]
      : ['ollama'];
    const ollamaBin = candidates.find(p => p === 'ollama' || p === 'ollama.exe' || fs.existsSync(p));
    if (!ollamaBin) return;
    try {
      const proc = spawn(ollamaBin, ['serve'], {
        detached: true,
        windowsHide: true,
        stdio: 'ignore'
      });
      proc.unref();
      logMsg(`Auto-started local Ollama daemon (${ollamaBin})`);
    } catch (e) {
      logMsg(`Ollama auto-start skipped: ${e.message}`);
    }
  }).catch(() => {});
}

async function startBackend() {
  ensureLocalOllamaRunning();
  if (backendStartingPromise) return backendStartingPromise;

  backendStartingPromise = (async () => {
    // Reuse only if Flasher HTTP API actually responds 200
    const httpAlive = await checkBackendHttpReady(8012, 600);
    if (httpAlive) {
      logMsg('Backend microservices already active on http://127.0.0.1:8012 - reusing active instance.');
      return true;
    }

    if (backendProcess) {
      logMsg('Backend process already spawned - waiting for port 8012...');
      return await waitForBackendReady(8012, 10000);
    }

    logMsg(`Initializing backend services (APP_INSTALL_DIR: ${APP_INSTALL_DIR}, ROOT_DIR: ${ROOT_DIR}, isPackaged: ${isPackaged})`);

    try {
      const exeCandidates = [
        path.join(APP_INSTALL_DIR, 'mcu_backend', 'mcu_backend.exe'),
        path.join(ROOT_DIR, 'mcu_backend', 'mcu_backend.exe'),
        path.join(ROOT_DIR, 'packaging', 'dist', 'mcu_backend', 'mcu_backend.exe'),
        path.join(ROOT_DIR, 'dist', 'mcu_backend', 'mcu_backend.exe'),
        path.join(ROOT_DIR, 'mcu_backend.exe'),
        path.join(DEV_ROOT_DIR, 'packaging', 'dist', 'mcu_backend', 'mcu_backend.exe'),
        path.join(DEV_ROOT_DIR, 'dist', 'mcu_backend', 'mcu_backend.exe')
      ];

      let chosenExe = null;
      if (isPackaged || !fs.existsSync(START_AGENTS_SCRIPT)) {
        chosenExe = exeCandidates.find(p => fs.existsSync(p)) || null;
      }

      const backendCwd = fs.existsSync(path.join(ROOT_DIR, 'backend', 'agents'))
        ? path.join(ROOT_DIR, 'backend')
        : (fs.existsSync(path.join(APP_INSTALL_DIR, 'backend', 'agents'))
            ? path.join(APP_INSTALL_DIR, 'backend')
            : ROOT_DIR);

      const cleanEnv = { ...process.env };
      delete cleanEnv.ELECTRON_RUN_AS_NODE;
      cleanEnv.MCU_PLATFORM_BACKEND_DIR = backendCwd;

      if (chosenExe) {
        logMsg(`Found standalone backend executable: ${chosenExe} (cwd: ${backendCwd})`);
        const backendDir = path.dirname(chosenExe);
        const internalDir = path.join(backendDir, '_internal');
        cleanEnv.PATH = `${backendDir};${internalDir};${cleanEnv.PATH || ''}`;

        backendProcess = spawn(chosenExe, ['--mode', 'real'], {
          cwd: backendCwd,
          windowsHide: true,
          env: cleanEnv,
          stdio: ['ignore', 'pipe', 'pipe']
        });
        backendStopped = false;
      } else {
        const pythonExe = process.platform === 'win32' ? 'python' : 'python3';
        logMsg(`Starting backend via Python: ${START_AGENTS_SCRIPT} (cwd: ${backendCwd})`);
        backendProcess = spawn(pythonExe, [START_AGENTS_SCRIPT, '--mode', 'real'], {
          cwd: backendCwd,
          windowsHide: true,
          env: cleanEnv,
          stdio: ['ignore', 'pipe', 'pipe']
        });
        backendStopped = false;
      }

      if (backendProcess && backendProcess.stdout) {
        backendProcess.stdout.on('data', (data) => {
          const stream = ensureLogStream();
          if (stream) {
            try { stream.write(`[STDOUT] ${data}`); } catch (e) {}
          }
        });
      }

      if (backendProcess && backendProcess.stderr) {
        backendProcess.stderr.on('data', (data) => {
          const stream = ensureLogStream();
          if (stream) {
            try { stream.write(`[STDERR] ${data}`); } catch (e) {}
          }
        });
      }

      backendProcess.on('error', (err) => {
        logMsg(`Backend spawn error: ${err.message}`);
      });

      backendProcess.on('exit', (code, sig) => {
        logMsg(`Backend process exited with code=${code}, signal=${sig}`);
        backendProcess = null;
      });

      return await waitForBackendReady(8012, 12000);
    } catch (err) {
      logMsg(`Exception starting backend: ${err.message}`);
      return false;
    }
  })().finally(() => {
    backendStartingPromise = null;
  });

  return backendStartingPromise;
}

function requestGracefulProbeRelease(port = 8012, timeoutMs = 800) {
  return new Promise((resolve) => {
    const req = http.request(
      { host: '127.0.0.1', port, path: '/api/flasher/shutdown', method: 'POST', timeout: timeoutMs },
      (res) => {
        res.resume();
        resolve(true);
      }
    );
    req.on('timeout', () => {
      req.destroy();
      resolve(false);
    });
    req.on('error', () => {
      resolve(false);
    });
    req.end();
  });
}

async function gracefulStopBackend() {
  if (backendStopped) return;
  if (backendProcess) {
    await requestGracefulProbeRelease(8012, 850);
  }
  stopBackend();
}

function stopBackend() {
  backendStopped = true;
  if (!backendProcess) return;
  const proc = backendProcess;
  backendProcess = null;
  logMsg('Stopping backend services...');

  const pid = proc.pid;
  try {
    proc.kill();
  } catch (e) {}

  if (process.platform === 'win32') {
    if (pid) {
      try {
        execSync(`taskkill /F /T /PID ${pid}`, { windowsHide: true, timeout: 2500, stdio: 'ignore' });
      } catch (e) {}
    }
    try {
      execSync('cmd /c "for /L %P in (8000,1,8015) do @(for /f "tokens=5" %a in (\'netstat -aon ^| findstr /R ":%P .*LISTENING"\') do @taskkill /F /PID %a >nul 2>&1)"', { windowsHide: true, timeout: 3000, stdio: 'ignore' });
    } catch (e) {}
  }

  if (backendLogStream) {
    try { backendLogStream.end(); } catch (e) {}
    backendLogStream = null;
  }
}

async function restartBackend() {
  await gracefulStopBackend();
  backendStopped = false;
  if (process.platform === 'win32') {
    await new Promise(r => setTimeout(r, 600));
  }
  const ok = await startBackend();
  if (ok && mainWindow && !mainWindow.isDestroyed()) {
    mainWindow.webContents.send('backend-ready');
  }
  return { ok };
}

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1440,
    height: 920,
    minWidth: 1024,
    minHeight: 700,
    title: 'MCU BSP/IP Validation Platform v2.1.1',
    icon: fs.existsSync(ICON_PATH) ? ICON_PATH : undefined,
    backgroundColor: '#0f172a',
    autoHideMenuBar: true,
    show: false,
    webPreferences: {
      preload: path.join(__dirname, 'preload.cjs'),
      nodeIntegration: false,
      contextIsolation: true
    }
  });

  mainWindow.setMenuBarVisibility(false);

  const readyToShowPromise = new Promise((resolve) => {
    mainWindow.once('ready-to-show', resolve);
  });

  // Load the built React dashboard
  const distPath = path.join(__dirname, '../dist/index.html');
  if (fs.existsSync(distPath)) {
    mainWindow.loadFile(distPath);
  } else {
    mainWindow.loadURL('http://localhost:5173');
  }

  // Wait for window paint AND initial backend readiness (bounded so UI never hangs)
  Promise.all([
    readyToShowPromise,
    startBackend().catch(() => false)
  ]).then(([, backendReady]) => {
    if (!mainWindow || mainWindow.isDestroyed()) return;
    mainWindow.show();
    if (backendReady) {
      mainWindow.webContents.send('backend-ready');
    } else {
      // Continue notifying renderer as soon as port 8012 becomes ready
      waitForBackendReady(8012, 20000).then((eventuallyReady) => {
        if (eventuallyReady && mainWindow && !mainWindow.isDestroyed()) {
          mainWindow.webContents.send('backend-ready');
        }
      });
    }
  });

  mainWindow.on('closed', () => {
    mainWindow = null;
  });
}

// IPC Handlers
ipcMain.handle('restart-backend', async () => {
  return await restartBackend();
});

ipcMain.handle('get-backend-status', async () => {
  const ready = await checkBackendHttpReady(8012, 600);
  return { ready, pid: backendProcess ? backendProcess.pid : null };
});

// App Lifecycle
if (gotTheLock) {
  app.whenReady().then(() => {
    startBackend();
    createWindow();

    app.on('activate', () => {
      if (BrowserWindow.getAllWindows().length === 0) {
        createWindow();
      }
    });
  });

  app.on('window-all-closed', () => {
    isAppQuitting = true;
    if (process.platform !== 'darwin') {
      app.quit();
    }
  });

  app.on('before-quit', (event) => {
    isAppQuitting = true;
    if (!backendStopped && backendProcess) {
      event.preventDefault();
      gracefulStopBackend().finally(() => {
        app.exit(0);
      });
    } else {
      stopBackend();
    }
  });
}
