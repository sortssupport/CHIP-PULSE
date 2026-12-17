import subprocess
import os

ps_script = r'''
$ErrorActionPreference = "Stop"
Write-Host "Getting or Creating Self-Signed Code Signing Certificate..."
$cert = Get-ChildItem Cert:\CurrentUser\My -CodeSigningCert | Where-Object { $_.Subject -like '*Verilumen Lab*' } | Select-Object -First 1
if (-not $cert) {
    $cert = New-SelfSignedCertificate -Type CodeSigningCert -Subject "CN=Verilumen Lab MCU Platform" -CertStoreLocation "Cert:\CurrentUser\My"
}

$certPath = "f:\office\main_project\installer_output\VerilumenLab.cer"
Export-Certificate -Cert $cert -FilePath $certPath -Force | Out-Null

$exePath = "f:\office\main_project\installer_output\MCU_BSP_Validation_Platform_Setup_v1.0.0.exe"
Write-Host "Signing executable: $exePath"
$sig = Set-AuthenticodeSignature -Certificate $cert -FilePath $exePath

Write-Host "Signature Status: " $sig.Status
Write-Host "Signed by: " $sig.SignerCertificate.Subject
'''

ps_file = r"f:\office\main_project\scratch\sign.ps1"
with open(ps_file, "w", encoding="utf-8") as f:
    f.write(ps_script)

res = subprocess.run(["powershell", "-ExecutionPolicy", "Bypass", "-File", ps_file], capture_output=True, text=True)
print("STDOUT:\n", res.stdout)
print("STDERR:\n", res.stderr)
