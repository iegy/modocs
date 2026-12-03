using System;
using System.Drawing;
using System.IO;
using System.Threading.Tasks;
using System.Windows.Forms;

internal sealed class PdfViewer : Panel
{
    readonly EditorBridge worker = new EditorBridge("pdf_view.py");
    readonly PictureBox picture = new PictureBox { SizeMode = PictureBoxSizeMode.AutoSize };
    readonly DocumentCanvas canvas;
    readonly RichTextBox text = new RichTextBox { Dock = DockStyle.Bottom, Height = 90, ReadOnly = true, DetectUrls = false, Visible = false };
    readonly ToolStrip bar = new ToolStrip { Dock = DockStyle.Top, TabStop = true };
    readonly ToolStripTextBox query = new ToolStripTextBox();
    readonly ToolStripLabel state = new ToolStripLabel();
    internal string Snapshot { get { return Path.Combine(worker.Session, "working.pdf"); } }
    readonly string path;
    readonly bool arabic;
    int page, pages, zoom = 100;
    bool rendering, stopping, searching, cancelSearch;
    internal PdfViewer(string file, bool rtl) {
        path = file; arabic = rtl;
        Dock = DockStyle.Fill;
        canvas = new DocumentCanvas(picture);
        canvas.Scaled += UpdatePageIndicator;
        Controls.Add(canvas); Controls.Add(text); Controls.Add(bar);
        bar.Items.Add(rtl ? "السابق" : "Previous").Click += async delegate { if (page > 0) await Change(page - 1, zoom); };
        bar.Items.Add(rtl ? "التالي" : "Next").Click += async delegate { if (page + 1 < pages) await Change(page + 1, zoom); };
        bar.Items.Add("−").Click += async delegate { await Change(page, zoom == 200 ? 150 : Math.Max(50, zoom - 25)); };
        bar.Items.Add("+").Click += async delegate { await Change(page, zoom >= 150 ? 200 : zoom + 25); };
        bar.Items.Add(rtl ? "ملاءمة للعرض" : "Fit width").Click += delegate { canvas.SetView(DocumentCanvas.Fit.Width, 1); };
        bar.Items.Add(rtl ? "ملاءمة للصفحة" : "Fit page").Click += delegate { canvas.SetView(DocumentCanvas.Fit.Page, 1); };
        text.AccessibleName = rtl ? "نص الصفحة" : "Page text";
        bar.Items.Add(text.AccessibleName).Click += delegate { text.Visible = !text.Visible; if (text.Visible) text.Focus(); };
        query.MaxLength = 256; query.AccessibleName = rtl ? "بحث في الملف" : "Find in PDF"; bar.Items.Add(query);
        var find = bar.Items.Add(query.AccessibleName);
        find.Click += async delegate { await Find(find); };
        query.KeyDown += async delegate(object sender, KeyEventArgs args) {
            if (args.KeyCode == Keys.Enter) { args.SuppressKeyPress = true; await Find(find); }
        };
        bar.Items.Add(state);
    }

    async Task Find(ToolStripItem action) {
        if (searching) { cancelSearch = true; return; }
        string needle = query.Text;
        if (rendering || stopping || needle.Length == 0) return;
        searching = true; cancelSearch = false;
        action.Text = arabic ? "إلغاء البحث" : "Cancel search";
        try {
            text.Visible = true;
            int index = text.Text.IndexOf(needle, text.SelectionStart + text.SelectionLength, StringComparison.OrdinalIgnoreCase);
            for (int checkedPages = 0; index < 0 && checkedPages < pages - 1; ) {
                int count = Math.Min(8, pages - 1 - checkedPages);
                int first = (page + 1 + checkedPages) % pages;
                var reply = await worker.Call(new { cmd = "find", page = first, count, query = needle });
                if (cancelSearch || stopping || IsDisposed) return;
                int match = Convert.ToInt32(reply["match"]);
                if (match >= 0) {
                    await Render(match, zoom);
                    if (stopping || IsDisposed) return;
                    index = text.Text.IndexOf(needle, StringComparison.OrdinalIgnoreCase);
                    break;
                }
                checkedPages += count;
            }
            if (index < 0) index = text.Text.IndexOf(needle, StringComparison.OrdinalIgnoreCase);
            if (index >= 0) { text.Select(index, needle.Length); text.Focus(); text.ScrollToCaret(); }
            else state.Text = arabic ? "لا توجد نتائج" : "No match";
        } catch (Exception) { if (!stopping) state.Text = arabic ? "تعذر البحث" : "Search failed"; }
        finally { searching = false; if (!IsDisposed) action.Text = query.AccessibleName; }
    }

    async Task Change(int index, int percent) {
        if (searching) return;
        try { if (percent != zoom) canvas.SetView(DocumentCanvas.Fit.Zoom, 1); await Render(index, percent); }
        catch (Exception) { if (!IsDisposed) state.Text = arabic ? "تعذر عرض الصفحة" : "Could not display page"; }
    }

    internal async Task Render(int index, int percent) {
        if (stopping || rendering || IsDisposed) return;
        rendering = true; bar.Enabled = false;
        try {
            var reply = await worker.Call(new { path, page = index, zoom = percent });
            if (stopping || IsDisposed) return;
            var next = await Task.Run(delegate {
                using (var output = new Bitmap(Path.Combine(worker.Session, "page.bmp"))) return new Bitmap(output);
            });
            if (stopping || IsDisposed) { next.Dispose(); return; }
            var previous = picture.Image;
            picture.Image = next;
            if (previous != null) previous.Dispose();
            page = index; zoom = percent; pages = Convert.ToInt32(reply["pages"]);
            text.Text = (string)reply["text"];
            canvas.Arrange();
        }
        finally { rendering = false; if (!IsDisposed) bar.Enabled = true; }
    }

    void UpdatePageIndicator() { state.Text = (page + 1) + " / " + pages + "   " + (int)Math.Round(zoom * canvas.Percent / 100.0) + "%"; }

    internal void CancelLoading() { worker.CancelLoading(); }
    internal Task Stop() { stopping = true; bar.Enabled = false; return Task.Run((Action)worker.Dispose); }

    protected override void Dispose(bool disposing) {
        if (disposing && picture.Image != null) { var image = picture.Image; picture.Image = null; image.Dispose(); }
        base.Dispose(disposing);
    }
}
