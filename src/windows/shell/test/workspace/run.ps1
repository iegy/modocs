param([Parameter(Mandatory)][string]$App, [Parameter(Mandatory)][string]$Evidence, [switch]$TemplateOnly, [switch]$MixedOnly, [switch]$WriterOnly)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
New-Item -ItemType Directory -Force $Evidence | Out-Null
if ($TemplateOnly) {
    $program = Join-Path $App 'runtime/program'
    $pythonCore = @(Get-ChildItem $program -Directory -Filter 'python-core-*')
    if ($pythonCore.Count -ne 1) { throw 'Missing unique app-local Python runtime' }
    $start = [Diagnostics.ProcessStartInfo]::new((Join-Path $pythonCore[0].FullName 'bin/python.exe'))
    $start.UseShellExecute = $false
    $start.WorkingDirectory = $program
    $start.Environment['PYTHONHOME'] = $pythonCore[0].FullName
    $start.Environment['PYTHONPATH'] = $program
    $start.Environment['UNO_PATH'] = $program
    $start.Environment['URE_BOOTSTRAP'] = "vnd.sun.star.pathname:$(Join-Path $program 'fundamental.ini')"
    $start.Environment['PATH'] = "$program;$env:PATH"
    foreach ($arg in '-B','-s',"$PSScriptRoot/frame_close_test.py",(Join-Path $App 'controller')) {
        $start.ArgumentList.Add($arg)
    }
    $guards = [Diagnostics.Process]::Start($start)
    try {
        if (!$guards.WaitForExit(30000)) { $guards.Kill($true); throw 'Frame close guard tests timed out' }
        if ($guards.ExitCode -ne 0) { throw "Frame close guard tests failed ($($guards.ExitCode))" }
    } finally { $guards.Dispose() }
}
$runner = Join-Path $App 'MoDocs.GuiSmoke.exe'
$csc = "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
& $csc /nologo /platform:x64 /codepage:65001 /target:exe "/out:$runner" "/r:$App\MoDocs.exe" /r:System.Windows.Forms.dll /r:System.Drawing.dll /r:Accessibility.dll /r:System.Security.dll /r:System.IO.Compression.dll /r:System.IO.Compression.FileSystem.dll /r:System.Xml.Linq.dll "$PSScriptRoot\WorkspaceSmoke.cs"
$fixtures = (Resolve-Path "$PSScriptRoot/../../../../../tests/fixtures/windows-engine").Path
$phases = if ($WriterOnly) { 'writer' } elseif ($MixedOnly) { "mixed" } elseif ($TemplateOnly) { 'immediate-close','template-close' } else { 'workspace','restart' }
$previousTrace = $env:MODOCS_GUI_DIAGNOSTICS
try {
    foreach ($phase in $phases) {
        if ($phase -eq 'immediate-close') { Remove-Item Env:MODOCS_GUI_DIAGNOSTICS -ErrorAction SilentlyContinue }
        else { $env:MODOCS_GUI_DIAGNOSTICS = $Evidence }
        $started = Get-Date
        $process = Start-Process $runner -ArgumentList "$phase `"$Evidence`" `"$fixtures`"" -NoNewWindow -PassThru -RedirectStandardOutput "$Evidence/$phase.log" -RedirectStandardError "$Evidence/$phase-error.log"
        $completed = $process.WaitForExit($(if ($MixedOnly) { 300000 } else { 150000 }))
        if (!$completed) { $process.Kill($true); $process.WaitForExit() }
        if (Test-Path "$Evidence/engine.jsonl") { Get-Content "$Evidence/engine.jsonl" }
        if (!$completed) { Get-Content "$Evidence/$phase.log","$Evidence/$phase-error.log"; throw "$phase timed out" }
        Get-Content "$Evidence/$phase.log","$Evidence/$phase-error.log"
        if ($process.ExitCode -ne 0) {
            $errors = Get-WinEvent -FilterHashtable @{LogName='Application'; Id=1000; StartTime=$started} -ErrorAction SilentlyContinue
            foreach ($event in $errors) {
                $fields = @{}
                foreach ($entry in ([xml]$event.ToXml()).Event.EventData.Data) { $fields[$entry.Name] = $entry.'#text' }
                if ($fields.AppName -in 'soffice.bin','soffice.exe') {
                    "Windows application error: $($fields.AppName) module=$($fields.ModuleName) code=$($fields.ExceptionCode) offset=$($fields.FaultingOffset)" |
                        Tee-Object -Append "$Evidence/native-error.log"
                }
            }
            throw "$phase failed ($($process.ExitCode))"
        }
    }
} finally {
    $env:MODOCS_GUI_DIAGNOSTICS = $previousTrace
    Remove-Item -LiteralPath $runner
}
