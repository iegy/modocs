using System;
using System.Drawing;
using System.IO;
using System.Threading.Tasks;
using System.Windows.Forms;

internal sealed class PdfViewer : Panel
{
    readonly EditorBridge worker = new EditorBridge("pdf_view.py");
    readonly PictureBox picture = new PictureBox { SizeMode = PictureBoxSizeMode.AutoSize };
    readonly RichTextBox text = new RichTextBox { Dock = DockStyle.Bottom, Height = 90, ReadOnly = true, DetectUrls = false, Visible = false };
    readonly ToolStrip bar = new ToolStrip { Dock = DockStyle.Top, TabStop = true };
    readonly ToolStripTextBox query = new ToolStripTextBox();
    readonly ToolStripLabel state = new ToolStripLabel();
    internal string Snapshot { get { return Path.Combine(worker.Session, "working.pdf"); } }
    readonly string path;
    readonly bool arabic;
    int page, pages, zoom = 100;
    bool rendering, stopping;
    internal PdfViewer(string file, bool rtl) {
        path = file; arabic = rtl;
        Dock = DockStyle.Fill;
        var scroll = new Panel { Dock = DockStyle.Fill, AutoScroll = true };
        scroll.Controls.Add(picture);
        Controls.Add(scroll); Controls.Add(text); Controls.Add(bar);
        bar.Items.Add(rtl ? "السابق" : "Previous").Click += async delegate { if (page > 0) await Change(page - 1, zoom); };
        bar.Items.Add(rtl ? "التالي" : "Next").Click += async delegate { if (page + 1 < pages) await Change(page + 1, zoom); };
        bar.Items.Add("−").Click += async delegate { await Change(page, zoom == 200 ? 150 : Math.Max(50, zoom - 25)); };
        bar.Items.Add("+").Click += async delegate { await Change(page, zoom >= 150 ? 200 : zoom + 25); };
        text.AccessibleName = rtl ? "نص الصفحة" : "Page text";
        bar.Items.Add(text.AccessibleName).Click += delegate { text.Visible = !text.Visible; if (text.Visible) text.Focus(); };
        query.AccessibleName = rtl ? "بحث في الصفحة" : "Find on page"; bar.Items.Add(query);
        bar.Items.Add(query.AccessibleName).Click += delegate {
            if (query.Text.Length == 0) return;
            text.Visible = true;
            int index = text.Find(query.Text, text.SelectionStart + text.SelectionLength, RichTextBoxFinds.None);
            if (index < 0) index = text.Find(query.Text);
            if (index >= 0) { text.Select(index, query.Text.Length); text.Focus(); }
            else state.Text = rtl ? "لا توجد نتائج" : "No match";
        };
        bar.Items.Add(state);
    }

    async Task Change(int index, int percent) {
        try { await Render(index, percent); }
        catch (Exception) { if (!IsDisposed) state.Text = arabic ? "تعذر عرض الصفحة" : "Could not display page"; }
    }

    internal async Task Render(int index, int percent) {
        if (stopping || rendering || IsDisposed) return;
        rendering = true; bar.Enabled = false;
        try {
            var reply = await worker.Call(new { path, page = index, zoom = percent });
            if (stopping || IsDisposed) return;
            using (var output = new Bitmap(Path.Combine(worker.Session, "page.bmp"))) {
                var previous = picture.Image;
                picture.Image = new Bitmap(output);
                if (previous != null) previous.Dispose();
            }
            page = index; zoom = percent; pages = Convert.ToInt32(reply["pages"]);
            text.Text = (string)reply["text"];
            state.Text = (page + 1) + " / " + pages + "   " + zoom + "%";
        }
        finally { rendering = false; if (!IsDisposed) bar.Enabled = true; }
    }

    internal void CancelLoading() { worker.CancelLoading(); }
    internal Task Stop() { stopping = true; bar.Enabled = false; return Task.Run((Action)worker.Dispose); }

    protected override void Dispose(bool disposing) {
        if (disposing && picture.Image != null) { var image = picture.Image; picture.Image = null; image.Dispose(); }
        base.Dispose(disposing);
    }
}
