param([Parameter(Mandatory)][string]$App, [Parameter(Mandatory)][string]$Evidence,
      [ValidateSet("integrated","insert","close","clear","history")][string]$Scenario = "integrated")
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
& $csc /nologo /platform:x64 /codepage:65001 /target:exe "/out:$test" "/r:$App\MoDocs.exe" /r:System.Security.dll /r:System.Drawing.dll /r:System.Windows.Forms.dll /r:System.IO.Compression.dll /r:System.IO.Compression.FileSystem.dll /r:System.Xml.Linq.dll "$PSScriptRoot\GuiSmoke.cs" "$PSScriptRoot\NativeKeyboard.cs"
try {
    $priorTrace = $env:MODOCS_GUI_DIAGNOSTICS
    $env:MODOCS_GUI_DIAGNOSTICS = $Evidence
    $proc = Start-Process $test -ArgumentList "`"$repo\tests\fixtures\windows-engine`" `"$Evidence`" $Scenario" -PassThru -NoNewWindow -RedirectStandardOutput "$Evidence\gui.log" -RedirectStandardError "$Evidence\error.log"
    if (!$proc.WaitForExit(150000)) {
        try {
            Add-Type -AssemblyName System.Windows.Forms
            Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class TimeoutWindow {
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr hwnd, out uint pid);
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr hwnd, out System.Drawing.Rectangle rect);
}
'@ -ReferencedAssemblies System.Drawing.Primitives
            $foreground = [TimeoutWindow]::GetForegroundWindow()
            [uint32]$ownerPid = 0
            [void][TimeoutWindow]::GetWindowThreadProcessId($foreground, [ref]$ownerPid)
            $bounds = [Drawing.Rectangle]::Empty
            if ($ownerPid -eq $proc.Id -and [TimeoutWindow]::GetWindowRect($foreground, [ref]$bounds)) {
                $size = [Drawing.Size]::new($bounds.Width - $bounds.X, $bounds.Height - $bounds.Y)
                $shot = [Drawing.Bitmap]::new($size.Width, $size.Height)
                $g = [Drawing.Graphics]::FromImage($shot)
                try { $g.CopyFromScreen($bounds.Location, [Drawing.Point]::Empty, $size); $shot.Save("$Evidence/timeout.png") }
                finally { $g.Dispose(); $shot.Dispose() }
            }
        } finally {
            $proc.Kill()
            Get-Content "$Evidence/gui.log","$Evidence/error.log"
        }
        throw 'GUI test timeout'
    }
    Get-Content "$Evidence\gui.log","$Evidence\error.log"
    if ($proc.ExitCode -ne 0) { throw "GUI smoke failed ($($proc.ExitCode))" }
    # A service that is cut off while the window closes, such as the one keeping a version, leaves an error just before the end.
    $ending = Get-ChildItem "$env:LOCALAPPDATA/MoDocs/Diagnostics" -Filter *.log | Sort-Object LastWriteTime | Select-Object -Last 1 | Get-Content -Tail 2
    if ($ending -match ' error ') { throw "An error was recorded while closing: $ending" }
} finally { $env:MODOCS_GUI_DIAGNOSTICS = $priorTrace
    # Windows can hold a program for a moment after it ends.
    foreach ($try in 1..20) { try { Remove-Item -LiteralPath $test; break } catch { if ($try -eq 20) { throw }; Start-Sleep -Milliseconds 500 } }
}
