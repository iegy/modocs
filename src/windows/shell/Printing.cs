using System;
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

    // Keep the printer driver, modal printer dialogs and PDF page rendering off the shell STA.
    static Task PrintSnapshot(string path, bool preview, string title) {
        var completion = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
        var thread = new Thread(delegate() {
            try {
                using (var renderer = new EditorBridge("pdf_view.py"))
                using (var document = CreatePrintDocument(renderer, path, title)) {
                    if (preview) {
                        using (var dialog = new PrintPreviewDialog { Document = document, Width = 900, Height = 700 }) dialog.ShowDialog();
                    } else {
                        using (var dialog = new PrintDialog { Document = document, UseEXDialog = true })
                            if (dialog.ShowDialog() == DialogResult.OK) document.Print();
                    }
                }
                completion.TrySetResult(true);
            } catch (Exception error) { completion.TrySetException(error); }
        });
        thread.SetApartmentState(ApartmentState.STA);
        thread.Start();
        return completion.Task;
    }

    async Task PrintTab(DocumentTab tab, bool preview) {
        if (tab == null || tab.Busy || tab.ImageView != null) return;
        string folder = Path.Combine(Path.GetTempPath(), "modocs-print-" + Guid.NewGuid().ToString("N"));
        tab.Busy = true;
        tab.Surface.Enabled = false;
        RefreshUI();
        try {
            Directory.CreateDirectory(folder);
            string path = Path.Combine(folder, "print.pdf");
            if (tab.PdfView != null) await Task.Run(() => File.Copy(tab.PdfView.Snapshot, path));
            else await tab.Editor.Call(new { cmd = "export_pdf", tab = tab.Id, path });
            await PrintSnapshot(path, preview, "MoDocs");
        } catch (Exception ex) { Error(ex); }
        finally {
            try { if (Directory.Exists(folder)) Directory.Delete(folder, true); }
            catch (IOException ex) { RecordError(ex); }
            tab.Busy = false; tab.Surface.Enabled = true; RefreshUI(); ShowLastError();
        }
    }
}
