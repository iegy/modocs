using System;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Printing;
using System.IO;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;

internal sealed partial class Shell
{
    internal static PrintDocument CreatePrintDocument(EditorBridge renderer, string path, string title) {
        var document = new PrintDocument();
        document.DocumentName = title;
        int page = 0;
        document.BeginPrint += delegate { page = 0; };
        document.PrintPage += delegate(object sender, PrintPageEventArgs e) {
            var result = renderer.Call(new { path, page, zoom = 150 }).GetAwaiter().GetResult();
            using (var bitmap = new Bitmap(Path.Combine(renderer.Session, "page.bmp"))) {
                var bounds = e.MarginBounds;
                float scale = Math.Min((float)bounds.Width / bitmap.Width, (float)bounds.Height / bitmap.Height);
                e.Graphics.DrawImage(bitmap, bounds.Left, bounds.Top, bitmap.Width * scale, bitmap.Height * scale);
            }
            e.HasMorePages = ++page < Convert.ToInt32(result["pages"]);
        };
        return document;
    }

    // Only the helper enters a printer driver's message loop. Its stdin closes
    // if the shell dies, including while the driver is blocked on its STA.
    internal static int RunPrinter(string path, bool preview) {
        var parent = new Thread(delegate() {
            try { Console.OpenStandardInput().ReadByte(); } finally { Environment.Exit(2); }
        }) { IsBackground = true };
        parent.Start();
        try {
            using (var renderer = new EditorBridge("pdf_view.py"))
            using (var document = CreatePrintDocument(renderer, path, "MoDocs")) {
                if (preview) {
                    using (var dialog = new PrintPreviewDialog { Document = document, Width = 900, Height = 700 }) dialog.ShowDialog();
                } else {
                    if (!document.PrinterSettings.IsValid) return 3;
                    using (var dialog = new PrintDialog { Document = document, UseEXDialog = true }) {
                        if (dialog.ShowDialog() != DialogResult.OK) return 2;
                        document.Print();
                    }
                }
            }
            return 0;
        } catch (Exception) { return 1; }
    }

    static async Task RunPrintProcess(string path, bool preview, CancellationToken token) {
        token.ThrowIfCancellationRequested();
        var start = new ProcessStartInfo(typeof(Shell).Assembly.Location,
            (preview ? "--preview-snapshot" : "--print-snapshot") + " \"" + path + "\"") {
            UseShellExecute = false, RedirectStandardInput = true
        };
        using (var child = new Process { StartInfo = start, EnableRaisingEvents = true })
        using (var deadline = CancellationTokenSource.CreateLinkedTokenSource(token)) {
            var exited = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
            child.Exited += delegate { exited.TrySetResult(true); };
            child.Start();
            deadline.CancelAfter(TimeSpan.FromMinutes(3));
            using (deadline.Token.Register(delegate { exited.TrySetResult(false); })) {
                if (!await exited.Task) {
                    try { if (!child.HasExited) child.Kill(); } catch (InvalidOperationException) { }
                    await Task.Run(() => child.WaitForExit(3000));
                    token.ThrowIfCancellationRequested();
                    throw new TimeoutException("PrintTimeout");
                }
            }
            if (child.ExitCode == 2) throw new OperationCanceledException();
            if (child.ExitCode == 3) throw new IOException("PrinterUnavailable");
            if (child.ExitCode != 0) throw new IOException("PrinterFailed");
        }
    }

    internal async Task PrintTab(DocumentTab tab, bool preview) {
        if (tab == null) return;
        if (tab.PrintCancel != null) { tab.PrintCancel.Cancel(); return; }
        if (tab.Busy || tab.ImageView != null) return;
        string operation = preview ? "print-preview" : "print";
        var clock = Stopwatch.StartNew();
        string outcome = "failure";
        journal.Write(operation + " start");
        string folder = null;
        using (var cancel = new CancellationTokenSource()) {
            var finished = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
            tab.PrintFinished = finished.Task;
            tab.PrintCancel = cancel;
            tab.Busy = true;
            tab.Surface.Enabled = false;
            RefreshUI();
            try {
                folder = EditorBridge.PrivateFolder("modocs-print-");
                string path = Path.Combine(folder, "print.pdf");
                try {
                    if (tab.PdfView != null) await Task.Run(() => File.Copy(tab.PdfView.Snapshot, path));
                    else await tab.Editor.Call(new { cmd = "export_pdf", tab = tab.Id, path });
                } finally {
                    tab.Busy = false;
                    tab.Surface.Enabled = true;
                    RefreshUI();
                }
                journal.Write(operation + " snapshot-ready duration-ms=" + clock.ElapsedMilliseconds);
                await RunPrintProcess(path, preview, cancel.Token);
                outcome = "completed";
            } catch (OperationCanceledException) { outcome = "cancelled"; }
            catch (Exception ex) { Error(ex); }
            finally {
                tab.PrintCancel = null;
                if (tab.Busy && folder == null) { tab.Busy = false; tab.Surface.Enabled = true; }
                try { if (folder != null) Directory.Delete(folder, true); }
                catch (IOException ex) { RecordError(ex); }
                catch (UnauthorizedAccessException ex) { RecordError(ex); }
                journal.Write(operation + " " + outcome + " duration-ms=" + clock.ElapsedMilliseconds);
                finished.TrySetResult(true);
                if (!IsDisposed) { RefreshUI(); ShowLastError(); }
            }
        }
    }
}
