"""One-Click Electron Desktop Installer Builder for MCU BSP Validation Platform.

1. Verifies/converts high-resolution App Icon (app_icon.ico).
2. Compiles standalone Multi-Agent Python Backend Engine (mcu_backend.exe) into packaging/dist/mcu_backend.
3. Packages standalone Electron Desktop App (npm run package:win) into packaging/dist_electron.
4. Compiles Inno Setup Wizard into packaging/installer_output/MCU_BSP_Validation_Platform_Setup_v2.1.1.exe.
5. Signs installer executable with Authenticode certificate.
"""

import os
import shutil
import subprocess
import sys

PACKAGING_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(PACKAGING_DIR)
BACKEND_DIR = os.path.join(ROOT_DIR, "backend")
DASHBOARD_DIR = os.path.join(ROOT_DIR, "frontend")
ISS_FILE = os.path.join(PACKAGING_DIR, "installer.iss")
SPEC_FILE = os.path.join(PACKAGING_DIR, "mcu_backend.spec")
ICON_FILE = os.path.join(PACKAGING_DIR, "app_icon.ico")
ICON_PNG = os.path.join(PACKAGING_DIR, "app_icon.png")
DIST_DIR = os.path.join(PACKAGING_DIR, "dist")
BUILD_DIR = os.path.join(PACKAGING_DIR, "build")
DIST_ELECTRON_DIR = os.path.join(PACKAGING_DIR, "dist_electron")
INSTALLER_OUT_DIR = os.path.join(PACKAGING_DIR, "installer_output")


def find_iscc():
    candidates = [
        r"C:\Program Files\Inno Setup 7\ISCC.exe",
        r"C:\Program Files (x86)\Inno Setup 7\ISCC.exe",
        r"C:\Program Files\Inno Setup 6\ISCC.exe",
        r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
    ]
    local_app = os.environ.get("LOCALAPPDATA", "")
    if local_app:
        candidates.extend([
            os.path.join(local_app, "Programs", "Inno Setup 7", "ISCC.exe"),
            os.path.join(local_app, "Programs", "Inno Setup 6", "ISCC.exe"),
        ])
    for p in candidates:
        if os.path.exists(p):
            return p
    return shutil.which("iscc") or shutil.which("ISCC")


def ensure_icon():
    if os.path.exists(ICON_FILE):
        print(f"\n[1/5] Found Application Icon: {ICON_FILE}")
        return
    if os.path.exists(ICON_PNG):
        print(f"\n[1/5] Converting {ICON_PNG} -> {ICON_FILE}...")
        from PIL import Image
        img = Image.open(ICON_PNG).convert("RGBA")
        img.save(ICON_FILE, format="ICO", sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])
        print("[OK] Converted app_icon.ico successfully.")
        return
    raise FileNotFoundError(f"Application icon missing: {ICON_FILE}")


def detect_installer_basename() -> str:
    app_version = "2.1.1"
    base_name = None
    if os.path.exists(ISS_FILE):
        with open(ISS_FILE, "r", encoding="utf-8") as f:
            for line in f:
                s = line.strip()
                if s.startswith("#define MyAppVersion "):
                    app_version = s.split('"', 2)[1].strip()
                elif s.startswith("OutputBaseFilename="):
                    base_name = s.split("=", 1)[1].strip()
    if not base_name:
        return f"MCU_BSP_Validation_Platform_Setup_v{app_version}"
    return base_name.replace("{#MyAppVersion}", app_version)


def main():
    print("=" * 75)
    print("   BUILDING STANDALONE ELECTRON DESKTOP INSTALLER (.EXE)")
    print("=" * 75)

    # 1. Icon verification
    ensure_icon()

    # 2. Compile Standalone Python Backend Engine (mcu_backend.exe)
    backend_bundle_dir = os.path.join(DIST_DIR, "mcu_backend")
    backend_exe = os.path.join(backend_bundle_dir, "mcu_backend.exe")
    rebuild_backend = "--skip-backend" not in sys.argv
    if rebuild_backend:
        print("\n[2/5] Compiling Standalone Multi-Agent Backend Engine (mcu_backend.exe)...")
        for stale_dir in (backend_bundle_dir, os.path.join(BUILD_DIR, "mcu_backend")):
            if os.path.exists(stale_dir):
                shutil.rmtree(stale_dir)

        subprocess.run([
            sys.executable, "-m", "PyInstaller",
            "--noconfirm",
            "--distpath", DIST_DIR,
            "--workpath", BUILD_DIR,
            SPEC_FILE,
        ], cwd=PACKAGING_DIR, check=True)

        if not os.path.isfile(backend_exe):
            raise FileNotFoundError(f"Expected backend executable missing after PyInstaller: {backend_exe}")

        # Ensure libusb-1.0.dll is present in dist/mcu_backend and _internal
        try:
            import libusb_package
            libusb_dll = libusb_package.find_library("libusb-1.0")
            if libusb_dll and os.path.exists(str(libusb_dll)):
                target_dirs = [
                    backend_bundle_dir,
                    os.path.join(backend_bundle_dir, "_internal"),
                    os.path.join(backend_bundle_dir, "_internal", "libusb_package"),
                ]
                for td in target_dirs:
                    os.makedirs(td, exist_ok=True)
                    shutil.copy2(str(libusb_dll), os.path.join(td, "libusb-1.0.dll"))
                print("[OK] Verified libusb-1.0.dll in standalone backend bundle.")
        except Exception as e:
            print(f"[WARN] libusb copy notice: {e}")

        # Ensure cmsis_pack_manager native package is present in _internal
        try:
            import cmsis_pack_manager
            import inspect
            cpm_dir = os.path.dirname(inspect.getfile(cmsis_pack_manager))
            cpm_target = os.path.join(backend_bundle_dir, "_internal", "cmsis_pack_manager")
            if os.path.isdir(cpm_dir) and not os.path.exists(cpm_target):
                shutil.copytree(cpm_dir, cpm_target)
                print("[OK] Verified cmsis_pack_manager in standalone backend bundle.")
        except Exception as e:
            print(f"[WARN] cmsis_pack_manager copy notice: {e}")

        print("[OK] Standalone Backend Engine compiled successfully.")
    else:
        if not os.path.isfile(backend_exe):
            raise FileNotFoundError(f"--skip-backend specified, but {backend_exe} does not exist!")
        print(f"\n[2/5] Using existing Standalone Backend Engine: {backend_exe}")

    # 3. Package Electron Windows App
    print("\n[3/5] Building Standalone Electron Application (package:win)...")
    if os.path.exists(DIST_ELECTRON_DIR):
        shutil.rmtree(DIST_ELECTRON_DIR)
    res = subprocess.run(["npm", "run", "package:win"], cwd=DASHBOARD_DIR, shell=True)
    if res.returncode != 0:
        print("[ERROR] Electron packaging failed!")
        sys.exit(1)

    electron_exe = os.path.join(DIST_ELECTRON_DIR, "MCU BSP Validation Platform-win32-x64", "MCU BSP Validation Platform.exe")
    if not os.path.isfile(electron_exe):
        print(f"[ERROR] Packaged Electron executable not found: {electron_exe}")
        sys.exit(1)
    print("[OK] Standalone Electron Desktop App bundled successfully.")

    # 4. Locate Inno Setup & Compile Installer
    print("\n[4/5] Locating Inno Setup Compiler & Compiling Setup Wizard...")
    iscc_path = find_iscc()
    if not iscc_path:
        print("[ERROR] Inno Setup Compiler (ISCC.exe) not found!")
        sys.exit(1)

    os.makedirs(INSTALLER_OUT_DIR, exist_ok=True)
    res = subprocess.run([iscc_path, ISS_FILE], cwd=PACKAGING_DIR)
    if res.returncode != 0:
        print("\n[ERROR] Inno Setup compilation failed!")
        sys.exit(1)

    base_name = detect_installer_basename()
    output_exe = os.path.join(INSTALLER_OUT_DIR, f"{base_name}.exe")
    if not os.path.isfile(output_exe):
        print(f"[ERROR] Expected installer not found at: {output_exe}")
        sys.exit(1)

    # 5. Apply Authenticode Code Signing & Export Security Certificate
    print("\n[5/5] Applying Authenticode Code-Signing Signature & Exporting Certificate...")
    cert_path = os.path.join(INSTALLER_OUT_DIR, "VerilumenLab.cer")
    ps_sign_script = f'''
$ErrorActionPreference = "Stop"
$cert = Get-ChildItem Cert:\\CurrentUser\\My -CodeSigningCert | Where-Object {{ $_.Subject -like '*Verilumen Lab*' }} | Select-Object -First 1
if (-not $cert) {{
    $cert = New-SelfSignedCertificate -Type CodeSigningCert -Subject "CN=Verilumen Lab MCU Platform" -CertStoreLocation "Cert:\\CurrentUser\\My"
}}
if (-not $cert) {{
    throw "Failed to create or load CodeSigningCert."
}}
Export-Certificate -Cert $cert -FilePath "{cert_path}" -Force | Out-Null
$sig = Set-AuthenticodeSignature -Certificate $cert -FilePath "{output_exe}"
Write-Host "[OK] Code-signed with Certificate:" $sig.SignerCertificate.Subject
Write-Host "[INFO] Signature Status:" $sig.Status
'''
    temp_sign_ps1 = os.path.join(PACKAGING_DIR, "_sign_temp.ps1")
    try:
        with open(temp_sign_ps1, "w", encoding="utf-8") as f:
            f.write(ps_sign_script)
        sign_res = subprocess.run(["powershell", "-ExecutionPolicy", "Bypass", "-File", temp_sign_ps1], cwd=PACKAGING_DIR)
        if sign_res.returncode != 0:
            print("[WARN] Authenticode code-signing returned non-zero status.")
    finally:
        if os.path.exists(temp_sign_ps1):
            os.remove(temp_sign_ps1)

    print("\n" + "=" * 75)
    print(" [SUCCESS] PROFESSIONAL STANDALONE DESKTOP INSTALLER CREATED!")
    print(f" Output Location : {output_exe}")
    print(f" Security Cert   : {cert_path}")
    print(" App Type        : Standalone Electron Desktop App (No Browser, No Terminal)")
    print(" Desktop Shortcut: MCU BSP Validation Platform (with custom AI icon)")
    print("=" * 75)


if __name__ == "__main__":
    main()
