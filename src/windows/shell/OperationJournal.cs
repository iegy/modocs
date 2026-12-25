using System;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;
using Microsoft.Win32;

internal sealed class OperationJournal : IDisposable {
    [StructLayout(LayoutKind.Sequential)]
    internal sealed class Memory {
        public uint Length = (uint)Marshal.SizeOf(typeof(Memory)), Load;
        public ulong Total, Available, PageFile, FreePageFile, Virtual, FreeVirtual, Extended;
    }
    [DllImport("kernel32.dll")] static extern bool GlobalMemoryStatusEx([In, Out] Memory memory);
    internal static Memory ReadMemory() {
        var memory = new Memory();
        return GlobalMemoryStatusEx(memory) ? memory : null;
    }
    static readonly string root = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "MoDocs", "Diagnostics");
    readonly string stem = Path.Combine(root, Guid.NewGuid().ToString("N"));
    readonly object gate = new object();
    FileStream marker;
    StreamWriter writer;
    readonly System.Threading.Timer watchdog;
    long pending;
    int alerted;
    volatile bool stopped;

    internal OperationJournal(Form shell) {
        try {
            Directory.CreateDirectory(root);
            marker = new FileStream(stem + ".active", FileMode.CreateNew, FileAccess.ReadWrite, FileShare.None);
            foreach (string old in Directory.GetFiles(root, "*.active")) {
                if (old == stem + ".active") continue;
                try {
                    using (File.Open(old, FileMode.Open, FileAccess.ReadWrite, FileShare.None)) { }
                    File.Delete(old);
                    Write("previous-session abnormal-exit");
                } catch (IOException) { }
            }
            foreach (string log in Directory.GetFiles(root, "*.log").OrderByDescending(File.GetLastWriteTimeUtc).Skip(5)) {
                if (File.Exists(Path.ChangeExtension(log, ".active"))) continue;
                File.Delete(log); File.Delete(log + ".old");
            }
            Write("session start " + Summary());
        } catch (IOException) { } catch (UnauthorizedAccessException) { }
        watchdog = new System.Threading.Timer(delegate {
            if (stopped || !shell.IsHandleCreated || shell.IsDisposed) return;
            long now = Stopwatch.GetTimestamp();
            long sent = Interlocked.CompareExchange(ref pending, now, 0);
            if (sent != 0) {
                if ((now - sent) > 8 * Stopwatch.Frequency && Interlocked.Exchange(ref alerted, 1) == 0) Write("ui unresponsive");
                return;
            }
            try { shell.BeginInvoke((Action)delegate {
                Interlocked.Exchange(ref pending, 0);
                if (Interlocked.Exchange(ref alerted, 0) != 0) Write("ui responsive");
            }); } catch (InvalidOperationException) { }
        }, null, 3000, 3000);
    }
    internal static string Summary() {
        var m = ReadMemory();
        using (var proc = Process.GetCurrentProcess())
            return "version=0.8.0-beta.2 os-build=" + Registry.GetValue(@"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Windows NT\CurrentVersion", "CurrentBuildNumber", "unknown")
                + " cpu=" + Registry.GetValue(@"HKEY_LOCAL_MACHINE\HARDWARE\DESCRIPTION\System\CentralProcessor\0", "ProcessorNameString", "unknown")
                + " logical-cpus=" + Environment.ProcessorCount + " total-MiB=" + (m == null ? 0 : m.Total >> 20)
                + " available-MiB=" + (m == null ? 0 : m.Available >> 20) + " shell-private-MiB=" + (proc.PrivateMemorySize64 >> 20);
    }
    internal void Write(string code) {
        lock (gate) {
            try {
                string log = stem + ".log";
                if (writer != null && writer.BaseStream.Position >= 65536) {
                    writer.Dispose(); writer = null;
                    File.Delete(log + ".old"); File.Move(log, log + ".old");
                }
                if (writer == null) writer = new StreamWriter(new FileStream(log,FileMode.Append,FileAccess.Write,FileShare.ReadWrite)) { AutoFlush = true };
                writer.WriteLine(DateTime.UtcNow.ToString("O") + " " + code);
            } catch (IOException) { } catch (UnauthorizedAccessException) { }
        }
    }
    internal async Task<bool> Track(string operation, Func<Task<bool>> run) {
        var clock = Stopwatch.StartNew();
        Write(operation + " start");
        string result = "failure";
        try { bool ok = await run(); result = ok ? "completed" : "declined-or-failed"; return ok; }
        catch (OperationCanceledException) { result = "cancelled"; throw; }
        finally { Write(operation + " " + result + " duration-ms=" + clock.ElapsedMilliseconds); }
    }
    internal string Report() {
        var report = new StringBuilder(Summary()).AppendLine();
        lock (gate) {
            if (Directory.Exists(root)) foreach (string log in Directory.GetFiles(root, "*.log").OrderByDescending(File.GetLastWriteTimeUtc).Take(4)) {
                report.AppendLine("--- session ---");
                foreach (string file in new[] { log + ".old", log }) {
                    try { if (File.Exists(file)) using (var stream = File.Open(file, FileMode.Open, FileAccess.Read, FileShare.ReadWrite))
                        using (var reader = new StreamReader(stream)) { var chars = new char[66000]; report.Append(chars, 0, reader.ReadBlock(chars, 0, chars.Length)); }
                    } catch (IOException) { }
                }
            }
        }
        return report.ToString();
    }
    public void Dispose() {
        stopped = true; watchdog.Dispose(); Write("session clean-exit");
        lock (gate) { if (writer != null) { writer.Dispose(); writer = null; } }
        if (marker != null) { marker.Dispose(); try { File.Delete(stem + ".active"); } catch (IOException) { } catch (UnauthorizedAccessException) { } }
    }
}
