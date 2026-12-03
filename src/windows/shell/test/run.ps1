param([Parameter(Mandatory)][string]$App, [Parameter(Mandatory)][string]$Evidence)
$ErrorActionPreference = 'Stop'
$App = [IO.Path]::GetFullPath($App)
$Evidence = [IO.Path]::GetFullPath($Evidence)
$PSNativeCommandUseErrorActionPreference = $true
$repo = (Resolve-Path "$PSScriptRoot\..\..\..\..").Path
New-Item -ItemType Directory -Force $Evidence | Out-Null
$os = Get-CimInstance Win32_OperatingSystem
"$($os.Caption) $($os.Version) $env:PROCESSOR_ARCHITECTURE session $((Get-Process -Id $PID).SessionId)" | Tee-Object "$Evidence\platform.txt"
$csc = "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
$test = Join-Path $App 'MoDocs.GuiSmoke.exe'
& $csc /nologo /platform:x64 /codepage:65001 /target:exe "/out:$test" "/r:$App\MoDocs.exe" /r:System.Drawing.dll /r:System.Windows.Forms.dll /r:System.IO.Compression.dll /r:System.IO.Compression.FileSystem.dll /r:System.Xml.Linq.dll "$PSScriptRoot\GuiSmoke.cs"
try {
    $proc = Start-Process $test -ArgumentList "`"$repo\tests\fixtures\windows-engine`" `"$Evidence`"" -PassThru -NoNewWindow -RedirectStandardOutput "$Evidence\gui.log" -RedirectStandardError "$Evidence\error.log"
    if (!$proc.WaitForExit(150000)) { $proc.Kill(); throw 'GUI test timeout' }
    Get-Content "$Evidence\gui.log","$Evidence\error.log"
    if ($proc.ExitCode -ne 0) { throw "GUI smoke failed ($($proc.ExitCode))" }
} finally { Remove-Item -LiteralPath $test }
