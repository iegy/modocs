using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using System.Windows.Forms;

// The PDF editor: pages on one side, the page itself beside them, one row of plain tools above.
// Every edit makes a new private revision, so Undo is exact and the original is untouched until Save.
internal sealed class PdfEditPage : ToolPage
{
    string path;
    readonly List<string> revisions = new List<string>();
    int at, savedAt, page, pages;
    bool signed, wasLocked;
    string mode = "hand", color = "#FFE066", signature;
    double zoom = 1.25, pageW = 612, pageH = 792;
    Image picture;
    PageCanvas canvas;
    ListView thumbs;
    ImageList looks;
    readonly Dictionary<int, List<RectangleF>> hidden = new Dictionary<int, List<RectangleF>>();
    List<Dictionary<string, object>> lines;
    readonly ToolTip hint = new ToolTip();

    internal PdfEditPage(IToolHost host, string start) : base(host) {
        path = start;
        body.AutoScroll = false; body.Padding = new Padding(10, 6, 10, 6);
    }
    internal override string Title { get { return path == null ? T("Edit a PDF", "تعديل PDF") : Path.GetFileName(path); } }
    internal override bool Dirty { get { return at != savedAt || hidden.Values.Any(v => v.Count > 0); } }
    string Now { get { return revisions[at]; } }

    internal override bool Take(string[] files) {
        string file = files.FirstOrDefault(f => f.EndsWith(".pdf", StringComparison.OrdinalIgnoreCase) || path != null);
        if (file == null) return false;
        if (path == null) { path = file; Start(); } else { var ignored = Edit("insert", new { after = page + 1, other = file }); }
        return true;
    }

    internal override async void Start() {
        if (path == null) return;
        string password = "";
        while (true) {
            string message = null;
            try {
                bool opened = await Work(T("Opening…", "جارٍ الفتح…"), async (p, c) => {
                    try {
                        var first = await host.Tools.Api("pdf.begin", new { path, password }, p, c);
                        revisions.Clear(); revisions.Add(first.Text("path")); at = savedAt = page = 0;
                        pages = (int)first.Number("pages"); signed = first.Flag("signed"); wasLocked = first.Flag("encrypted");
                    }
                    catch (ToolFailure failure) {
                        if (failure.English.IndexOf("password", StringComparison.OrdinalIgnoreCase) < 0) throw;
                        message = host.Arabic ? failure.Arabic : failure.English;
                    }
                });
                if (IsDisposed) return;
                if (message == null) { if (!opened) path = null; break; }
            }
            catch (ObjectDisposedException) { return; }
            password = Ask(Path.GetFileName(path), message, "", false, true);
            if (password == null) { path = null; break; }
        }
        Rebuild();
        if (path == null) return;
        await Show(true);
        if (signed) Say(T("This PDF is digitally signed. Editing it will break that signature; the original stays as it is until you save.",
            "هذا الملف موقّع رقميًا. تعديله سيُبطل التوقيع. الأصل لن يتغير حتى تحفظ."), true);
        else if (wasLocked) Say(T("The saved copy will not have a password. Use “Lock with a password” afterwards.", "النسخة المحفوظة لن تكون بكلمة سر. استخدم أداة «قفل بكلمة سر» بعد الحفظ."), false);
    }

    internal override async Task<bool> Leave() {
        if (path != null && Dirty) {
            var answer = MessageBox.Show(FindForm(), T("Save the changes to this PDF?", "هل تريد حفظ التعديلات على هذا الملف؟"), Title, MessageBoxButtons.YesNoCancel, MessageBoxIcon.Question,
                MessageBoxDefaultButton.Button1, host.Arabic ? MessageBoxOptions.RtlReading | MessageBoxOptions.RightAlign : 0);
            if (answer == DialogResult.Cancel || (answer == DialogResult.Yes && !await Save(true))) return false;
        }
        return await base.Leave();
    }

    // ----- layout -----
    protected override void Build(TableLayoutPanel stack) {
        if (path == null) {
            stack.Controls.Add(Text(T("Edit a PDF", "تعديل PDF"), 19, true));
            stack.Controls.Add(DropBox(T("Drop a PDF here, or click to choose it", "اسحب ملف PDF إلى هنا، أو اضغط لاختياره"), delegate { var f = PickFiles(new[] { ".pdf" }, false); if (f.Length > 0) Take(f); }));
            return;
        }
        var top = Row(Button(T("Save", "حفظ"), async delegate { await Save(true); }, "pdfSave", true, T("The earlier version is kept beside the file.", "تُحفظ النسخة السابقة بجانب الملف.")),
            Button(T("Save as…", "حفظ باسم…"), async delegate { await Save(false); }, "pdfSaveAs"),
            Button(T("Undo", "تراجع"), async delegate { await Step(-1); }, "pdfUndo"), Button(T("Redo", "إعادة"), async delegate { await Step(1); }, "pdfRedo"),
            Button("−", async delegate { zoom = Math.Max(0.5, zoom / 1.25); await Look(); }, "pdfZoomOut", false, T("Zoom out", "تصغير")),
            Button("+", async delegate { zoom = Math.Min(4, zoom * 1.25); await Look(); }, "pdfZoomIn", false, T("Zoom in", "تكبير")),
            Button(T("Form…", "النموذج…"), async delegate { await Form(); }, "pdfForm", false, T("Fill the fields of this form", "املأ خانات النموذج")),
            Button(T("Comments…", "التعليقات…"), async delegate { await Comments(); }, "pdfComments"));
        var kit = Row();
        foreach (var item in new[] {
            new[] { "hand", "Move", "تحريك", "Scroll and look", "تصفح الصفحة" },
            new[] { "edit", "Edit text", "تعديل النص", "Click a line to change its words", "اضغط على سطر لتغيير كلماته" },
            new[] { "text", "Add text", "إضافة نص", "Click where the text should start", "اضغط في مكان بداية النص" },
            new[] { "highlight", "Highlight", "تظليل", "Drag over the words", "اسحب فوق الكلمات" },
            new[] { "underline", "Underline", "تسطير", "Drag over the words", "اسحب فوق الكلمات" },
            new[] { "strike", "Strike", "شطب", "Drag over the words", "اسحب فوق الكلمات" },
            new[] { "note", "Note", "ملاحظة", "Click where the note should be", "اضغط في مكان الملاحظة" },
            new[] { "ink", "Pen", "قلم", "Draw with the mouse or pen", "ارسم بالفأرة أو القلم" },
            new[] { "rectangle", "Box", "مربع", "Drag a box", "اسحب لرسم مربع" },
            new[] { "ellipse", "Circle", "دائرة", "Drag a circle", "اسحب لرسم دائرة" },
            new[] { "sign", "Signature", "توقيع بخط اليد", "Draw or choose your signature, then click where it goes", "ارسم توقيعك أو اختر صورته ثم اضغط في مكانه" },
            new[] { "redact", "Black out", "طمس نهائي", "Drag over private parts, then press Remove for good", "اسحب فوق الأجزاء الخاصة ثم اضغط «احذفها نهائيًا»" } }) {
            string key = item[0], help = T(item[3], item[4]);
            var button = Button(T(item[1], item[2]), async delegate { await Choose(key, help); }, "pdf." + key, false, help);
            button.Tag = key; button.Padding = new Padding(8, 3, 8, 3); button.Margin = new Padding(2);
            if (key == mode) { button.BackColor = host.Selection; button.FlatAppearance.BorderColor = host.Accent; }
            kit.Controls.Add(button);
        }
        var swatch = Button("  ", null, "pdfColor", false, T("Color", "اللون")); swatch.AccessibleName = T("Color", "اللون");
        swatch.BackColor = ColorTranslator.FromHtml(color);
        swatch.Click += delegate { using (var dialog = new ColorDialog { Color = swatch.BackColor }) if (dialog.ShowDialog(FindForm()) == DialogResult.OK) {
            swatch.BackColor = dialog.Color; color = String.Format("#{0:X2}{1:X2}{2:X2}", dialog.Color.R, dialog.Color.G, dialog.Color.B); } };
        kit.Controls.Add(swatch);
        if (hidden.Values.Any(v => v.Count > 0)) kit.Controls.Add(Button(T("Remove for good", "احذفها نهائيًا"), async delegate { await Redact(); }, "pdfRedactNow", true));
        stack.Controls.Add(top); stack.Controls.Add(kit);

        var split = new TableLayoutPanel { ColumnCount = 2, RowCount = 1, Dock = DockStyle.Top, Margin = Padding.Empty, Height = 300 };
        split.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, Px(178))); split.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        split.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        var side = new TableLayoutPanel { Dock = DockStyle.Fill, ColumnCount = 1, RowCount = 2, Margin = Padding.Empty };
        side.RowStyles.Add(new RowStyle(SizeType.Percent, 100)); side.RowStyles.Add(new RowStyle(SizeType.AutoSize));
        var kept = looks;
        thumbs = new ListView { View = View.LargeIcon, Dock = DockStyle.Fill, HideSelection = false, BackColor = host.Card, ForeColor = host.Ink, BorderStyle = BorderStyle.FixedSingle, Name = "pdfPages",
            AccessibleName = T("Pages", "الصفحات"), RightToLeftLayout = host.Arabic, LargeImageList = kept, Margin = new Padding(3) };
        for (int i = 0; i < pages; i++) thumbs.Items.Add(new ListViewItem((i + 1).ToString(), i));
        if (page < thumbs.Items.Count) thumbs.Items[page].Selected = true;
        thumbs.SelectedIndexChanged += async delegate { if (thumbs.SelectedIndices.Count == 1 && thumbs.SelectedIndices[0] != page) { page = thumbs.SelectedIndices[0]; lines = null; await Look(); } };
        side.Controls.Add(thumbs, 0, 0);
        var acts = Row();
        Action<string, string, string, Func<int[], Task>> act = delegate(string label, string arabic, string id, Func<int[], Task> work) {
            var button = Button(T(label, arabic), async delegate { var marked = thumbs.SelectedIndices.Cast<int>().ToArray(); await work(marked.Length == 0 ? new[] { page } : marked); }, id);
            button.Padding = new Padding(4, 2, 4, 2); button.Margin = new Padding(1); acts.Controls.Add(button);
        };
        act("Turn", "تدوير", "pageTurn", marked => Edit("rotate", new { pages = marked }));
        act("Delete", "حذف", "pageDelete", async marked => {
            if (marked.Length >= pages) { Say(T("At least one page must stay.", "يجب أن تبقى صفحة واحدة على الأقل."), true); return; }
            await Edit("order", new { pages = Enumerable.Range(0, pages).Except(marked).ToArray() }); });
        act("Up", "لأعلى", "pageUp", marked => Shift(-1)); act("Down", "لأسفل", "pageDown", marked => Shift(1));
        act("Insert…", "إدراج…", "pageInsert", async marked => { var f = PickFiles(new[] { ".pdf", ".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp" }, false); if (f.Length > 0) await Edit("insert", new { after = page + 1, other = f[0] }); });
        act("Blank", "فارغة", "pageBlank", marked => Edit("insert", new { after = page + 1 }));
        side.Controls.Add(acts, 0, 1);
        split.Controls.Add(side, 0, 0);
        var scroll = new Panel { Dock = DockStyle.Fill, AutoScroll = true, BackColor = host.Canvas, BorderStyle = BorderStyle.FixedSingle, Margin = new Padding(3) };
        canvas = new PageCanvas(this) { Name = "pdfPage", AccessibleName = T("Page", "صفحة"), RightToLeft = RightToLeft.No };
        scroll.Controls.Add(canvas);
        scroll.Resize += delegate { Center(); };
        split.Controls.Add(scroll, 1, 0);
        stack.Controls.Add(split);
        Action fit = delegate {
            if (split.IsDisposed) return;
            int height = Math.Max(Px(220), body.ClientSize.Height - top.Height - kit.Height - body.Padding.Vertical - Px(24));
            if (split.Height != height) { split.Height = height; stack.PerformLayout(); }
        };
        // The rows above wrap when the window narrows, so measure after each layout has settled.
        EventHandler sized = delegate { if (IsHandleCreated) BeginInvoke(fit); };
        body.SizeChanged += sized; top.SizeChanged += sized; kit.SizeChanged += sized;
        split.Disposed += delegate { body.SizeChanged -= sized; };
        fit(); sized(null, null);
        Center();
    }

    void Center() {
        if (canvas == null || canvas.IsDisposed || canvas.Parent == null || picture == null) return;
        var parent = (Panel)canvas.Parent;
        canvas.Size = picture.Size;
        canvas.Left = Math.Max(0, (parent.ClientSize.Width - canvas.Width) / 2) + parent.AutoScrollPosition.X;
        canvas.Invalidate();
    }

    async Task Choose(string key, string help) {
        mode = key; lines = null;
        color = key == "highlight" ? "#FFE066" : key == "note" ? "#FFD43B" : key == "ink" ? "#1E50A2" : key == "text" ? "#000000" : "#D6336C";
        if (key == "sign" && !PickSignature()) mode = "hand";
        Rebuild();
        if (mode == "edit") await Lines();
        if (mode != "hand" && lines == null && mode == "edit") return;
        Say(mode == "hand" ? "" : help, false);
    }

    // ----- revisions -----
    async Task<bool> Edit(string action, object args) {
        bool done = await Work(T("Applying…", "جارٍ التنفيذ…"), async (p, c) => {
            var next = await host.Tools.Api("pdf.apply", new { path = Now, action, args }, p, c);
            foreach (string old in revisions.Skip(at + 1)) try { File.Delete(old); } catch (IOException) { }
            revisions.RemoveRange(at + 1, revisions.Count - at - 1);
            if (savedAt > at) savedAt = -1;
            revisions.Add(next.Text("path")); at++;
            pages = (int)next.Number("pages");
        });
        if (IsDisposed) return false;
        if (done) { page = Math.Min(page, pages - 1); lines = null; Rebuild(); await Show(action == "order" || action == "rotate" || action == "insert"); if (mode == "edit") await Lines(); }
        return done;
    }

    async Task Step(int by) {
        if (Working || at + by < 0 || at + by >= revisions.Count) return;
        at += by; lines = null;
        await Show(true);
        if (mode == "edit") await Lines();
    }

    Task Shift(int by) {
        int to = page + by;
        if (to < 0 || to >= pages) return Task.FromResult(0);
        var order = Enumerable.Range(0, pages).ToList();
        order.RemoveAt(page); order.Insert(to, page); page = to;
        return Edit("order", new { pages = order.ToArray() });
    }

    async Task Show(bool all) {
        await Look();
        if (!all || IsDisposed) return;
        var next = new ImageList { ColorDepth = ColorDepth.Depth24Bit, ImageSize = new Size(Px(84), Px(112)) };
        int total = pages;
        bool done = await Work(T("Drawing the pages…", "جارٍ رسم الصفحات…"), async (p, c) => {
            for (int first = 0; first < total; first += 12) {
                var part = await host.Tools.Api("pdf.pages", new { path = Now, first, count = 12, width = 84 }, null, c);
                if (first == 0) pages = total = (int)part.Number("total");
                foreach (string file in Reply.Words(part.Get("files"))) using (var image = new Bitmap(file)) next.Images.Add(Framed(image, next.ImageSize));
                p((double)first / total, null);
                if (first >= 600) break;
            }
        });
        if (IsDisposed || !done) { next.Dispose(); return; }
        var old = looks; looks = next;
        page = Math.Min(page, pages - 1);
        Rebuild();
        if (old != null) old.Dispose();
    }

    Bitmap Framed(Image image, Size size) {
        var result = new Bitmap(size.Width, size.Height);
        using (var g = Graphics.FromImage(result)) {
            g.Clear(host.Card);
            double fit = Math.Min((size.Width - 4.0) / image.Width, (size.Height - 4.0) / image.Height);
            var box = new Rectangle((int)((size.Width - image.Width * fit) / 2), (int)((size.Height - image.Height * fit) / 2), (int)(image.Width * fit), (int)(image.Height * fit));
            g.InterpolationMode = InterpolationMode.HighQualityBicubic;
            g.DrawImage(image, box); g.DrawRectangle(Pens.Gray, box);
        }
        return result;
    }

    async Task Look() {
        await Work(T("Drawing the page…", "جارٍ رسم الصفحة…"), async (p, c) => {
            var look = await host.Tools.Api("pdf.look", new { path = Now, page, scale = zoom * DeviceDpi / 96 }, null, c);
            Bitmap next; using (var file = new Bitmap(look.Text("file"))) next = new Bitmap(file);
            var old = picture; picture = next; if (old != null) old.Dispose();
            pageW = Convert.ToDouble(look["w"]); pageH = Convert.ToDouble(look["h"]);
        });
        Center();
    }

    async Task Lines() {
        await Work(T("Reading the text…", "جارٍ قراءة النص…"), async (p, c) => { lines = Reply.Rows((await host.Tools.Api("pdf.lines", new { path = Now, page }, p, c)).Get("items")); });
        if (canvas != null) canvas.Invalidate();
        if (lines != null) Say(lines.Count == 0 ? T("This page has no editable text. If it is a scan, use the OCR tool first.", "لا يوجد نص قابل للتعديل في هذه الصفحة. إذا كانت ممسوحة ضوئيًا استخدم أداة التعرف على النص أولًا.") :
            T("Click a line to change its words.", "اضغط على سطر لتغيير كلماته."), false);
    }

    async Task<bool> Save(bool replace) {
        if (hidden.Values.Any(v => v.Count > 0)) { Say(T("Press “Remove for good” or Undo the black boxes first.", "اضغط «احذفها نهائيًا» أو ألغِ المربعات السوداء أولًا."), true); return false; }
        string target = replace ? path : PickTarget(Path.GetFileNameWithoutExtension(path) + T(" - edited", " - معدّل") + ".pdf", ".pdf");
        if (target == null) return false;
        if (replace && at == savedAt) { Say(T("Nothing to save.", "لا توجد تعديلات للحفظ."), false); return true; }
        if (!await Work(T("Saving…", "جارٍ الحفظ…"), (p, c) => host.Tools.Api("pdf.publish", new { path = Now, target, replace = replace ? "yes" : "" }, p, c))) return false;
        savedAt = at; path = target;
        Say(replace ? T("Saved. The earlier version is beside the file.", "تم الحفظ. النسخة السابقة بجانب الملف.") : T("Saved.", "تم الحفظ."), false);
        return true;
    }

    // ----- tools used on the page -----
    double Scale { get { return picture == null ? 1 : picture.Width / pageW; } }

    async Task Finish(PointF from, PointF to, List<PointF> stroke) {
        if (Working || picture == null) return;
        double s = Scale;
        double x = Math.Min(from.X, to.X) / s, y = Math.Min(from.Y, to.Y) / s, w = Math.Abs(from.X - to.X) / s, h = Math.Abs(from.Y - to.Y) / s;
        bool click = w < 3 && h < 3;
        switch (mode) {
            case "highlight": case "underline": case "strike":
                if (click) return;
                object rects = null;
                if (!await Work(T("Marking…", "جارٍ التحديد…"), async (p, c) => { rects = (await host.Tools.Api("pdf.select", new { path = Now, page, x1 = from.X / s, y1 = from.Y / s, x2 = to.X / s, y2 = to.Y / s }, p, c)).Get("rects"); })) return;
                if (((System.Collections.ICollection)rects).Count == 0) { Say(T("There is no text there. Drag along the words.", "لا يوجد نص هنا. اسحب بمحاذاة الكلمات."), false); return; }
                await Edit("mark", new { page, rects, style = mode, color });
                break;
            case "note":
                string note = Ask(T("Note", "ملاحظة"), T("Write the note", "اكتب الملاحظة"), "", true);
                if (!String.IsNullOrWhiteSpace(note)) await Edit("note", new { page, x, y, text = note, color });
                break;
            case "text":
                string words = Ask(T("Add text", "إضافة نص"), T("Write the text", "اكتب النص"), "", true);
                if (!String.IsNullOrWhiteSpace(words)) await Edit("text", new { page, x, y, text = words, color, size = 14, w = click ? 0 : w });
                break;
            case "ink":
                if (stroke.Count > 1) await Edit("ink", new { page, strokes = new[] { stroke.Select(p => new[] { p.X / s, p.Y / s }).ToArray() }, color });
                break;
            case "rectangle": case "ellipse":
                if (!click) await Edit("shape", new { page, x, y, w, h, kind = mode, color });
                break;
            case "sign":
                await Edit("picture", new { page, x, y, w = click ? 150 : w, file = signature, signature = true });
                break;
            case "redact":
                if (click) return;
                if (!hidden.ContainsKey(page)) hidden[page] = new List<RectangleF>();
                hidden[page].Add(new RectangleF((float)x, (float)y, (float)w, (float)h));
                Rebuild();
                Say(T("Covered parts are still in the file until you press “Remove for good”.", "الأجزاء المغطاة ما زالت داخل الملف حتى تضغط «احذفها نهائيًا»."), false);
                break;
            case "edit":
                if (lines == null) return;
                var line = lines.FirstOrDefault(l => D(l, "x") - 2 <= x && x <= D(l, "x") + D(l, "w") + 2 && D(l, "y") - 2 <= y && y <= D(l, "y") + D(l, "h") + 2);
                if (line == null) return;
                string before = line.Text("text"), after = Ask(T("Edit text", "تعديل النص"), T("New words for this line", "الكلمات الجديدة لهذا السطر"), before);
                if (after != null && after != before) await Edit("replace", new { page, index = line.Number("index"), text = after, before });
                break;
        }
    }
    static double D(Dictionary<string, object> map, string key) { return Convert.ToDouble(map[key]); }

    async Task Redact() {
        if (!Confirm(T("Remove everything under the black boxes for good? Those pages become pictures with safe searchable text. You can still Undo until you save.",
            "هل تريد حذف كل ما تحت المربعات السوداء نهائيًا؟ ستتحول هذه الصفحات إلى صور مع نص آمن قابل للبحث. يمكنك التراجع قبل الحفظ."))) return;
        var areas = hidden.Where(p => p.Value.Count > 0).ToDictionary(p => p.Key.ToString(), p => (object)p.Value.Select(r => new[] { r.X, r.Y, r.Width, r.Height }).ToArray());
        if (!await Edit("redact", new { areas })) return;
        hidden.Clear(); Rebuild();
        Say(T("Removed and checked. Save to keep it.", "تم الحذف والتحقق منه. احفظ الملف لتثبيته."), false);
    }

    bool PickSignature() {
        using (var box = new Form { Text = T("Your signature", "توقيعك"), Font = Font, StartPosition = FormStartPosition.CenterParent, BackColor = host.Canvas, ForeColor = host.Ink, ShowInTaskbar = false,
            FormBorderStyle = FormBorderStyle.FixedDialog, MinimizeBox = false, MaximizeBox = false, ClientSize = new Size(Px(460), Px(270)), RightToLeft = RightToLeft, RightToLeftLayout = host.Arabic }) {
            var pad = new SignaturePad { Dock = DockStyle.Top, Height = Px(170), BackColor = Color.White, RightToLeft = RightToLeft.No, AccessibleName = T("Draw here", "ارسم هنا") };
            var ok = Button(T("Use it", "استخدمه"), null, "signUse", true); ok.DialogResult = DialogResult.OK;
            var image = Button(T("Choose a picture…", "اختر صورة…"), delegate { var f = PickFiles(new[] { ".png", ".jpg", ".jpeg", ".webp", ".bmp" }, false); if (f.Length > 0) { signature = f[0]; box.DialogResult = DialogResult.Yes; } }, "signPicture");
            var clear = Button(T("Clear", "مسح"), delegate { pad.Clear(); }, "signClear");
            var layout = Stack(); layout.Dock = DockStyle.Fill; layout.AutoSize = false; layout.Padding = new Padding(10);
            layout.Controls.Add(Text(T("Draw your signature with the mouse, pen or finger.", "ارسم توقيعك بالفأرة أو القلم أو الإصبع."))); layout.Controls.Add(pad); layout.Controls.Add(Row(ok, clear, image));
            box.Controls.Add(layout);
            var answer = box.ShowDialog(FindForm());
            if (answer == DialogResult.Yes) return true;
            if (answer != DialogResult.OK || pad.Empty) return false;
            signature = Path.Combine(host.Tools.Session, "signature-" + Guid.NewGuid().ToString("N") + ".png");
            pad.Save(signature);
            return true;
        }
    }

    async Task Form() {
        List<Dictionary<string, object>> fields = null;
        if (!await Work(T("Reading the form…", "جارٍ قراءة النموذج…"), async (p, c) => { fields = Reply.Rows((await host.Tools.Api("pdf.fields", new { path = Now }, p, c)).Get("items")); })) return;
        fields = fields.Where(f => !f.Flag("readonly")).ToList();
        if (fields.Count == 0) { Say(T("This PDF has no form fields. Use “Add text” to write on it.", "لا توجد خانات في هذا الملف. استخدم «إضافة نص» للكتابة عليه."), false); return; }
        using (var box = new Form { Text = T("Fill the form", "املأ النموذج"), Font = Font, StartPosition = FormStartPosition.CenterParent, BackColor = host.Canvas, ForeColor = host.Ink, ShowInTaskbar = false,
            ClientSize = new Size(Px(560), Px(500)), RightToLeft = RightToLeft, RightToLeftLayout = host.Arabic, MinimizeBox = false }) {
            var scroll = new Panel { Dock = DockStyle.Fill, AutoScroll = true, Padding = new Padding(12) };
            var stack = Stack(); stack.Dock = DockStyle.Top;
            var answers = new Dictionary<string, Func<string>>();
            foreach (var field in fields) {
                string value = field.Text("value"), label = field.Text("label"), key = field.Text("index");
                var options = Reply.Words(field.Get("options"));
                Control input;
                if (field.Text("kind") == "text") { var text = Input(value, label, 300); if (field.Flag("multiline")) { text.Multiline = true; text.Height = Px(70); } answers[key] = () => text.Text; input = text; }
                else if (field.Text("kind") == "check") { var check = Check("", value != ""); check.AccessibleName = label; string on = options.FirstOrDefault() ?? "Yes"; answers[key] = () => check.Checked ? on : ""; input = check; }
                else { var all = new[] { "" }.Concat(options).ToList(); var list = Choice(label, all, all.IndexOf(value)); answers[key] = () => Convert.ToString(list.SelectedItem); input = list; }
                stack.Controls.Add(Row(Inline(label + (field.Flag("required") ? " *" : "")), input));
            }
            var ok = Button(T("Fill", "املأ"), null, "formFill", true); ok.DialogResult = DialogResult.OK;
            var cancel = Button(T("Cancel", "إلغاء"), null); cancel.DialogResult = DialogResult.Cancel; box.CancelButton = cancel;
            var foot = Row(ok, cancel); foot.Dock = DockStyle.Bottom;
            scroll.Controls.Add(stack); box.Controls.Add(scroll); box.Controls.Add(foot);
            if (box.ShowDialog(FindForm()) != DialogResult.OK) return;
            var values = new Dictionary<string, object>();
            foreach (var field in fields) { string now = answers[field.Text("index")](); if (now != field.Text("value")) values[field.Text("index")] = now; }
            if (values.Count > 0) await Edit("fill", new { values });
        }
    }

    async Task Comments() {
        List<Dictionary<string, object>> items = null;
        if (!await Work(T("Reading…", "جارٍ القراءة…"), async (p, c) => { items = Reply.Rows((await host.Tools.Api("pdf.comments", new { path = Now }, p, c)).Get("items")); })) return;
        if (items.Count == 0) { Say(T("There are no comments or drawings.", "لا توجد تعليقات أو رسومات."), false); return; }
        Dictionary<string, object> chosen = null; bool flatten = false;
        using (var box = new Form { Text = T("Comments and drawings", "التعليقات والرسومات"), Font = Font, StartPosition = FormStartPosition.CenterParent, BackColor = host.Canvas, ForeColor = host.Ink, ShowInTaskbar = false,
            ClientSize = new Size(Px(560), Px(400)), RightToLeft = RightToLeft, RightToLeftLayout = host.Arabic, MinimizeBox = false }) {
            var list = List(300, T("Page", "صفحة"), 15, T("Kind", "النوع"), 25, T("Text", "النص"), 60); list.Dock = DockStyle.Fill;
            foreach (var item in items) list.Items.Add(new ListViewItem(new[] { (item.Number("page") + 1).ToString(), item.Text("kind"), item.Text("text") }) { Tag = item });
            var remove = Button(T("Remove the selected one", "احذف المحدد"), delegate { if (list.SelectedItems.Count == 1) { chosen = (Dictionary<string, object>)list.SelectedItems[0].Tag; box.DialogResult = DialogResult.OK; } }, "commentRemove");
            var fix = Button(T("Make all part of the page", "ثبّت الكل داخل الصفحة"), delegate { flatten = true; box.DialogResult = DialogResult.OK; }, "commentFlatten", false, T("Nobody can move or remove them afterwards.", "لن يستطيع أحد تحريكها أو حذفها بعد ذلك."));
            var foot = Row(remove, fix); foot.Dock = DockStyle.Bottom;
            box.Controls.Add(list); box.Controls.Add(foot);
            if (box.ShowDialog(FindForm()) != DialogResult.OK) return;
        }
        if (flatten) await Edit("flatten", new { forms = false });
        else await Edit("uncomment", new { page = chosen.Number("page"), index = chosen.Number("index") });
    }

    protected override void Dispose(bool disposing) {
        if (disposing) { hint.Dispose(); if (picture != null) picture.Dispose(); if (looks != null) looks.Dispose(); }
        base.Dispose(disposing);
    }

    sealed class PageCanvas : Control
    {
        readonly PdfEditPage owner;
        bool down;
        PointF from, to;
        Point grab;
        List<PointF> stroke = new List<PointF>();

        internal PageCanvas(PdfEditPage owner) {
            this.owner = owner;
            SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.UserPaint | ControlStyles.Selectable, true);
        }

        protected override void OnPaint(PaintEventArgs e) {
            if (owner.picture == null) { e.Graphics.Clear(owner.host.Canvas); return; }
            var g = e.Graphics;
            g.DrawImage(owner.picture, new Rectangle(Point.Empty, owner.picture.Size));
            g.SmoothingMode = SmoothingMode.AntiAlias;
            float s = (float)owner.Scale;
            List<RectangleF> boxes;
            if (owner.hidden.TryGetValue(owner.page, out boxes)) foreach (var r in boxes) g.FillRectangle(Brushes.Black, r.X * s, r.Y * s, r.Width * s, r.Height * s);
            if (owner.mode == "edit" && owner.lines != null) using (var pen = new Pen(Color.FromArgb(120, owner.host.Accent)))
                foreach (var l in owner.lines) g.DrawRectangle(pen, (float)D(l, "x") * s - 1, (float)D(l, "y") * s - 1, (float)D(l, "w") * s + 2, (float)D(l, "h") * s + 2);
            if (!down) return;
            var box = RectangleF.FromLTRB(Math.Min(from.X, to.X), Math.Min(from.Y, to.Y), Math.Max(from.X, to.X), Math.Max(from.Y, to.Y));
            using (var pen = new Pen(owner.mode == "redact" ? Color.Black : ColorTranslator.FromHtml(owner.color), 2)) {
                if (owner.mode == "ink" && stroke.Count > 1) g.DrawLines(pen, stroke.ToArray());
                else if (owner.mode == "ellipse") g.DrawEllipse(pen, box);
                else if (owner.mode != "ink" && owner.mode != "hand" && owner.mode != "edit") g.DrawRectangle(pen, box.X, box.Y, box.Width, box.Height);
            }
        }

        protected override void OnMouseDown(MouseEventArgs e) {
            Focus();
            if (e.Button != MouseButtons.Left || owner.Working) return;
            down = true; from = to = e.Location; grab = Cursor.Position; stroke = new List<PointF> { e.Location }; Capture = true;
        }
        protected override void OnMouseMove(MouseEventArgs e) {
            Cursor = owner.mode == "hand" ? Cursors.Hand : owner.mode == "edit" ? Cursors.IBeam : Cursors.Cross;
            if (!down) return;
            to = e.Location;
            if (owner.mode == "hand") {
                var scroll = (ScrollableControl)Parent;
                scroll.AutoScrollPosition = new Point(-scroll.AutoScrollPosition.X - (Cursor.Position.X - grab.X), -scroll.AutoScrollPosition.Y - (Cursor.Position.Y - grab.Y));
                grab = Cursor.Position;
                return;
            }
            if (owner.mode == "ink") stroke.Add(e.Location);
            Invalidate();
        }
        protected override async void OnMouseUp(MouseEventArgs e) {
            if (!down) return;
            down = false; Capture = false; Invalidate();
            await owner.Finish(from, e.Location, stroke);
        }
    }
}

internal sealed class SignaturePad : Control
{
    readonly List<List<Point>> strokes = new List<List<Point>>();
    internal SignaturePad() { SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.UserPaint, true); Cursor = Cursors.Cross; }
    internal bool Empty { get { return !strokes.Any(s => s.Count > 1); } }
    internal void Clear() { strokes.Clear(); Invalidate(); }
    protected override void OnMouseDown(MouseEventArgs e) { strokes.Add(new List<Point> { e.Location }); }
    protected override void OnMouseMove(MouseEventArgs e) { if (e.Button == MouseButtons.Left && strokes.Count > 0) { strokes[strokes.Count - 1].Add(e.Location); Invalidate(); } }
    protected override void OnPaint(PaintEventArgs e) { e.Graphics.Clear(Color.White); Draw(e.Graphics, 1); e.Graphics.DrawRectangle(Pens.Gray, 0, 0, Width - 1, Height - 1); }
    void Draw(Graphics g, int scale) {
        g.SmoothingMode = SmoothingMode.AntiAlias;
        using (var pen = new Pen(Color.FromArgb(20, 40, 110), 2.4f * scale) { StartCap = LineCap.Round, EndCap = LineCap.Round, LineJoin = LineJoin.Round })
            foreach (var stroke in strokes.Where(s => s.Count > 1)) g.DrawLines(pen, stroke.Select(p => new Point(p.X * scale, p.Y * scale)).ToArray());
    }
    internal void Save(string path) {
        var points = strokes.SelectMany(s => s).ToList();
        int left = points.Min(p => p.X) - 4, top = points.Min(p => p.Y) - 4, width = points.Max(p => p.X) - left + 4, height = points.Max(p => p.Y) - top + 4;
        using (var image = new Bitmap(width * 3, height * 3)) {
            using (var g = Graphics.FromImage(image)) { g.TranslateTransform(-left * 3, -top * 3); Draw(g, 3); }
            image.Save(path, System.Drawing.Imaging.ImageFormat.Png);
        }
    }
}
