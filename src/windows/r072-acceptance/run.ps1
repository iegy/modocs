param([Parameter(Mandatory)][string]$Work, [switch]$OnTestDesktop, [switch]$ServerSmoke)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$Work = [IO.Path]::GetFullPath($Work)
$evidence = Join-Path $Work 'evidence'
if (!$OnTestDesktop) {
    New-Item -ItemType Directory -Path $evidence | Out-Null
    $os = Get-CimInstance Win32_OperatingSystem
    "$($os.Caption) | build $($os.BuildNumber) | x64=$([Environment]::Is64BitProcess)" | Set-Content "$evidence/host.txt"
    if (!$ServerSmoke -or $os.ProductType -eq 1 -or ![Environment]::Is64BitProcess) { throw 'Expected Windows Server x64' }
    Add-Type -Path "$PSScriptRoot/../shell/test/ClientDesktop.cs"
    $exitCode = [ClientDesktop]::Run((Get-Process -Id $PID).Path, $PSCommandPath, $Work, $true)
    if ($exitCode) { throw "R07.2 desktop stage failed ($exitCode)" }
    return
}
$portable = Join-Path $Work 'packages/MoDocs-portable-x64.zip'
$setup = Join-Path $Work 'packages/MoDocs-setup-x64.exe'
$manifest = Get-Content "$Work/packages/SHA256SUMS"
foreach ($package in $portable,$setup) {
    $digest = (Get-FileHash -LiteralPath $package).Hash.ToLowerInvariant()
    $line = "$digest  $([IO.Path]::GetFileName($package))"
    if (@($manifest | Where-Object { $_ -ceq $line }).Count -ne 1) { throw "Package digest mismatch: $package" }
    $line | Add-Content -Encoding ascii "$evidence/SHA256SUMS"
}
7z x $portable "-o$Work/portable" -bso0 -bsp0
$app = Join-Path $Work 'portable/MoDocs'
$csc = "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
$runner = Join-Path $app 'MoDocs.GuiSmoke.exe'
& $csc /nologo /platform:x64 /codepage:65001 /target:exe "/out:$runner" "/r:$app\MoDocs.exe" /r:System.Windows.Forms.dll /r:System.Drawing.dll /r:System.IO.Compression.dll /r:System.IO.Compression.FileSystem.dll (Get-ChildItem "$PSScriptRoot/*.cs").FullName
$fixtures = (Resolve-Path "$PSScriptRoot/../../../tests/fixtures/windows-engine").Path
$failures = @()
foreach ($scenario in 'protected-restore','hybrid-layout','localized-setup') {
    $folder = (New-Item -ItemType Directory -Path "$evidence/$scenario").FullName
    if ($scenario -eq 'protected-restore') {
        New-Item -ItemType Junction -Path "$folder/redirected" -Target $fixtures | Out-Null
    }
    $env:MODOCS_GUI_DIAGNOSTICS = $folder
    $source = if ($scenario -eq 'localized-setup') { $setup } else { $fixtures }
    $process = Start-Process $runner -ArgumentList "$scenario `"$folder`" `"$source`"" -NoNewWindow -PassThru -RedirectStandardOutput "$folder/stdout.log" -RedirectStandardError "$folder/stderr.log"
    try {
        if (!$process.WaitForExit(300000)) { $process.Kill($true); $process.WaitForExit(); $failures += "$scenario timed out" }
        elseif ($process.ExitCode) { $failures += "$scenario exited $($process.ExitCode)" }
        Get-Content "$folder/stdout.log","$folder/stderr.log"
    } finally {
        $process.Dispose()
        if ($scenario -eq 'protected-restore') { [IO.Directory]::Delete("$folder/redirected") }
    }
}
if ($failures.Count) { throw ($failures -join ', ') }
