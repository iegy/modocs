using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Text;
using System.Threading.Tasks;
using System.Windows.Forms;

// Text, Markdown, HTML, JSON, XML and similar files, with the right encoding kept or changed on purpose.
internal sealed class TextPage : ToolPage
{
    internal static readonly string[] Kinds = { ".txt", ".md", ".markdown", ".html", ".htm", ".json", ".xml", ".log", ".ini", ".css", ".js", ".yml", ".yaml", ".srt" };
    string path, encoding = "utf-8", content = "", find = "";
    bool crlf = true, dirty, preview, filling, wrap = true;
    object stamp;
    List<List<string>> encodings = new List<List<string>>();
    TextBox editor;

    internal TextPage(IToolHost host, string start) : base(host) { path = start; body.AutoScroll = false; body.Padding = new Padding(12, 8, 12, 8); }
    internal override string Title { get { return path == null ? T("Text file", "ملف نصي") : Path.GetFileName(path); } }
    internal override bool Dirty { get { return dirty; } }
    string Kind { get { string e = path == null ? "" : Path.GetExtension(path).ToLowerInvariant(); return e == ".md" || e == ".markdown" ? "markdown" : e == ".html" || e == ".htm" ? "html" : e == ".json" ? "json" : e == ".xml" ? "xml" : ""; } }

    internal override async void Start() { if (path != null) await Open(null); }

    async Task Open(string chosen) {
        bool good = await Work(T("Opening…", "جارٍ الفتح…"), async (p, c) => {
            var reply = await host.Tools.Api("text.open", new { path, encoding = chosen }, p, c);
            content = File.ReadAllText(reply.Text("path"), Encoding.UTF8); File.Delete(reply.Text("path"));
            encoding = reply.Text("encoding"); crlf = reply.Flag("crlf"); stamp = reply.Get("stamp"); dirty = false;
            encodings = ((System.Collections.IEnumerable)reply["encodings"]).Cast<object>().Select(Reply.Words).ToList();
        });
        if (IsDisposed) return;
        if (!good && chosen == null) path = null;
        Rebuild();
    }

    void Keep() { if (editor != null && !editor.IsDisposed) content = editor.Text.Replace("\r\n", "\n"); }

    protected override void Build(TableLayoutPanel stack) {
        if (path == null) {
            stack.Controls.Add(Text(T("Open a text file", "افتح ملفًا نصيًا"), 19, true));
            stack.Controls.Add(DropBox(T("Text, Markdown, HTML, JSON or XML", "نص أو ماركداون أو HTML أو JSON أو XML"), async delegate { var f = PickFiles(Kinds, false); if (f.Length > 0) { path = f[0]; await Open(null); } }));
            return;
        }
        var top = Row(Button(T("Save", "حفظ"), async delegate { await Save(true); }, "textSave", true, T("The earlier version is kept beside the file.", "تُحفظ النسخة السابقة بجانب الملف.")),
            Button(T("Save as…", "حفظ باسم…"), async delegate { await Save(false); }, "textSaveAs"));
        if (Kind == "markdown" || Kind == "html") top.Controls.Add(Button(preview ? T("Edit", "تحرير") : T("Preview", "معاينة"), delegate { Keep(); preview = !preview; Rebuild(); }, "textPreview"));
        if (Kind == "json" || Kind == "xml") top.Controls.Add(Button(T("Check and tidy", "افحص ورتّب"), async delegate { await Check(); }, "textCheck"));
        var codes = Choice(T("Encoding", "الترميز"), encodings.Select(e => e[1]), encodings.FindIndex(e => e[0] == encoding), 210);
        codes.SelectionChangeCommitted += async delegate {
            string next = encodings[codes.SelectedIndex][0];
            if (next == encoding) return;
            var answer = MessageBox.Show(FindForm(), T("Yes: read the file again as this encoding.\nNo: keep the text and save it as this encoding.", "نعم: إعادة قراءة الملف بهذا الترميز.\nلا: الاحتفاظ بالنص وحفظه بهذا الترميز."),
                Title, MessageBoxButtons.YesNoCancel, MessageBoxIcon.Question, MessageBoxDefaultButton.Button1, host.Arabic ? MessageBoxOptions.RtlReading | MessageBoxOptions.RightAlign : 0);
            if (answer == DialogResult.Yes && (!dirty || Confirm(T("Unsaved changes will be lost. Continue?", "ستفقد التعديلات غير المحفوظة. هل تريد المتابعة؟")))) { await Open(next); return; }
            if (answer == DialogResult.No) { encoding = next; dirty = true; }
            codes.SelectedIndex = encodings.FindIndex(e => e[0] == encoding);
        };
        var words = Input(find, T("Find", "بحث"), 170); words.TextChanged += delegate { find = words.Text; };
        words.KeyDown += delegate(object sender, KeyEventArgs e) { if (e.KeyCode == Keys.Enter) { e.SuppressKeyPress = true; Next(); } };
        var lines = Check(T("Wrap lines", "التفاف السطور"), wrap); lines.CheckedChanged += delegate { wrap = lines.Checked; Keep(); Rebuild(); };
        var second = Row(Inline(T("Encoding", "الترميز")), codes, Inline(T("Find", "بحث")), words, Button(T("Next", "التالي"), delegate { Next(); }, "textFind"),
            Button(T("Replace all…", "استبدال الكل…"), delegate { ReplaceAll(); }, "textReplace"), lines);
        stack.Controls.Add(top);
        if (!preview) stack.Controls.Add(second);
        Control main;
        if (preview) {
            var view = new RichTextBox { ReadOnly = true, Dock = DockStyle.Top, BackColor = Color.White, ForeColor = Color.Black, DetectUrls = false, BorderStyle = BorderStyle.FixedSingle, Name = "textRich", AccessibleName = T("Preview", "معاينة"), Margin = new Padding(3) };
            main = view;
            if (IsHandleCreated) BeginInvoke((Action)(async delegate { await Render(view); }));
        } else {
            editor = new TextBox { Multiline = true, AcceptsReturn = true, AcceptsTab = true, MaxLength = 0, HideSelection = false, WordWrap = wrap, ScrollBars = wrap ? ScrollBars.Vertical : ScrollBars.Both, Dock = DockStyle.Top, BackColor = host.Card, ForeColor = host.Ink,
                BorderStyle = BorderStyle.FixedSingle, Font = new Font(Kind == "json" || Kind == "xml" || Kind == "html" ? "Consolas" : "Segoe UI", 11), Name = "textEditor", AccessibleName = Title, Margin = new Padding(3),
                RightToLeft = MostlyArabic(content) ? RightToLeft.Yes : RightToLeft.No };
            filling = true; editor.Text = content.Replace("\n", "\r\n"); editor.Select(0, 0); filling = false;
            editor.TextChanged += delegate { if (!filling) dirty = true; };
            editor.KeyDown += delegate(object sender, KeyEventArgs e) { if (e.Control && e.KeyCode == Keys.A) { editor.SelectAll(); e.SuppressKeyPress = true; } };
            main = editor;
        }
        stack.Controls.Add(main);
        FillHeight(stack, main, null, preview ? new Control[] { top } : new Control[] { top, second });
    }

    static bool MostlyArabic(string text) {
        int arabic = 0, latin = 0;
        foreach (char c in text.Take(4000)) if (c >= '\u0600' && c <= '\u06ff') arabic++; else if ((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z')) latin++;
        return arabic > latin;
    }

    string Stage() {
        Keep();
        string file = Path.Combine(host.Tools.Session, "text-" + Guid.NewGuid().ToString("N") + ".txt");
        File.WriteAllText(file, content, new UTF8Encoding(false));
        return file;
    }

    async Task Render(RichTextBox view) {
        string staged = Stage(), result = null;
        if (!await Work(T("Preparing the preview…", "جارٍ تجهيز المعاينة…"), async (p, c) => { result = (await host.Tools.Api("text.preview", new { staged, kind = Kind }, p, c)).Text("path"); }) || view.IsDisposed) return;
        view.LoadFile(result, RichTextBoxStreamType.RichText);
    }

    async Task Check() {
        string staged = Stage();
        var reply = new Dictionary<string, object>();
        if (!await Work(T("Checking…", "جارٍ الفحص…"), async (p, c) => { reply = await host.Tools.Api("text.check", new { staged, kind = Kind }, p, c); })) return;
        if (!reply.Flag("valid")) {
            int line = (int)Math.Max(1, reply.Number("line")), start = editor.GetFirstCharIndexFromLine(Math.Min(line, content.Count(c => c == '\n') + 1) - 1);
            if (start >= 0) { editor.Select(start, 0); editor.ScrollToCaret(); editor.Focus(); }
            Say(reply.Label(host.Arabic), true);
            return;
        }
        string tidy = File.ReadAllText(staged, Encoding.UTF8).Replace("\r\n", "\n");
        if (tidy != content) { content = tidy; dirty = true; Rebuild(); }
        Say(T("The file is valid.", "الملف سليم."), false);
    }

    void Next() {
        if (find == "" || editor == null) return;
        int at = editor.Text.IndexOf(find, Math.Min(editor.TextLength, editor.SelectionStart + editor.SelectionLength), StringComparison.CurrentCultureIgnoreCase);
        if (at < 0) at = editor.Text.IndexOf(find, StringComparison.CurrentCultureIgnoreCase);
        if (at < 0) { Say(T("Not found.", "غير موجود."), false); return; }
        editor.Select(at, find.Length); editor.ScrollToCaret(); Say("", false);
    }

    void ReplaceAll() {
        if (find == "") { Say(T("Write the words to find first.", "اكتب الكلمات المطلوب البحث عنها أولًا."), false); return; }
        string with = Ask(T("Replace all", "استبدال الكل"), T("Replace “" + find + "” with", "استبدل «" + find + "» بـ"));
        if (with == null) return;
        var parts = editor.Text.Split(new[] { find }, StringSplitOptions.None);
        if (parts.Length > 1) { editor.SelectAll(); editor.Paste(String.Join(with, parts)); }
        Say(T((parts.Length - 1) + " replaced.", "تم استبدال " + (parts.Length - 1) + "."), false);
    }

    async Task<bool> Save(bool replace) {
        string target = replace ? path : PickTarget(Path.GetFileName(path), Path.GetExtension(path) == "" ? ".txt" : Path.GetExtension(path));
        if (target == null) return false;
        string staged = Stage();
        if (!await Work(T("Saving…", "جارٍ الحفظ…"), async (p, c) => {
            stamp = (await host.Tools.Api("text.save", new { staged, target, encoding, crlf, replace, stamp = replace ? stamp : null }, p, c)).Get("stamp"); })) return false;
        path = target; dirty = false; File.Delete(staged);
        Say(T("Saved.", "تم الحفظ."), false);
        return true;
    }

    internal override async Task<bool> Leave() {
        if (dirty) {
            var answer = MessageBox.Show(FindForm(), T("Save the changes to this file?", "هل تريد حفظ التعديلات على هذا الملف؟"), Title, MessageBoxButtons.YesNoCancel, MessageBoxIcon.Question,
                MessageBoxDefaultButton.Button1, host.Arabic ? MessageBoxOptions.RtlReading | MessageBoxOptions.RightAlign : 0);
            if (answer == DialogResult.Cancel || (answer == DialogResult.Yes && !await Save(true))) return false;
        }
        return await base.Leave();
    }
}
