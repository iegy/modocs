param([Parameter(Mandatory)][string]$App, [Parameter(Mandatory)][string]$Evidence)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$App = [IO.Path]::GetFullPath($App); $Evidence = [IO.Path]::GetFullPath($Evidence)
$repo = (Resolve-Path "$PSScriptRoot/../../../../..").Path
New-Item -ItemType Directory -Force $Evidence | Out-Null
$test = Join-Path $App 'MoDocs.GuiSmoke.exe'
& "$env:WINDIR/Microsoft.NET/Framework64/v4.0.30319/csc.exe" /nologo /platform:x64 /codepage:65001 /target:exe "/out:$test" "/r:$App/MoDocs.exe" "/r:$App/Microsoft.Web.WebView2.Core.dll" "/r:$App/Microsoft.Web.WebView2.WinForms.dll" /r:System.Drawing.dll /r:System.Windows.Forms.dll /r:System.IO.Compression.dll /r:System.IO.Compression.FileSystem.dll "$PSScriptRoot\ToolsSmoke.cs"
try {
    $env:MODOCS_TOOLS_TRACE = '1'
    $proc = Start-Process $test -ArgumentList "`"$repo/tests/fixtures`" `"$Evidence`"" -PassThru -NoNewWindow -RedirectStandardOutput "$Evidence/tools.log" -RedirectStandardError "$Evidence/error.log"
    $done = $proc.WaitForExit(600000)
    if (!$done) { $proc.Kill() }
    Get-Content "$Evidence/tools.log", "$Evidence/error.log"
    if (!$done) { throw 'Tool page test timed out' }
    if ($proc.ExitCode -ne 0) { throw "Tool page test failed ($($proc.ExitCode))" }
} finally { Remove-Item -LiteralPath $test }
