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
& $csc /nologo /platform:x64 /codepage:65001 /target:exe "/win32manifest:$PSScriptRoot/../shell/shell.manifest" "/out:$runner" "/r:$app\MoDocs.exe" /r:System.Windows.Forms.dll /r:System.Drawing.dll /r:System.Web.Extensions.dll /r:System.IO.Compression.dll /r:System.IO.Compression.FileSystem.dll (Get-ChildItem "$PSScriptRoot/*.cs").FullName
$fixtures = (Resolve-Path "$PSScriptRoot/../../../tests/fixtures/windows-engine").Path
$nativeProbe = Join-Path $PSScriptRoot native_toolbar.py
Add-Type -Path "$PSScriptRoot/DisplayScale.cs"
$allScenarios = 'protected-restore','hybrid-layout','localized-setup','native-hover','scaled-layout'
$scenarios = if ($env:MODOCS_R072_SCENARIOS) { $env:MODOCS_R072_SCENARIOS.Split(',') } else { $allScenarios }
if (@($scenarios | Where-Object { $_ -cnotin ($allScenarios + 'writer-toolbar') }).Count) { throw 'Unknown R07.2 desktop scenario' }
$failures = @()
foreach ($scenario in $scenarios) {
    Write-Output "Starting isolated R07.2 scenario: $scenario"
    $folder = (New-Item -ItemType Directory -Path "$evidence/$scenario").FullName
    if ($scenario -eq 'protected-restore') {
        New-Item -ItemType Junction -Path "$folder/redirected" -Target $fixtures | Out-Null
    }
    $env:MODOCS_GUI_DIAGNOSTICS = $folder
    $source = if ($scenario -eq 'localized-setup') { $setup } else { $fixtures }
    $process = $null
    $scale = $null
    $scaleChanged = $false
    try {
        if ($scenario -eq 'scaled-layout') {
            $scale = [DisplayScale]::Get()
            "Original display scale override: $scale" | Set-Content "$folder/display-scale.txt"
            [DisplayScale]::Increase()
            $scaleChanged = $true
            Start-Sleep -Seconds 2
            "Active display scale override: $([DisplayScale]::Get())" | Add-Content "$folder/display-scale.txt"
        }
        $process = Start-Process $runner -ArgumentList "$scenario `"$folder`" `"$source`" `"$nativeProbe`"" -NoNewWindow -PassThru -RedirectStandardOutput "$folder/stdout.log" -RedirectStandardError "$folder/stderr.log"
        if (!$process.WaitForExit(300000)) { $process.Kill($true); $process.WaitForExit(); $failures += "$scenario timed out" }
        elseif ($process.ExitCode) { $failures += "$scenario exited $($process.ExitCode)" }
        Get-Content "$folder/stdout.log","$folder/stderr.log"
    } catch {
        $_ | Out-String | Set-Content "$folder/harness-error.log"
        Write-Output $_
        $failures += "$scenario harness failure"
    } finally {
        if ($null -ne $process) { $process.Dispose() }
        if ($scaleChanged) { [DisplayScale]::Set($scale) }
        if ($scenario -eq 'protected-restore') { [IO.Directory]::Delete("$folder/redirected") }
    }
}
if ($failures.Count) { throw ($failures -join ', ') }
