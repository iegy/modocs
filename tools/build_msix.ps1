<#
 Builds an MSIX from a staged app directory using the identity in packaging/store-identity.json.
 -Test  : sign with a throwaway self-signed cert (Subject = Publisher), install, launch, check marker, uninstall.
 Without -Test the package is left UNSIGNED (Store upload artifact; never offered as a direct download).
#>
param(
  [Parameter(Mandatory)] [string] $AppDir,
  [string] $Version = "0.0.1.0",
  [string] $Out = "dist",
  [switch] $Test,
  [scriptblock] $TestLaunch,
  [ValidateRange(1, 300)] [int] $TestLaunchTimeoutSeconds = 30
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$cfg = Get-Content "$root/packaging/store-identity.json" -Raw | ConvertFrom-Json
$stage = Join-Path $Out "stage"; Remove-Item $stage -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $stage, "$stage/Assets" | Out-Null
Copy-Item "$AppDir/*" $stage -Recurse -Force
foreach ($a in "Square44x44Logo","Square150x150Logo","Wide310x150Logo") { Copy-Item "$root/brand/generated/store/$a.png" "$stage/Assets/$a.png" }
Copy-Item "$root/brand/generated/store/Square50x50Logo.png" "$stage/Assets/StoreLogo.png"
$m = Get-Content "$root/packaging/windows/AppxManifest.template.xml" -Raw
$m = $m.Replace("@IDENTITY_NAME@",$cfg.identityName).Replace("@PUBLISHER@",$cfg.publisher).Replace("@PUBLISHER_DISPLAY_NAME@",$cfg.publisherDisplayName).Replace("@VERSION@",$Version)
[IO.File]::WriteAllText("$stage/AppxManifest.xml",$m,(New-Object Text.UTF8Encoding($false)))
python "$root/tools/validate_store_identity.py" "$stage/AppxManifest.xml"; if ($LASTEXITCODE) { throw "identity validation failed" }
$sdk = Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\bin\10.*\x64" -Directory -ErrorAction SilentlyContinue | Sort-Object Name | Select-Object -Last 1
if (-not $sdk) { $sdk = Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\bin" -Directory | Where-Object { Test-Path "$($_.FullName)\x64\makeappx.exe" } | Sort-Object Name | Select-Object -Last 1; $bin = "$($sdk.FullName)\x64" } else { $bin = $sdk.FullName }
$msix = Join-Path $Out "MoDocs-Windows.msix"; Remove-Item $msix -ErrorAction SilentlyContinue
& "$bin\makeappx.exe" pack /d $stage /p $msix /o |
  Where-Object { $_.Trim() -and $_ -notlike 'Processing * as a payload file.*' }
if ($LASTEXITCODE) { throw "makeappx failed" }
python "$root/tools/validate_store_identity.py" $msix; if ($LASTEXITCODE) { throw "packaged identity validation failed" }
# .msixupload = zip containing the .msix (unsigned is fine for Store; Microsoft signs after certification)
$up = Join-Path $Out "MoDocs-Windows.msixupload"; Remove-Item $up -ErrorAction SilentlyContinue
$zipTmp = Join-Path $Out "upload.zip"; Remove-Item $zipTmp -ErrorAction SilentlyContinue
Compress-Archive -Path $msix -DestinationPath $zipTmp; Move-Item $zipTmp $up
if (-not $Test) { Write-Host "UNSIGNED package built: $msix / $up"; return }
# ---- local TEST signing + install smoke (cert is throwaway and never leaves the runner) ----
$cert = New-SelfSignedCertificate -Type Custom -Subject $cfg.publisher -KeyUsage DigitalSignature -FriendlyName "MoDocs TEST" `
  -CertStoreLocation Cert:\CurrentUser\My -TextExtension @("2.5.29.37={text}1.3.6.1.5.5.7.3.3","2.5.29.19={text}")
$pw = ConvertTo-SecureString -String ([guid]::NewGuid().ToString()) -Force -AsPlainText
$pfx = Join-Path $env:RUNNER_TEMP "modocs-test.pfx"; Export-PfxCertificate -Cert $cert -FilePath $pfx -Password $pw | Out-Null
$cer = Join-Path $env:RUNNER_TEMP "modocs-test.cer"; Export-Certificate -Cert $cert -FilePath $cer | Out-Null
$signed = Join-Path $Out "MoDocs-Windows-TESTSIGNED.msix"; Copy-Item $msix $signed -Force
$plain = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($pw))
& "$bin\signtool.exe" sign /fd SHA256 /f $pfx /p $plain $signed; if ($LASTEXITCODE) { throw "signtool failed" }
Import-Certificate -FilePath $cer -CertStoreLocation Cert:\LocalMachine\TrustedPeople | Out-Null
$pfn = $cfg.expectedPackageFamilyName
Add-AppxPackage -Path $signed
$pkg = Get-AppxPackage -Name $cfg.identityName
if (-not $pkg) { throw "package not installed" }
if ($pkg.PackageFamilyName -ne $pfn) { throw "installed PFN $($pkg.PackageFamilyName) != $pfn" }
Write-Host "Installed PFN: $($pkg.PackageFamilyName) version $($pkg.Version)"
$marker = Join-Path $env:LOCALAPPDATA "Packages\$pfn\LocalCache\Local\MoDocs\probe.txt"
try {
  Remove-Item $marker -ErrorAction SilentlyContinue
  $launch = {
    param([string] $FailureMarker)
    Start-Process "explorer.exe" "shell:AppsFolder\$pfn!MoDocs"
    for ($i = 1; $i -le $TestLaunchTimeoutSeconds; $i++) {
      if (Test-Path $marker) { return }
      if ($FailureMarker -and (Test-Path -LiteralPath $FailureMarker)) {
        throw (Get-Content -LiteralPath $FailureMarker -Raw)
      }
      Start-Sleep 1
    }
    if (-not (Test-Path $marker)) { throw "packaged app did not write its marker at $marker" }
  }
  if ($TestLaunch) { & $TestLaunch $pkg $launch } else { & $launch; Get-Content $marker }
}
finally {
  Get-AppxPackage -Name $cfg.identityName | Remove-AppxPackage
}
if (Get-AppxPackage -Name $cfg.identityName) { throw "uninstall failed" }
Write-Host "install + launch + per-user data + uninstall: OK (TEST package)"
