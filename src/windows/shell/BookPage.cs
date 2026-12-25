using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using System.Windows.Forms;

// A quiet EPUB reader: contents on one side, one chapter at a time beside it. Scripts and links to the net never run.
internal sealed class BookPage : ToolPage
{
    string path, title, author;
    int chapter, chapters;
    float zoom = 1.15f;
    List<Dictionary<string, object>> contents = new List<Dictionary<string, object>>();
    RichTextBox view;

    internal BookPage(IToolHost host, string start) : base(host) { path = start; body.AutoScroll = false; body.Padding = new Padding(12, 8, 12, 8); }
    internal override string Title { get { return path == null ? T("Read a book", "قراءة كتاب") : Path.GetFileName(path); } }

    internal override async void Start() {
        if (path == null) return;
        bool good = await Work(T("Opening the book…", "جارٍ فتح الكتاب…"), async (p, c) => {
            var book = await host.Tools.Api("book.open", new { path }, p, c);
            title = book.Text("title"); author = book.Text("author"); chapters = (int)book.Number("chapters"); contents = Reply.Rows(book.Get("contents")); chapter = 0;
        });
        if (IsDisposed) return;
        if (!good) path = null;
        Rebuild();
        if (good) await Turn(0);
    }

    protected override void Build(TableLayoutPanel stack) {
        if (path == null || chapters == 0) {
            stack.Controls.Add(Text(T("Read a book", "قراءة كتاب"), 19, true));
            if (path == null) stack.Controls.Add(DropBox(T("Drop an EPUB book here, or click to choose it", "اسحب كتاب EPUB إلى هنا، أو اضغط لاختياره"), delegate { var f = PickFiles(new[] { ".epub" }, false); if (f.Length > 0) { path = f[0]; Start(); } }));
            return;
        }
        var top = Row(Button(T("Previous", "السابق"), async delegate { await Turn(chapter - 1); }, "bookPrevious"), Button(T("Next", "التالي"), async delegate { await Turn(chapter + 1); }, "bookNext"),
            Button("−", delegate { Zoom(-.15f); }, "bookSmaller", false, T("Smaller text", "نص أصغر")), Button("+", delegate { Zoom(.15f); }, "bookLarger", false, T("Larger text", "نص أكبر")),
            Inline(title + (author == "" ? "" : " — " + author)));
        stack.Controls.Add(top);
        var split = new TableLayoutPanel { ColumnCount = 2, RowCount = 1, Dock = DockStyle.Top, Margin = Padding.Empty, Height = 300 };
        split.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, Px(230))); split.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100)); split.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        var list = new ListBox { Dock = DockStyle.Fill, IntegralHeight = false, BackColor = host.Card, ForeColor = host.Ink, BorderStyle = BorderStyle.FixedSingle, Name = "bookContents", AccessibleName = T("Contents", "المحتويات"), Margin = new Padding(3) };
        foreach (var item in contents) list.Items.Add(new string(' ', (int)item.Number("level") * 3) + item.Text("title"));
        list.SelectedIndexChanged += async delegate { if (list.Focused && list.SelectedIndex >= 0) await Turn((int)contents[list.SelectedIndex].Number("chapter")); };
        view = new RichTextBox { ReadOnly = true, Dock = DockStyle.Fill, BackColor = host.HighContrast ? host.Card : Color.FromArgb(253, 250, 243), ForeColor = Color.Black, BorderStyle = BorderStyle.FixedSingle, DetectUrls = false, Name = "bookText", AccessibleName = T("Chapter", "الفصل"), Margin = new Padding(3) };
        split.Controls.Add(list, 0, 0); split.Controls.Add(view, 1, 0);
        stack.Controls.Add(split);
        FillHeight(stack, split, null, top);
        if (current != null && File.Exists(current) && IsHandleCreated) BeginInvoke((Action)Show);
    }
    string current;

    void Show() { if (view == null || view.IsDisposed || current == null) return; view.LoadFile(current, RichTextBoxStreamType.RichText); view.ZoomFactor = 1; view.ZoomFactor = zoom; view.Select(0, 0); }
    void Zoom(float by) { zoom = Math.Max(.6f, Math.Min(3, zoom + by)); if (view != null) view.ZoomFactor = zoom; }

    async Task Turn(int index) {
        if (index < 0 || index >= chapters) return;
        string next = null;
        if (!await Work(T("Turning to the chapter…", "جارٍ فتح الفصل…"), async (p, c) => { next = (await host.Tools.Api("book.chapter", new { path, index }, p, c)).Text("path"); }) || IsDisposed) return;
        if (current != null) try { File.Delete(current); } catch (IOException) { }
        current = next; chapter = index; Show();
        Say(T("Part " + (index + 1) + " of " + chapters, "الجزء " + (index + 1) + " من " + chapters), false);
    }
}
