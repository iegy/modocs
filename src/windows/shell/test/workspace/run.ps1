param([Parameter(Mandatory)][string]$App, [Parameter(Mandatory)][string]$Evidence, [switch]$TemplateOnly)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
New-Item -ItemType Directory -Force $Evidence | Out-Null
$runner = Join-Path $App 'MoDocs.GuiSmoke.exe'
$csc = "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
& $csc /nologo /platform:x64 /codepage:65001 /target:exe "/out:$runner" "/r:$App\MoDocs.exe" /r:System.Windows.Forms.dll /r:System.Drawing.dll /r:Accessibility.dll /r:System.IO.Compression.dll /r:System.IO.Compression.FileSystem.dll /r:System.Xml.Linq.dll "$PSScriptRoot\WorkspaceSmoke.cs"
$phases = if ($TemplateOnly) { 'immediate-close','template-close' } else { 'workspace','restart' }
$previousTrace = $env:MODOCS_GUI_DIAGNOSTICS
try {
    foreach ($phase in $phases) {
        if ($phase -eq 'immediate-close') { Remove-Item Env:MODOCS_GUI_DIAGNOSTICS -ErrorAction SilentlyContinue }
        else { $env:MODOCS_GUI_DIAGNOSTICS = $Evidence }
        $process = Start-Process $runner -ArgumentList "$phase `"$Evidence`"" -NoNewWindow -PassThru -RedirectStandardOutput "$Evidence/$phase.log" -RedirectStandardError "$Evidence/$phase-error.log"
        $completed = $process.WaitForExit(150000)
        if (!$completed) { $process.Kill($true); $process.WaitForExit() }
        if (Test-Path "$Evidence/engine.jsonl") { Get-Content "$Evidence/engine.jsonl" }
        if (!$completed) { Get-Content "$Evidence/$phase.log","$Evidence/$phase-error.log"; throw "$phase timed out" }
        Get-Content "$Evidence/$phase.log","$Evidence/$phase-error.log"
        if ($process.ExitCode -ne 0) { throw "$phase failed ($($process.ExitCode))" }
    }
} finally {
    $env:MODOCS_GUI_DIAGNOSTICS = $previousTrace
    Remove-Item -LiteralPath $runner
}
