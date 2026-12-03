using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading.Tasks;
using System.Windows.Forms;

// Build against each package separately. Both receive identical fixtures and code.
internal static class Performance
{
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    struct ProcessEntry {
        public uint size, use, pid;
        public UIntPtr heap;
        public uint module, threads, parent;
        public int priority;
        public uint flags;
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 260)] public string name;
    }
    [DllImport("kernel32.dll")] static extern IntPtr CreateToolhelp32Snapshot(uint flags, uint pid);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode)] static extern bool Process32First(IntPtr handle, ref ProcessEntry entry);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode)] static extern bool Process32Next(IntPtr handle, ref ProcessEntry entry);
    [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr handle);

    internal static void Sample(string csv, string kind, long elapsed, string details = null) {
        var processes = new Dictionary<uint,ProcessEntry>();
        IntPtr snapshot = CreateToolhelp32Snapshot(2, 0);
        if (snapshot == new IntPtr(-1)) throw new InvalidOperationException("Process snapshot failed");
        try {
            var entry = new ProcessEntry { size = (uint)Marshal.SizeOf(typeof(ProcessEntry)) };
            if (!Process32First(snapshot, ref entry)) throw new InvalidOperationException("Process enumeration failed");
            do { processes[entry.pid] = entry; } while (Process32Next(snapshot, ref entry));
        } finally { CloseHandle(snapshot); }
        uint root = (uint)Process.GetCurrentProcess().Id;
        long memory = 0, cpu = 0;
        int count = 0;
        var rows = details == null ? null : new StringBuilder();
        foreach (var entry in processes.Values) {
            uint ancestor = entry.pid;
            var visited = new HashSet<uint>();
            ProcessEntry parent;
            while (ancestor != root && visited.Add(ancestor) && processes.TryGetValue(ancestor,out parent))
                ancestor = parent.parent;
            if (ancestor != root) continue;
            using (var process = Process.GetProcessById((int)entry.pid)) {
                long privateBytes = process.PrivateMemorySize64;
                long cpuMilliseconds = (long)process.TotalProcessorTime.TotalMilliseconds;
                memory += privateBytes;
                cpu += cpuMilliseconds;
                count++;
                if (rows != null) rows.AppendFormat(CultureInfo.InvariantCulture,
                    "{0},{1},{2},\"{3}\",{4},{5}\r\n",kind,entry.pid,entry.parent,
                    entry.name.Replace("\"","\"\""),privateBytes,cpuMilliseconds);
            }
        }
        File.AppendAllText(csv, String.Format(CultureInfo.InvariantCulture,"{0},{1},{2},{3},{4}\r\n",kind,elapsed,memory,cpu,count));
        if (rows != null) File.AppendAllText(details,rows.ToString());
    }

    [STAThread] static int Main(string[] args) {
        var launch = Stopwatch.StartNew();
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        var shell = new Shell();
        int exit = 0;
        shell.Shown += async delegate {
            try {
                Sample(args[0],"home",launch.ElapsedMilliseconds);
                for (int i = 0; i < 2; i++) {
                    var clock = Stopwatch.StartNew();
                    if (!await shell.OpenDocument(args[1])) throw new IOException("Open failed");
                    Sample(args[0],i == 0 ? "first_open" : "warm_open",clock.ElapsedMilliseconds);
                    if (!await shell.CloseDocument(shell.Current)) throw new IOException("Close failed");
                }
            } catch (Exception ex) { Console.Error.WriteLine(ex); exit = 1; }
            shell.Close();
        };
        Application.Run(shell);
        return exit;
    }
}
