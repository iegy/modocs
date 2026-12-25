using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using System.Windows.Forms;

// Smart Compare: words that were removed or added, and PDF pages whose look changed.
internal sealed class ComparePage : ToolPage
{
    readonly string[] files = new string[2];
    Dictionary<string, object> result;
    static readonly string[] Kinds = { ".docx", ".xlsx", ".pptx", ".odt", ".odp", ".pdf", ".txt", ".md", ".html", ".htm", ".json", ".xml", ".csv", ".tsv", ".log", ".ini", ".tmo" };

    internal ComparePage(IToolHost host, string[] start) : base(host) { for (int i = 0; i < Math.Min(2, start.Length); i++) files[i] = start[i]; }
    internal override string Title { get { return T("Smart Compare", "المقارنة الذكية"); } }

    internal override bool Take(string[] dropped) {
        result = null;
        foreach (string path in dropped.Take(2)) if (files[0] == null) files[0] = path; else files[1] = path;
        Rebuild();
        return true;
    }

    protected override void Build(TableLayoutPanel page) {
        page.Controls.Add(Text(Title, 19, true));
        for (int i = 0; i < 2; i++) {
            int side = i;
            page.Controls.Add(Row(Button(side == 0 ? T("The older file…", "الملف القديم…") : T("The newer file…", "الملف الجديد…"), delegate {
                var chosen = PickFiles(Kinds, false); if (chosen.Length == 0) return; files[side] = chosen[0]; result = null; Rebuild(); }, side == 0 ? "compareFirst" : "compareSecond"),
                Inline(files[side] == null ? T("None chosen", "لم يتم الاختيار") : Path.GetFileName(files[side]))));
        }
        page.Controls.Add(Row(Button(T("Compare", "قارن"), async delegate { await Run(); }, "compareRun", true)));
        if (result == null) return;
        if (result.Flag("same")) { page.Controls.Add(Heading(T("The two files say the same thing.", "الملفان متطابقان في المحتوى."))); return; }
        page.Controls.Add(Heading(T(result.Number("added") + " words added, " + result.Number("removed") + " removed", "كلمات مضافة: " + result.Number("added") + "، محذوفة: " + result.Number("removed"))));
        var changes = Reply.Rows(result.Get("changes"));
        if (changes.Count > 0) {
            var text = new RichTextBox { ReadOnly = true, Dock = DockStyle.Top, Height = Px(320), BackColor = host.Card, ForeColor = host.Ink, BorderStyle = BorderStyle.FixedSingle, DetectUrls = false,
                Margin = new Padding(3), Name = "compareText", AccessibleName = T("Changes", "التغييرات") };
            Color added = host.HighContrast ? host.Ink : WorkspaceTheme.ReadableAccent(Color.SeaGreen, host.Card), removed = host.HighContrast ? host.Ink : WorkspaceTheme.ReadableAccent(Color.Firebrick, host.Card);
            var fonts = new[] { FontStyle.Regular, FontStyle.Bold, FontStyle.Underline, FontStyle.Strikeout }.ToDictionary(f => f, f => new Font("Segoe UI", 10.5f, f));
            text.Disposed += delegate { foreach (var font in fonts.Values) font.Dispose(); };
            Action<string, Color, FontStyle> append = delegate(string words, Color ink, FontStyle style) {
                text.SelectionStart = text.TextLength; text.SelectionLength = 0; text.SelectionColor = ink; text.SelectionFont = fonts[style]; text.AppendText(words);
            };
            // Windows rebuilds the box when it joins an Arabic page and drops earlier formatting, so fill it once it is in place.
            Action fill = delegate {
            if (text.IsDisposed) return;
            text.Clear();
            foreach (var change in changes) {
                append(T("Line ", "سطر ") + change.Number("line") + "\n", host.Ink, FontStyle.Bold);
                string last = "";
                foreach (var piece in ((System.Collections.IEnumerable)change["pieces"]).Cast<object>().Select(Reply.Words)) {
                    if (last == "del" && piece[0] == "add") append(" ", host.Ink, FontStyle.Regular);
                    last = piece[0];
                    if (piece[0] == "same") append(piece[1], host.Ink, FontStyle.Regular);
                    else append(piece[1], piece[0] == "add" ? added : removed, piece[0] == "add" ? FontStyle.Underline : FontStyle.Strikeout);
                }
                append("\n\n", host.Ink, FontStyle.Regular);
            }
            text.SelectionStart = 0;
            };
            page.Controls.Add(text);
            if (IsHandleCreated) BeginInvoke(fill); else fill();
            page.Controls.Add(Text(T("Underlined green was added. Struck-out red was removed.", "الأخضر الذي تحته خط مضاف، والأحمر المشطوب محذوف.")));
        }
        var pages = Reply.Rows(result.Get("pages"));
        if (pages.Count == 0) return;
        page.Controls.Add(Heading(T("Pages that look different", "صفحات تغيّر شكلها")));
        var row = Row();
        foreach (var item in pages.Take(24)) {
            string picture = item.Text("picture"), label = T("Page ", "صفحة ") + item.Number("page") + (item.Text("only") == "first" ? T(" — only in the older file", " — في القديم فقط") : item.Text("only") == "second" ? T(" — only in the newer file", " — في الجديد فقط") : "");
            var cell = new FlowLayoutPanel { AutoSize = true, FlowDirection = FlowDirection.TopDown, WrapContents = false };
            if (File.Exists(picture)) {
                Image image; using (var file = new Bitmap(picture)) image = new Bitmap(file, file.Width * Px(230) / file.Width, file.Height * Px(230) / file.Width);
                var view = new PictureBox { Image = image, SizeMode = PictureBoxSizeMode.AutoSize, AccessibleName = label };
                view.Disposed += delegate { image.Dispose(); };
                cell.Controls.Add(view);
            }
            cell.Controls.Add(Inline(label));
            row.Controls.Add(cell);
        }
        page.Controls.Add(row);
    }

    internal async Task Run() {
        if (files[0] == null || files[1] == null) { Say(T("Choose both files first.", "اختر الملفين أولًا."), true); return; }
        if (await Work(T("Comparing…", "جارٍ المقارنة…"), async (p, c) => { result = await host.Tools.Api("compare.run", new { first = files[0], second = files[1] }, p, c); })) Rebuild();
    }
}
