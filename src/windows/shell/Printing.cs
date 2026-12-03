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
    // A GUI-subsystem child can start without a usable console input stream.
    // Watch the launching process object even while a printer driver blocks its STA.
    internal static int RunPrinter(string path, bool preview, int parentId, long parentStarted) {
        try {
            var owner = Process.GetProcessById(parentId);
            if (owner.Handle == IntPtr.Zero || owner.StartTime.ToUniversalTime().ToFileTimeUtc() != parentStarted) { owner.Dispose(); return 4; }
            var watcher = new Thread(delegate() {
                using (owner) {
                    try { owner.WaitForExit(); } finally { Environment.Exit(4); }
                }
            }) { IsBackground = true };
            watcher.Start();
        } catch (ArgumentException) { return 4; }
        catch (InvalidOperationException) { return 4; }
        catch (System.ComponentModel.Win32Exception) { return 4; }
        try {
            using (var document = new PdfPrintDocument(path, "MoDocs")) {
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

    internal TimeSpan PrintDeadline = TimeSpan.FromMinutes(3);
    internal static ProcessStartInfo PrinterStartInfo(string path, bool preview) {
        using (var owner = Process.GetCurrentProcess()) {
            string arguments = String.Format(System.Globalization.CultureInfo.InvariantCulture, "{0} \"{1}\" {2} {3}",
                preview ? "--preview-snapshot" : "--print-snapshot", path, owner.Id, owner.StartTime.ToUniversalTime().ToFileTimeUtc());
            return new ProcessStartInfo(typeof(Shell).Assembly.Location, arguments) { UseShellExecute = false };
        }
    }
    internal Func<string,bool,ProcessStartInfo> PrintLauncher = PrinterStartInfo;
    async Task RunPrintProcess(DocumentTab tab, string path, bool preview, CancellationToken token) {
        token.ThrowIfCancellationRequested();
        using (var child = new Process { StartInfo = PrintLauncher(path,preview), EnableRaisingEvents = true })
        using (var deadline = CancellationTokenSource.CreateLinkedTokenSource(token)) {
            var exited = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
            child.Exited += delegate { exited.TrySetResult(true); };
            child.Start();
            tab.PrintProcess = child;
            deadline.CancelAfter(PrintDeadline);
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
            if (child.ExitCode == 4) throw new IOException("PrintParentLost");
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
                await RunPrintProcess(tab, path, preview, cancel.Token);
                outcome = "completed";
            } catch (OperationCanceledException) { outcome = "cancelled"; }
            catch (Exception ex) { Error(ex); }
            finally {
                tab.PrintProcess = null;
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
