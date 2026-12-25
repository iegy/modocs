using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using System.Windows.Forms;

// Every local tool behind one short path: choose files, choose what to do, press one button.
// Cards, options and accepted files all come from the tool service's own declarations.
internal sealed class ToolboxPage : ToolPage
{
    List<Dictionary<string, object>> tools, categories;
    readonly List<string> files = new List<string>();
    Dictionary<string, object> tool;
    readonly Dictionary<string, object> values = new Dictionary<string, object>();
    List<Dictionary<string, object>> results;
    string query = "", output;
    bool more;

    internal ToolboxPage(IToolHost host, string[] start = null, string open = null) : base(host) {
        if (start != null) Add(start);
        pending = open;
    }
    string pending;

    internal override string Title { get { return T("Mo Tools", "أدوات مو"); } }

    internal override async void Start() { await Load(); }

    internal async Task Load() {
        await Work(T("Preparing the tools…", "جارٍ تجهيز الأدوات…"), async (progress, cancel) => {
            var manifest = await host.Tools.Manifest();
            tools = Reply.Rows(manifest["tools"]); categories = Reply.Rows(manifest["categories"]);
        });
        if (IsDisposed) return;
        if (pending != null && tools != null) Open(tools.FirstOrDefault(t => t.Text("key") == pending));
        else Rebuild();
    }

    internal override bool Take(string[] dropped) {
        results = null;
        Add(dropped);
        Rebuild();
        return true;
    }

    void Add(IEnumerable<string> more) {
        foreach (string path in more)
            if (File.Exists(path) && !files.Contains(path, StringComparer.OrdinalIgnoreCase)) files.Add(path);
    }

    static bool Accepts(Dictionary<string, object> item, string path) {
        var kinds = Reply.Words(item["inputs"]);
        return kinds.Contains("*") || kinds.Contains(Path.GetExtension(path).ToLowerInvariant());
    }

    internal void Open(Dictionary<string, object> item) {
        if (item == null) { Rebuild(); return; }
        tool = item; results = null; more = false; values.Clear();
        foreach (var option in Reply.Rows(tool["params"])) values[option.Text("name")] = option.Get("default");
        Say("", false);
        body.AutoScrollPosition = Point.Empty;
        Rebuild();
    }

    protected override void Build(TableLayoutPanel page) {
        if (tools == null) {
            page.Controls.Add(Text(T("Preparing the tools…", "جارٍ تجهيز الأدوات…"), 13));
            if (!Working) page.Controls.Add(Row(Button(T("Try again", "حاول مرة أخرى"), async delegate { await Load(); })));
        }
        else if (tool == null) BuildChoices(page);
        else BuildTool(page);
    }

    // ----- step one: what do you want to do? -----
    void BuildChoices(TableLayoutPanel page) {
        page.Controls.Add(Text(T("What would you like to do?", "ماذا تريد أن تفعل؟"), 19, true));
        if (files.Count == 0) {
            page.Controls.Add(DropBox(T("Drop files here, or click to choose them.\nYou will then see only the tools that suit them.",
                "اسحب الملفات إلى هنا، أو اضغط لاختيارها.\nستظهر لك الأدوات المناسبة لها فقط."), delegate { Add(PickFiles(null)); Rebuild(); }, 74));
        } else {
            page.Controls.Add(Row(Inline(files.Count == 1 ? Path.GetFileName(files[0]) : T(files.Count + " files chosen", "عدد الملفات المختارة: " + files.Count)),
                Button(T("Clear", "إلغاء الاختيار"), delegate { files.Clear(); Rebuild(); }, "clearFiles")));
        }
        var search = Input(query, T("Search the tools", "ابحث في الأدوات"), 360);
        search.Name = "toolSearch";
        page.Controls.Add(Row(Inline(T("Search", "بحث")), search));
        var shelf = Stack();
        page.Controls.Add(shelf);
        FillShelf(shelf);
        search.TextChanged += delegate {
            query = search.Text;
            shelf.SuspendLayout();
            while (shelf.Controls.Count > 0) shelf.Controls[0].Dispose();
            FillShelf(shelf);
            shelf.ResumeLayout(true);
        };
    }

    static readonly string[,] Pages = {
        { "pdfedit", "Edit a PDF", "تعديل PDF", "Move pages, highlight, write, sign and fill forms.", "ترتيب الصفحات والتظليل والكتابة والتوقيع وملء النماذج.", ".pdf" },
        { "studio", "TMO Studio", "TMO Studio", "Write and edit TMO documents, the open Arabic-first format.", "اكتب وعدّل مستندات TMO، الصيغة المفتوحة التي تبدأ بالعربية.", ".tmo" },
        { "archive", "Mo Archive", "أرشيف مو", "Look inside ZIP, 7Z, RAR and ISO, open one file or change it.", "تصفح ZIP و7Z وRAR وISO، وافتح ملفًا منه أو عدّله.", ".zip .7z .rar .tar .gz .tgz .xz .bz2 .cab .iso" },
        { "text", "Text files", "الملفات النصية", "Edit text, Markdown, HTML, JSON and XML in any encoding.", "تعديل النص وماركداون وHTML وJSON وXML بأي ترميز.", ".txt .md .markdown .html .htm .json .xml .log .ini .css .js .yml .yaml .srt" },
        { "book", "Read a book", "قراءة كتاب", "EPUB books with contents and larger text.", "كتب EPUB مع الفهرس وتكبير النص.", ".epub" },
        { "automation", "Mo Automation", "أتمتة مو", "Several steps on many files with one press.", "عدة خطوات على ملفات كثيرة بضغطة واحدة.", "" },
        { "vault", "Mo Vault", "خزنة مو", "Keep private files encrypted on this PC.", "احفظ ملفاتك الخاصة مشفّرة على هذا الجهاز.", "" },
        { "drop", "Mo Drop", "مو دروب", "Send and receive files with a phone over Wi‑Fi.", "إرسال واستقبال الملفات مع الهاتف عبر الواي فاي.", "" },
        { "versions", "Time Machine", "آلة الزمن", "See and restore earlier versions of a file.", "اعرض النسخ السابقة من الملف واسترجعها.", "" },
        { "compare", "Compare two files", "مقارنة ملفين", "See exactly what changed.", "اعرف ما الذي تغيّر بالضبط.", "" },
        { "rename", "Rename many files", "إعادة تسمية ملفات كثيرة", "Preview first, undo later.", "معاينة قبل التنفيذ مع إمكانية التراجع.", "" },
        { "find", "Find in folders", "بحث في المجلدات", "Search names and the words inside; find duplicates.", "ابحث في الأسماء والكلمات داخل الملفات، واكتشف الملفات المكررة.", "" },
    };
    static readonly Dictionary<string, Color> Colors = new Dictionary<string, Color> {
        { "pdf", Color.Firebrick }, { "convert", Color.RoyalBlue }, { "image", Color.Teal }, { "scan", Color.DarkOrange },
        { "archive", Color.Sienna }, { "protect", Color.SeaGreen }, { "file", Color.SlateBlue } };

    static string Fold(string text) {
        return text.ToLowerInvariant().Replace('أ', 'ا').Replace('إ', 'ا').Replace('آ', 'ا').Replace('ة', 'ه').Replace('ى', 'ي').Replace("ـ", "");
    }

    void FillShelf(TableLayoutPanel shelf) {
        var words = Fold(query).Split(new[] { ' ' }, StringSplitOptions.RemoveEmptyEntries);
        Func<string, bool> matches = text => { string folded = Fold(text); return words.All(w => folded.Contains(w)); };
        var size = new Size(Px(236), Px(82));
        shelf.SuspendLayout();
        var pages = Row(); pages.SuspendLayout();
        for (int i = 0; i < Pages.GetLength(0); i++) {
            string name = Pages[i, 0], kind = Pages[i, 5];
            if (!matches(Pages[i, 1] + " " + Pages[i, 2] + " " + Pages[i, 3] + " " + Pages[i, 4])) continue;
            if (kind != "" && files.Count > 0 && files.Any(f => !kind.Split(' ').Contains(Path.GetExtension(f).ToLowerInvariant()))) continue;
            var card = new ToolCard(host, host.Arabic ? Pages[i, 2] : Pages[i, 1], host.Arabic ? Pages[i, 4] : Pages[i, 3], host.Accent, size) { Name = "page." + name };
            card.Click += delegate { host.ShowPage(name, files.ToArray()); };
            pages.Controls.Add(card);
        }
        pages.ResumeLayout(false);
        bool any = pages.Controls.Count > 0;
        if (any) { shelf.Controls.Add(Heading(T("Workspaces", "مساحات العمل"))); shelf.Controls.Add(pages); }
        foreach (var category in categories) {
            var row = Row(); row.SuspendLayout();
            foreach (var item in tools.Where(t => t.Text("category") == category.Text("key"))) {
                if (!matches(item.Text("en") + " " + item.Text("ar") + " " + item.Text("hint_en") + " " + item.Text("hint_ar"))) continue;
                if (files.Count > 0 && !files.All(f => Accepts(item, f))) continue;
                var chosen = item;
                var card = new ToolCard(host, item.Label(host.Arabic), item.Label(host.Arabic, "hint_"), Colors[item.Text("category")], size) { Name = item.Text("key") };
                card.Click += delegate { Open(chosen); };
                row.Controls.Add(card);
            }
            row.ResumeLayout(false);
            if (row.Controls.Count == 0) { row.Dispose(); continue; }
            any = true;
            shelf.Controls.Add(Heading(category.Label(host.Arabic)));
            shelf.Controls.Add(row);
        }
        if (!any) shelf.Controls.Add(Text(T("No tool matches. Try a shorter word.", "لا توجد أداة مطابقة. جرّب كلمة أقصر.")));
        shelf.ResumeLayout(false);
    }

    // ----- step two: files, options, one button -----
    void BuildTool(TableLayoutPanel page) {
        page.Controls.Add(Row(Button(T("All tools", "كل الأدوات"), delegate { tool = null; results = null; Say("", false); body.AutoScrollPosition = Point.Empty; Rebuild(); }, "back")));
        page.Controls.Add(Text(tool.Label(host.Arabic), 19, true));
        page.Controls.Add(Text(tool.Label(host.Arabic, "hint_")));
        if (results != null) { BuildResults(page); return; }

        var kinds = Reply.Words(tool["inputs"]);
        string mode = tool.Text("mode");
        int step = 1;
        if (kinds.Count > 0) {
            page.Controls.Add(Heading(step++ + ". " + (mode == "join" ? T("Files, in order", "الملفات بالترتيب") : T("Files", "الملفات"))));
            BuildFiles(page, kinds, mode == "join");
        }
        var options = Reply.Rows(tool["params"]);
        if (options.Count > 0) {
            page.Controls.Add(Heading(step++ + ". " + T("Options", "الخيارات")));
            foreach (var option in options.Where(o => !o.Flag("advanced"))) page.Controls.Add(Field(option, values));
            var hidden = options.Where(o => o.Flag("advanced")).ToList();
            if (hidden.Count > 0) {
                var extra = Stack();
                foreach (var option in hidden) extra.Controls.Add(Field(option, values));
                extra.Visible = more;
                var toggle = Button(more ? T("Fewer options", "خيارات أقل") : T("More options", "خيارات إضافية"), null, "moreOptions");
                toggle.Click += delegate {
                    more = !more; extra.Visible = more;
                    toggle.Text = toggle.AccessibleName = more ? T("Fewer options", "خيارات أقل") : T("More options", "خيارات إضافية");
                };
                page.Controls.Add(Row(toggle));
                page.Controls.Add(extra);
            }
        }
        if (mode != "report") {
            page.Controls.Add(Heading(step + ". " + T("Save the result", "حفظ النتيجة")));
            var place = Inline(output ?? T("Beside the original file", "بجانب الملف الأصلي"));
            page.Controls.Add(Row(place, Button(T("Choose a folder…", "اختر مجلدًا…"), delegate {
                output = PickFolder(T("Where should the result be saved?", "أين تُحفظ النتيجة؟")) ?? output;
                place.Text = output ?? place.Text;
            }, "outputFolder")));
        }
        page.Controls.Add(Row(Button(mode == "report" ? T("Check", "افحص") : T("Start", "ابدأ"), async delegate { await Run(); }, "run", true),
            Inline(T("The original files are never changed.", "الملفات الأصلية لا تتغير أبدًا."))));
    }

    void BuildFiles(TableLayoutPanel page, List<string> kinds, bool ordered) {
        if (files.Count == 0) {
            page.Controls.Add(DropBox(T("Drop files here, or click to choose them", "اسحب الملفات إلى هنا، أو اضغط لاختيارها") + (kinds.Contains("*") ? "" : "\n" +
                String.Join("  ", kinds.Take(9).Select(k => k.TrimStart('.').ToUpperInvariant()))), delegate { Add(PickFiles(kinds)); Rebuild(); }));
            if (kinds.Contains(".png")) page.Controls.Add(Row(Scanner()));
            return;
        }
        var list = List(Math.Min(210, 52 + files.Count * 21), T("Name", "الاسم"), 55, T("Folder", "المجلد"), 45);
        list.Name = "files"; list.AccessibleName = T("Chosen files", "الملفات المختارة");
        foreach (string path in files) {
            var item = new ListViewItem(new[] { Path.GetFileName(path), Path.GetDirectoryName(path) }) { ToolTipText = path };
            if (!Accepts(tool, path)) { item.Text += T("  — not suitable for this tool", "  — لا يناسب هذه الأداة"); item.ForeColor = Color.Firebrick; }
            list.Items.Add(item);
        }
        page.Controls.Add(list);
        var actions = Row(Button(T("Add files…", "إضافة ملفات…"), delegate { Add(PickFiles(kinds)); Rebuild(); }, "addFiles"),
            Button(T("Remove", "إزالة"), delegate {
                var marked = list.SelectedIndices.Cast<int>().OrderByDescending(i => i).ToList();
                if (marked.Count == 0) files.Clear(); else foreach (int i in marked) files.RemoveAt(i);
                Rebuild();
            }, "removeFiles", false, T("Removes the selected files, or all of them when none is selected.", "يزيل الملفات المحددة، أو كلها إذا لم تحدد شيئًا.")));
        if (kinds.Contains(".png")) actions.Controls.Add(Scanner());
        if (ordered && files.Count > 1) {
            actions.Controls.Add(Button(T("Move up", "لأعلى"), delegate { Move(list, -1); }, "moveUp"));
            actions.Controls.Add(Button(T("Move down", "لأسفل"), delegate { Move(list, 1); }, "moveDown"));
        }
        page.Controls.Add(actions);
    }

    Button Scanner() { return Button(T("From a scanner…", "من ماسح ضوئي…"), delegate { Scan(); }, "fromScanner"); }

    // Windows' own scanning window. Each page is kept as a file in Pictures, then used like any other picture.
    internal void Scan() {
        var kind = Type.GetTypeFromProgID("WIA.CommonDialog");
        if (kind == null) { Say(T("Windows image scanning is not available on this PC.", "خدمة المسح الضوئي في ويندوز غير متاحة على هذا الجهاز."), true); return; }
        object dialog = null, image = null;
        try {
            dialog = Activator.CreateInstance(kind);
            // Scanner, colour, best quality, PNG, ask which device, use the device's window, no error when cancelled.
            image = kind.InvokeMember("ShowAcquireImage", System.Reflection.BindingFlags.InvokeMethod, null, dialog,
                new object[] { 1, 1, 131072, "{B96B3CAF-0728-11D3-9D7B-0000F81EF32E}", false, true, false });
            if (image == null) return;
            string folder = Directory.CreateDirectory(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.MyPictures), "MoDocs Scans")).FullName;
            // Some devices ignore the asked format, so read what came back and always write PNG.
            string raw = Path.Combine(folder, ".scan-" + Guid.NewGuid().ToString("N")), file = Path.Combine(folder, DateTime.Now.ToString("yyyy-MM-dd HH-mm-ss") + ".png");
            image.GetType().InvokeMember("SaveFile", System.Reflection.BindingFlags.InvokeMethod, null, image, new object[] { raw });
            try { using (var picture = new Bitmap(raw)) picture.Save(file, System.Drawing.Imaging.ImageFormat.Png); }
            finally { File.Delete(raw); }
            Add(new[] { file }); Rebuild();
            Say(T("Scanned. Press the button again for the next page.", "تم المسح. اضغط الزر مرة أخرى للصفحة التالية."), false);
        }
        catch (System.Reflection.TargetInvocationException ex) { ScanProblem(ex.InnerException); }
        catch (System.Runtime.InteropServices.COMException ex) { ScanProblem(ex); }
        catch (Exception ex) { if (!(ex is IOException) && !(ex is UnauthorizedAccessException) && !(ex is ArgumentException)) throw; ScanProblem(ex); }
        finally {
            if (image != null && System.Runtime.InteropServices.Marshal.IsComObject(image)) System.Runtime.InteropServices.Marshal.ReleaseComObject(image);
            if (dialog != null) System.Runtime.InteropServices.Marshal.ReleaseComObject(dialog);
        }
    }

    void ScanProblem(Exception error) {
        var com = error as System.Runtime.InteropServices.COMException;
        bool none = com != null && com.ErrorCode == unchecked((int)0x80210015);
        Say(none ? T("No scanner was found. Connect it, turn it on and try again.", "لم يتم العثور على ماسح ضوئي. وصّله وشغّله ثم حاول مرة أخرى.") :
            T("The scanner did not send a page. Check it and try again.", "لم يرسل الماسح الضوئي أي صفحة. افحصه ثم حاول مرة أخرى."), true);
    }

    void Move(ListView list, int step) {
        if (list.SelectedIndices.Count != 1) { Say(T("Select one file to move it.", "حدد ملفًا واحدًا لنقله."), false); return; }
        int from = list.SelectedIndices[0], to = from + step;
        if (to < 0 || to >= files.Count) return;
        string path = files[from]; files.RemoveAt(from); files.Insert(to, path);
        var item = list.Items[from]; list.Items.RemoveAt(from); list.Items.Insert(to, item);
        item.Selected = item.Focused = true; list.Focus();
    }

    internal async Task Run() {
        var options = new Dictionary<string, object>(values);
        List<Dictionary<string, object>> records = null;
        bool done = await Work(T("Working…", "جارٍ التنفيذ…"), async (progress, cancel) => {
            records = await host.Tools.Run(tool.Text("key"), Reply.Words(tool["inputs"]).Count == 0 ? new string[0] : files.ToArray(), output, options, progress, cancel);
        });
        if (!done || IsDisposed) return;
        foreach (var option in Reply.Rows(tool["params"])) if (option.Text("type") == "password") values[option.Text("name")] = "";
        results = records;
        body.AutoScrollPosition = Point.Empty;
        Rebuild();
    }

    // ----- step three: what happened -----
    internal List<Dictionary<string, object>> Results { get { return results; } }

    void BuildResults(TableLayoutPanel page) {
        int good = results.Count(r => r.Flag("ok")), bad = results.Count - good;
        var report = results.Count == 1 ? Reply.Map(results[0].Get("report")) : new Dictionary<string, object>();
        if (report.Count > 0) {
            page.Controls.Add(Heading(T("Result", "النتيجة")));
            foreach (var row in Reply.Rows(report.Get("rows"))) {
                string level = row.Text("level");
                Color? color = host.HighContrast || level == "info" ? (Color?)null :
                    WorkspaceTheme.ReadableAccent(level == "good" ? Color.SeaGreen : level == "bad" ? Color.Firebrick : Color.DarkOrange, host.Canvas);
                page.Controls.Add(Text((level == "good" ? "✓  " : level == "info" ? "" : "!  ") + row.Label(host.Arabic), 0, false, color));
            }
        } else {
            var title = Text(bad == 0 ? T("Done", "تم بنجاح") : good == 0 ? T("Nothing was created", "لم يُنشأ أي ملف") : T(good + " done, " + bad + " could not be processed", "تم " + good + "، وتعذر " + bad), 15, true,
                host.HighContrast ? (Color?)null : WorkspaceTheme.ReadableAccent(bad == 0 ? Color.SeaGreen : Color.Firebrick, host.Canvas));
            title.Name = "outcome";
            page.Controls.Add(title);
            if (results.Count <= 12) foreach (var row in results) page.Controls.Add(ResultRow(row));
            else {
                var list = List(300, T("File", "الملف"), 55, T("Result", "النتيجة"), 45);
                foreach (var row in results)
                    list.Items.Add(new ListViewItem(new[] { Path.GetFileName(row.Text(row.Flag("ok") ? "output" : "source")), row.Flag("ok") ? Reply.Map(row.Get("note")).Label(host.Arabic) : row.Label(host.Arabic) }));
                page.Controls.Add(list);
                var first = results.FirstOrDefault(r => r.Flag("ok"));
                if (first != null) page.Controls.Add(Row(Button(T("Show in folder", "إظهار في المجلد"), delegate { host.Reveal(first.Text("output")); }, "reveal")));
            }
        }
        page.Controls.Add(Row(Button(T("Do this again", "تكرار بملفات أخرى"), delegate { files.Clear(); results = null; Rebuild(); }, "again"),
            Button(T("Use another tool on the result", "استخدام أداة أخرى على النتيجة"), delegate {
                var made = results.Where(r => r.Flag("ok")).Select(r => r.Text("output")).Where(File.Exists).ToList();
                if (made.Count > 0) { files.Clear(); Add(made); }
                tool = null; results = null; Rebuild();
            }, "another")));
    }

    Control ResultRow(Dictionary<string, object> row) {
        if (!row.Flag("ok")) return Text("!  " + Path.GetFileName(row.Text("source")) + " — " + row.Label(host.Arabic));
        string path = row.Text("output"), note = Reply.Map(row.Get("note")).Label(host.Arabic);
        var line = Row(Inline("✓  " + Path.GetFileName(path) + (note == "" ? "" : "  (" + note + ")")));
        if (host.CanOpen(path)) line.Controls.Add(Button(T("Open", "فتح"), async delegate { await host.OpenFile(path); }, "openResult"));
        line.Controls.Add(Button(T("Show in folder", "إظهار في المجلد"), delegate { host.Reveal(path); }, "reveal"));
        return line;
    }
}
