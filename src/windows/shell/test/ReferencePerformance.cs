using System;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Threading.Tasks;
using System.Windows.Forms;

// A parent Windows job limits the complete test application including nested
// Office/PDF jobs. This constrains application commit; OS RAM stays unchanged.
internal static class ReferencePerformance {
    [StructLayout(LayoutKind.Sequential)]
    struct Limits {
        public long perProcessTime, perJobTime;
        public uint flags;
        public UIntPtr minWS, maxWS;
        public uint activeProcesses;
        public UIntPtr affinity;
        public uint priority, scheduling;
        public ulong readOps, writeOps, otherOps, readBytes, writeBytes, otherBytes;
        public UIntPtr processMemory, jobMemory, peakProcessMemory, peakJobMemory;
    }
    [DllImport("kernel32.dll")] static extern IntPtr CreateJobObject(IntPtr attributes, string name);
    [DllImport("kernel32.dll")] static extern bool SetInformationJobObject(IntPtr job,int info,ref Limits limits,int length);
    [DllImport("kernel32.dll")] static extern bool AssignProcessToJobObject(IntPtr job,IntPtr process);
    static IntPtr job;
    static void Constrain() {
        job = CreateJobObject(IntPtr.Zero,null);
        var limits = new Limits { flags = 0x2200, jobMemory = new UIntPtr(900u * 1024 * 1024) };
        if (job == IntPtr.Zero || !SetInformationJobObject(job,9,ref limits,Marshal.SizeOf(typeof(Limits))) ||
            !AssignProcessToJobObject(job,Process.GetCurrentProcess().Handle)) throw new InvalidOperationException("Reference memory job setup failed");
    }
    static void Require(bool ok,string stage) { if (!ok) throw new InvalidOperationException(stage); }
    static void Sample(string csv,string scenario,long elapsed) {
        Performance.Sample(csv,scenario,elapsed,Path.Combine(Path.GetDirectoryName(csv),"process-samples.csv"));
    }
    static async Task Open(Shell shell,string csv,string scenario,string path) {
        var clock = Stopwatch.StartNew();
        Require(await shell.OpenDocument(path),scenario + " " + shell.LastError);
        Sample(csv,scenario,clock.ElapsedMilliseconds);
        if (shell.Current.OpeningTimes != null) File.AppendAllText(Path.Combine(Path.GetDirectoryName(csv),"open-stages.csv"),
            scenario + "," + shell.Current.OpeningTimes + Environment.NewLine);
    }
    [STAThread] static int Main(string[] args) {
        bool constrained = args[2] == "constrained";
        if (constrained) Constrain();
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        var shell = new Shell(uri => {}, constrained ? "low" : null);
        var fixture = args[1];
        string writer = Path.Combine(fixture,"writer.docx"), csv = args[0];
        int exit = 0;
        shell.Shown += async delegate {
            try {
                Require(shell.LowMemory,"Low-memory mode was not selected");
                Sample(csv,"shell_ready",(long)(DateTime.Now - Process.GetCurrentProcess().StartTime).TotalMilliseconds);
                await Task.Delay(250);
                Sample(csv,"idle",0);
                await Open(shell,csv,"first_writer",writer);
                Require(await shell.CloseDocument(shell.Current),"Close first Writer");
                await Open(shell,csv,"warm_writer",writer);
                var first = shell.Current;
                await Open(shell,csv,"two_office_tabs",Path.Combine(fixture,"calc.xlsx"));
                var second = shell.Current;
                Require(first.SharedHost != null && first.SharedHost == second.SharedHost && first.Editor != second.Editor,"Independent controllers must lease one service");
                var secondController = second.Editor;
                Require(await shell.CloseDocument(second), "Close shared Calc frame");
                Require(secondController.IsDisconnected && !first.Editor.IsDisconnected,
                    "Release the idle Calc controller while Writer retains the shared engine");
                Sample(csv, "after_secondary_close", 0);
                Require(await shell.CloseDocument(first), "Close shared Writer frame");
                string pdf = Path.GetFullPath(Path.Combine(fixture,"..","pdf","bilingual.pdf"));
                await Open(shell,csv,"small_pdf",pdf);
                Require(await shell.CloseDocument(shell.Current),"Close PDF");
                await Open(shell,csv,"small_image",Path.Combine(fixture,"original.png"));
                Require(await shell.CloseDocument(shell.Current),"Close image");
                if (args[3] == "1") {
                    await Task.Delay(37000);
                    Sample(csv,"after_idle_release",0);
                    Require(shell.OfficePoolEmpty,"Idle service retained");
                }
            } catch (Exception ex) { Console.Error.WriteLine(ex); exit = 1; }
            shell.Close();
        };
        Application.Run(shell);
        return exit;
    }
}
