param([string]$Archive, [string]$Work, [string]$Fixture)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$dest = Join-Path $Work 'portable'
7z x $Archive "-o$dest" -bso0 -bsp0
Add-Type -TypeDefinition @'
using System;
using System.Diagnostics;
using System.Runtime.InteropServices;
public class NativeTab {
    delegate bool Visitor(IntPtr window, IntPtr unused);
    [DllImport("user32.dll")] static extern bool EnumChildWindows(IntPtr parent, Visitor visit, IntPtr unused);
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr window, out uint process);
    [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr window);
    public static bool VisibleOffice(IntPtr parent) {
        bool found = false;
        EnumChildWindows(parent, delegate(IntPtr hwnd, IntPtr unused) {
            uint pid; GetWindowThreadProcessId(hwnd, out pid);
            try { if (IsWindowVisible(hwnd) && Process.GetProcessById((int)pid).ProcessName.StartsWith("soffice", StringComparison.OrdinalIgnoreCase)) found = true; }
            catch (ArgumentException) {}
            return !found;
        }, IntPtr.Zero);
        return found;
    }
}
'@
$app = Start-Process "$dest\MoDocs\MoDocs.exe" -ArgumentList "`"$Fixture`"" -PassThru
try {
    $deadline = [DateTime]::UtcNow.AddSeconds(80)
    do {
        Start-Sleep -Milliseconds 200
        $app.Refresh()
        if ($app.HasExited) { throw 'Portable EXE exited before document attachment' }
        $embedded = $app.MainWindowHandle -ne 0 -and [NativeTab]::VisibleOffice($app.MainWindowHandle)
    } until ($embedded -or [DateTime]::UtcNow -ge $deadline)
    if (!$embedded) { throw 'Portable EXE did not attach a visible office child' }
    "Embedded HWND found; requesting close. Title: $($app.MainWindowTitle)" | Tee-Object "$Work\gui\portable.txt"
    if (!$app.CloseMainWindow()) { throw 'Portable EXE did not accept WM_CLOSE' }
    if (!$app.WaitForExit(45000)) {
        $app.Refresh()
        throw "Portable EXE still running after WM_CLOSE. Title: $($app.MainWindowTitle)"
    }
    if ($app.ExitCode -ne 0) { throw "Portable EXE exited with $($app.ExitCode)" }
    'Portable EXE opened the fixture from argv with a visible Office descendant and closed cleanly.' | Tee-Object "$Work\gui\portable.txt"
} finally {
    if (!$app.HasExited) { $app.Kill(); $app.WaitForExit() }
}
