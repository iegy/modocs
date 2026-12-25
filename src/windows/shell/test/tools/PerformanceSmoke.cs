using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using System.Linq;
using System.Management;
using System.Runtime.InteropServices;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;

// Raw speed and memory figures of the tool pages. A server in CI is not the owner's reference PC, so only clear regressions fail here.
static partial class ToolsSmoke
{
    [DllImport("user32.dll")] static extern int GetGuiResources(IntPtr process, int kind);

    static List<int> Family() {
        var parents = new Dictionary<int, int>();
        using (var search = new ManagementObjectSearcher("SELECT ProcessId, ParentProcessId FROM Win32_Process")) foreach (ManagementObject row in search.Get()) parents[Convert.ToInt32(row["ProcessId"])] = Convert.ToInt32(row["ParentProcessId"]);
        var family = new List<int> { Process.GetCurrentProcess().Id };
        for (int i = 0; i < family.Count; i++) family.AddRange(parents.Where(p => p.Value == family[i] && !family.Contains(p.Key)).Select(p => p.Key));
        return family;
    }
    static double Memory(string what) {
        GC.Collect(); GC.WaitForPendingFinalizers(); GC.Collect();
        double total = 0; var parts = new List<string>();
        foreach (int id in Family()) try { using (var p = Process.GetProcessById(id)) { double mb = p.PrivateMemorySize64 / 1048576.0; total += mb; parts.Add(p.ProcessName + " " + mb.ToString("0")); } } catch (ArgumentException) { } catch (InvalidOperationException) { }
        using (var own = Process.GetCurrentProcess()) Note("memory", what, total, "MB private; " + String.Join(", ", parts) + "; GDI " + GetGuiResources(own.Handle, 0) + ", USER " + GetGuiResources(own.Handle, 1) + ", handles " + own.HandleCount);
        return total;
    }
    static void Note(string kind, string what, double value, string unit) { string line = kind + "\t" + what + "\t" + value.ToString("0.0", System.Globalization.CultureInfo.InvariantCulture) + "\t" + unit; timings.Add(line); Console.WriteLine(line); }

    // Asks the interface thread to answer every 25 ms and remembers how long it took.
    sealed class Pulse : IDisposable
    {
        readonly List<double> waits = new List<double>(); readonly string what; volatile bool on = true; readonly Thread thread;
        internal Pulse(string what) {
            this.what = what;
            thread = new Thread(delegate() { while (on) { var clock = Stopwatch.StartNew(); try { shell.EndInvoke(shell.BeginInvoke((Action)delegate { })); } catch (InvalidOperationException) { return; } lock (waits) waits.Add(clock.Elapsed.TotalMilliseconds); Thread.Sleep(25); } }) { IsBackground = true };
            thread.Start();
        }
        internal double Worst;
        public void Dispose() { on = false; double[] all; lock (waits) all = waits.OrderBy(w => w).ToArray(); if (all.Length == 0) return; Worst = all.Last(); Note("interface", what, all[(int)(all.Length * 0.95)], "ms p95; worst " + all.Last().ToString("0") + " ms of " + all.Length + " checks"); }
    }

    static async Task Repeat(string what, int times, Func<Task> run) {
        var all = new List<double>();
        for (int i = 0; i < times; i++) { var clock = Stopwatch.StartNew(); await run(); all.Add(clock.Elapsed.TotalMilliseconds); }
        all.Sort(); Note("time", what, all[all.Count / 2], "ms median; p95 " + all[(int)(all.Count * 0.95)].ToString("0") + "; best " + all[0].ToString("0") + "; " + times + " runs");
    }
    // Page() waits in fixed steps for a person's eyes; this one returns as soon as the page is ready.
    static async Task<ToolPage> Quick(string name, params string[] files) {
        var page = shell.ShowToolPage(name, files).Page; await Task.Yield();
        for (int i = 0; i < 6000 && (page.Working || i < 2); i++) await Task.Delay(10);
        return page;
    }

    static async Task Performance(string fixtures) {
        shell.Location = Point.Empty; shell.Size = new Size(1280, 860);
        Note("time", "start to usable window", (DateTime.Now - Process.GetCurrentProcess().StartTime).TotalMilliseconds, "ms, one cold run");
        await Task.Delay(3000); double idle = Memory("empty workspace");
        var clock = Stopwatch.StartNew(); await Quick("toolbox"); Note("time", "first tool page, cold", clock.ElapsedMilliseconds, "ms"); await Close();
        await Repeat("tool page, warm", 20, async delegate { await Quick("toolbox"); await shell.CloseDocument(shell.Current); });
        double ready = Memory("after the tool service started");
        using (var cpu = Process.GetCurrentProcess()) { var before = cpu.TotalProcessorTime; await Task.Delay(20000); cpu.Refresh(); Note("cpu", "idle for 20 s", (cpu.TotalProcessorTime - before).TotalMilliseconds / 200, "% of one core"); }

        // 100 pages of noise that does not compress: a 100 MB file.
        string folder = Directory.CreateDirectory(Path.Combine(work, "big")).FullName; var dice = new Random(9);
        var pictures = new List<string>();
        for (int n = 0; n < 100; n++) using (var image = new Bitmap(900, 1270, PixelFormat.Format24bppRgb)) {
            var data = image.LockBits(new Rectangle(0, 0, 900, 1270), ImageLockMode.WriteOnly, image.PixelFormat); var noise = new byte[data.Stride * 1270]; dice.NextBytes(noise); Marshal.Copy(noise, 0, data.Scan0, noise.Length); image.UnlockBits(data);
            var codec = ImageCodecInfo.GetImageEncoders().First(c => c.MimeType == "image/jpeg"); var how = new EncoderParameters(1); how.Param[0] = new EncoderParameter(Encoder.Quality, 72L);
            string file = Path.Combine(folder, n.ToString("000") + ".jpg"); image.Save(file, codec, how); pictures.Add(file);
        }
        string big;
        using (new Pulse("while joining 100 pictures")) { clock = Stopwatch.StartNew(); var page = (ToolboxPage)await Quick("pdf.images_to_pdf", pictures.ToArray()); await page.Run(); big = page.Results[0].Text("output"); Note("time", "100 pictures to one PDF", clock.ElapsedMilliseconds, "ms; " + (new FileInfo(big).Length / 1048576) + " MB"); await Close(); }
        using (new Pulse("while opening the big PDF for editing")) { clock = Stopwatch.StartNew(); await Quick("pdfedit", big); Note("time", "big PDF ready to edit with 100 thumbnails", clock.ElapsedMilliseconds, "ms"); }
        Memory("with the big PDF open"); Shot("big-pdf"); await Close();
        using (new Pulse("while viewing the big PDF")) { clock = Stopwatch.StartNew(); Require(await shell.OpenDocument(big), "the big PDF opens"); Note("time", "big PDF in the reader", clock.ElapsedMilliseconds, "ms"); await Task.Delay(1500); } await Close();
        using (new Pulse("while compressing the big PDF")) { clock = Stopwatch.StartNew(); var page = (ToolboxPage)await Quick("pdf.compress", big); await page.Run(); Require(page.Results != null, "compress: " + Status(page)); Note("time", "compress the big PDF", clock.ElapsedMilliseconds, "ms"); await Close(); }

        string small = Path.Combine(fixtures, "pdf", "bilingual.pdf"), text = Path.Combine(work, "note.txt"); File.WriteAllText(text, "one\r\n");
        string[] names = { "toolbox", "pdfedit", "text", "vault", "versions", "compare", "automation", "rename", "find", "archive" };
        Func<Task> round = async delegate { foreach (string name in names) { await Quick(name, name == "pdfedit" ? new[] { small } : name == "text" || name == "versions" ? new[] { text } : new string[0]); await shell.CloseDocument(shell.Current); } };
        foreach (string name in names) {
            string[] with = name == "pdfedit" ? new[] { small } : name == "text" || name == "versions" ? new[] { text } : new string[0];
            using (new Pulse("opening and closing " + name)) for (int i = 0; i < 5; i++) { await Quick(name, with); await Task.Delay(60); await shell.CloseDocument(shell.Current); await Task.Delay(60); }
        }
        for (int i = 0; i < 5; i++) await round();
        double first = Memory("after 50 pages opened and closed"); int gdi, user; using (var own = Process.GetCurrentProcess()) { gdi = GetGuiResources(own.Handle, 0); user = GetGuiResources(own.Handle, 1); }
        int minutes = Convert.ToInt32(Environment.GetEnvironmentVariable("MODOCS_SOAK_MINUTES") ?? "10"), rounds = 0; clock = Stopwatch.StartNew();
        using (new Pulse("during the long run")) while (clock.Elapsed.TotalMinutes < minutes) { await round(); if (++rounds % 25 == 0) Memory("after " + rounds * names.Length + " more pages"); }
        double last = Memory("end of a " + minutes + " minute run, " + rounds * names.Length + " pages");
        using (var own = Process.GetCurrentProcess()) {
            Require(GetGuiResources(own.Handle, 0) < gdi + 60, "no drawing handles are lost"); Require(GetGuiResources(own.Handle, 1) < user + 60, "no window handles are lost");
        }
        Require(last < first + 60, "memory does not keep growing: " + first.ToString("0") + " to " + last.ToString("0") + " MB");
        Require(idle < 250, "an empty workspace stays under 250 MB"); Require(ready < 400, "the tool service stays small");
        File.WriteAllLines(Path.Combine(evidence, "performance.tsv"), timings);
    }
}
