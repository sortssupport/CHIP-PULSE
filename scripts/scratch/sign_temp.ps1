
$ErrorActionPreference = "SilentlyContinue"
$cert = Get-ChildItem Cert:\CurrentUser\My -CodeSigningCert | Where-Object { $_.Subject -like '*Verilumen Lab*' } | Select-Object -First 1
if (-not $cert) {
    $cert = New-SelfSignedCertificate -Type CodeSigningCert -Subject "CN=Verilumen Lab MCU Platform" -CertStoreLocation "Cert:\CurrentUser\My"
}
if ($cert) {
    $certPath = "F:\office\main_project\installer_output\VerilumenLab.cer"
    Export-Certificate -Cert $cert -FilePath $certPath -Force | Out-Null
    $sig = Set-AuthenticodeSignature -Certificate $cert -FilePath "F:\office\main_project\installer_output\MCU_BSP_Validation_Platform_Setup_v1.1.1.exe"
    Write-Host "[OK] Code-signed with Certificate:" $sig.SignerCertificate.Subject
}
