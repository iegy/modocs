param([Parameter(Mandatory)][string]$Work)
$ErrorActionPreference = 'Stop'
$Work = [IO.Path]::GetFullPath($Work)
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
try {
    & "$PSScriptRoot\run.ps1" -App $app -Evidence $evidence
} finally {
    $uninstall = Start-Process "$app\unins000.exe" -ArgumentList '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART' -Wait -PassThru
    if ($uninstall.ExitCode -ne 0 -or (Test-Path "$app\MoDocs.exe")) { throw 'Uninstall failed' }
}
