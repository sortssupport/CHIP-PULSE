; -- MCU BSP Validation Platform Inno Setup Script --
; 100% Standalone Electron Desktop Application with Zero External Dependencies

#define MyAppName "MCU BSP Validation Platform"
#define MyAppVersion "2.1.1"
#define MyAppPublisher "Verilumen Lab"
#define MyAppURL "https://github.com/verilumenlab/BSP-Validation"
#define MyAppExeName "MCU BSP Validation Platform.exe"
#define MyIconFile "app_icon.ico"

[Setup]
; App Metadata & ID
AppId={{D97F6B4E-52A9-4A73-9831-C7D8E6F01142}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} v{#MyAppVersion}
VersionInfoVersion={#MyAppVersion}.0
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}

; Setup & Uninstall Icons
SetupIconFile={#MyIconFile}
UninstallDisplayIcon={app}\{#MyIconFile}

; Installation Target Paths
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
AllowNoIcons=yes
OutputDir=installer_output
OutputBaseFilename=MCU_BSP_Validation_Platform_Setup_v{#MyAppVersion}

; Enterprise Compression & Modern Wizard Theme
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
DisableProgramGroupPage=auto
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog commandline
CloseApplications=force
RestartApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: checkedonce
Name: "setupofflineai"; Description: "Download and configure Offline Local AI Engine (Ollama + Qwen3.5)"; GroupDescription: "Local AI Features (No Internet Required for Testing):"; Flags: checkedonce

[InstallDelete]
; Remove stale binaries and ASAR/Electron files from earlier versions before upgrading
Type: filesandordirs; Name: "{app}\mcu_backend"
Type: filesandordirs; Name: "{app}\resources"
Type: filesandordirs; Name: "{app}\locales"

[Files]
; Custom High-Res Icon
Source: "{#MyIconFile}"; DestDir: "{app}"; Flags: ignoreversion

; Full Standalone Electron Application (Native Windows Executable, Chromium Shell & React UI)
Source: "dist_electron\MCU BSP Validation Platform-win32-x64\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

; Standalone Compiled Python Multi-Agent Backend (Runs with 0% external Python dependency)
Source: "dist\mcu_backend\*"; DestDir: "{app}\mcu_backend"; Flags: ignoreversion recursesubdirs createallsubdirs

; All Protocol AI Agent Microservices & Knowledge Base
Source: "..\backend\agents\*"; DestDir: "{app}\backend\agents"; Flags: ignoreversion recursesubdirs createallsubdirs; Excludes: "*.pyc,__pycache__,*.log,*.db,uploads,.env,ai_board_cache.json"
Source: "..\backend\knowledge_base\*"; DestDir: "{app}\backend\knowledge_base"; Flags: ignoreversion recursesubdirs createallsubdirs skipifsourcedoesntexist; Excludes: "*.pyc,__pycache__,*.log,*.db,uploads,.env,ai_board_cache.json"
Source: "..\firmware\*"; DestDir: "{app}\firmware"; Flags: ignoreversion recursesubdirs createallsubdirs; Excludes: "*.pyc,__pycache__,*.log,*.o,*.d"

; Helper Scripts, Shared Modules & CI Runner
Source: "..\backend\core\*"; DestDir: "{app}\backend\core"; Flags: ignoreversion recursesubdirs createallsubdirs; Excludes: "*.pyc,__pycache__"
Source: "..\backend\shared\*"; DestDir: "{app}\backend\shared"; Flags: ignoreversion recursesubdirs createallsubdirs; Excludes: "*.pyc,__pycache__"
Source: "..\backend\backend_supervisor.py"; DestDir: "{app}\backend"; Flags: ignoreversion
Source: "..\backend\ci_runner.py"; DestDir: "{app}\backend"; Flags: ignoreversion
Source: "..\backend\start_all_agents.py"; DestDir: "{app}\backend"; Flags: ignoreversion
Source: "..\backend\unified_backend.py"; DestDir: "{app}\backend"; Flags: ignoreversion
Source: "..\backend\test_generator_core.py"; DestDir: "{app}\backend"; Flags: ignoreversion
Source: "..\Stop_MCU_Platform.bat"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\setup_offline_ai.bat"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
; Start Menu Shortcuts with Custom Icon
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\{#MyIconFile}"
Name: "{group}\Stop Platform Services"; Filename: "{app}\Stop_MCU_Platform.bat"; WorkingDir: "{app}"
Name: "{group}\Setup Offline Local AI"; Filename: "{app}\setup_offline_ai.bat"; WorkingDir: "{app}"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"

; Desktop Shortcut with Custom Icon and Proper Name
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\{#MyIconFile}"; Tasks: desktopicon

[Run]
; Optional Post-Install Tasks
Filename: "{app}\setup_offline_ai.bat"; Tasks: setupofflineai; Flags: postinstall skipifsilent
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
; Cleanly terminate any active background microservices during uninstallation
Filename: "{app}\Stop_MCU_Platform.bat"; RunOnceId: "StopMcuServices"; Flags: runhidden waituntilterminated
