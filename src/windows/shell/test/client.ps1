param([Parameter(Mandatory)][string]$Work, [switch]$OnTestDesktop)
$ErrorActionPreference = 'Stop'
$Work = [IO.Path]::GetFullPath($Work)
if (!$OnTestDesktop) {
    Add-Type -Path "$PSScriptRoot\ClientDesktop.cs"
    $status = [ClientDesktop]::Run((Get-Process -Id $PID).Path, $PSCommandPath, $Work)
    if ($status -ne 0) { throw "Windows client smoke failed ($status); see the GUI artifact" }
    return
}
$packages = Join-Path $Work 'packages'
$app = Join-Path $Work 'installed'
$evidence = Join-Path $Work 'gui'
New-Item -ItemType Directory $evidence | Out-Null
foreach ($line in Get-Content "$packages\SHA256SUMS") {
    $digest, $name = $line -split '  ', 2
    if ((Get-FileHash -LiteralPath (Join-Path $packages $name)).Hash -ne $digest) { throw 'Package digest mismatch' }
}
$fixture = (Resolve-Path "$PSScriptRoot/../../../../tests/fixtures/windows-engine/writer.docx").Path
& "$PSScriptRoot\portable.ps1" -Archive "$packages\MoDocs-portable-x64.zip" -Work $Work -Fixture $fixture
$setup = Start-Process "$packages\MoDocs-setup-x64.exe" -ArgumentList "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /DIR=`"$app`" /LOG=`"$evidence\installer.log`"" -Wait -PassThru
if ($setup.ExitCode -ne 0) { throw "Installer failed ($($setup.ExitCode))" }
$group = "MoDocs-R05-$([guid]::NewGuid())"
$disabled = @(Get-NetFirewallProfile | Where-Object Enabled -eq 'False' | Select-Object -ExpandProperty Name)
try {
    if ($disabled) { Set-NetFirewallProfile -Profile $disabled -Enabled True }
    $binaries = @(Get-ChildItem -LiteralPath $app -Recurse -File | Where-Object {
        $_.Extension -eq '.exe' -or $_.Name -eq 'soffice.bin'
    })
    foreach ($binary in $binaries) {
        New-NetFirewallRule -DisplayName "$group $($binary.Name)" -Group $group -Program $binary.FullName `
            -Profile Any -Direction Outbound -Action Block | Out-Null
    }
    $rules = @(Get-NetFirewallRule -PolicyStore ActiveStore -Group $group | Where-Object Enabled -eq 'True')
    if (!$rules.Count -or $rules.Count -ne $binaries.Count) { throw 'Missing active offline rules' }
    "$($rules.Count) outbound block rules for installed executable images" | Tee-Object "$evidence\offline.txt"
    & "$PSScriptRoot\run.ps1" -App $app -Evidence $evidence
} finally {
    Remove-NetFirewallRule -Group $group -ErrorAction SilentlyContinue
    if ($disabled) { Set-NetFirewallProfile -Profile $disabled -Enabled False }
    $uninstall = Start-Process "$app\unins000.exe" -ArgumentList '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART' -Wait -PassThru
    if ($uninstall.ExitCode -ne 0 -or (Test-Path "$app\MoDocs.exe")) { throw 'Uninstall failed' }
}
