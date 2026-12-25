using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using System.Windows.Forms;

// Mo Archive: look inside, open one file, take what you need. Changes keep the earlier archive beside the new one.
internal sealed class ArchivePage : ToolPage
{
    internal static readonly string[] Kinds = { ".zip", ".7z", ".rar", ".tar", ".gz", ".tgz", ".xz", ".bz2", ".cab", ".iso" };
    string path, password = "", filter = "";
    bool writable, loaded;
    List<Dictionary<string, object>> items = new List<Dictionary<string, object>>();
    ListView list;

    internal ArchivePage(IToolHost host, string start) : base(host) { path = start; body.AutoScroll = false; body.Padding = new Padding(12, 8, 12, 8); }
    internal override string Title { get { return path == null ? T("Mo Archive", "أرشيف مو") : Path.GetFileName(path); } }
    internal override async void Start() { if (path != null) await Load(); }
    internal override bool Take(string[] files) {
        if (path == null) { path = files.FirstOrDefault(f => Kinds.Contains(Path.GetExtension(f).ToLowerInvariant())); if (path != null) Start(); return path != null; }
        if (!writable) return false;
        var ignored = Change("add", new string[0], files, "");
        return true;
    }

    // Asks for the password only when the archive needs one.
    async Task<bool> Guarded(string label, Func<Action<double, string>, System.Threading.CancellationToken, Task> work) {
        while (true) {
            string locked = null;
            bool done = await Work(label, async (p, c) => {
                try { await work(p, c); }
                catch (ToolFailure failure) {
                    if (failure.English.IndexOf("password", StringComparison.OrdinalIgnoreCase) < 0) throw;
                    locked = host.Arabic ? failure.Arabic : failure.English;
                }
            });
            if (locked == null || IsDisposed) return done;
            string next = Ask(Path.GetFileName(path), locked, "", false, true);
            if (next == null) return false;
            password = next;
        }
    }

    async Task Load() {
        bool good = await Guarded(T("Reading the archive…", "جارٍ قراءة الأرشيف…"), async (p, c) => {
            var reply = await host.Tools.Api("archive.list", new { path, password }, p, c);
            items = Reply.Rows(reply.Get("items")).Where(i => !i.Flag("folder")).ToList(); writable = reply.Flag("writable");
        });
        if (IsDisposed) return;
        if (!good && !loaded) path = null;
        loaded = loaded || good;
        Rebuild();
    }

    string[] Chosen() { return list.SelectedItems.Cast<ListViewItem>().Select(i => (string)i.Tag).ToArray(); }

    protected override void Build(TableLayoutPanel stack) {
        if (path == null || !loaded) {
            stack.Controls.Add(Text(T("Mo Archive", "أرشيف مو"), 19, true));
            if (path == null) stack.Controls.Add(DropBox(T("Drop an archive here, or click to choose it\nZIP  7Z  RAR  TAR  GZ  ISO", "اسحب أرشيفًا إلى هنا، أو اضغط لاختياره\nZIP  7Z  RAR  TAR  GZ  ISO"), delegate { var f = PickFiles(Kinds, false); if (f.Length > 0) Take(f); }));
            return;
        }
        var top = Row(Button(T("Extract all…", "فك الكل…"), async delegate { await Extract(new string[0]); }, "archiveAll", true),
            Button(T("Extract selected…", "فك المحدد…"), async delegate { if (Chosen().Length > 0) await Extract(Chosen()); else Say(T("Select files first.", "حدد الملفات أولًا."), false); }, "archiveSome"),
            Button(T("Open", "فتح"), async delegate { await Peek(); }, "archiveOpen"));
        if (writable) {
            top.Controls.Add(Button(T("Add files…", "إضافة ملفات…"), async delegate { var f = PickFiles(null); if (f.Length > 0) await Change("add", new string[0], f, ""); }, "archiveAdd"));
            top.Controls.Add(Button(T("Rename…", "إعادة تسمية…"), async delegate {
                var one = Chosen(); if (one.Length != 1) { Say(T("Select one file.", "حدد ملفًا واحدًا."), false); return; }
                string name = Ask(Title, T("New name", "الاسم الجديد"), one[0]); if (!String.IsNullOrWhiteSpace(name) && name != one[0]) await Change("rename", one, new string[0], name); }, "archiveRename"));
            top.Controls.Add(Button(T("Delete", "حذف"), async delegate {
                var some = Chosen(); if (some.Length > 0 && Confirm(T("Delete " + some.Length + " file(s) from the archive? The earlier archive is kept beside it.", "حذف الملفات المحددة (" + some.Length + ") من الأرشيف؟ ستبقى النسخة السابقة بجانبه."))) await Change("delete", some, new string[0], ""); }, "archiveDelete"));
        }
        var search = Input(filter, T("Filter", "تصفية"), 240); search.Name = "archiveFilter";
        var second = Row(Inline(T("Filter", "تصفية")), search, Inline(T(items.Count + " files, ", "عدد الملفات: " + items.Count + "، ") + Size(items.Sum(i => i.Number("size")), host.Arabic)));
        list = List(300, T("Name", "الاسم"), 62, T("Size", "الحجم"), 15, T("Date", "التاريخ"), 23); list.Name = "archiveFiles"; list.AccessibleName = T("Files in the archive", "الملفات داخل الأرشيف");
        Action fill = delegate {
            list.BeginUpdate(); list.Items.Clear();
            list.Items.AddRange(items.Where(i => i.Text("name").IndexOf(filter, StringComparison.CurrentCultureIgnoreCase) >= 0).Take(5000)
                .Select(i => new ListViewItem(new[] { (i.Flag("locked") ? "🔒 " : "") + i.Text("name"), Size(i.Number("size"), host.Arabic), i.Text("date") }) { Tag = i.Text("name"), ToolTipText = i.Text("name") }).ToArray());
            list.EndUpdate();
        };
        fill();
        search.TextChanged += delegate { filter = search.Text; fill(); };
        list.DoubleClick += async delegate { await Peek(); };
        stack.Controls.Add(top); stack.Controls.Add(second); stack.Controls.Add(list);
        FillHeight(stack, list, null, top, second);
    }

    async Task Extract(string[] names) {
        string target = PickFolder(T("Extract into", "فك الضغط في")); if (target == null) return;
        string made = null;
        if (await Guarded(T("Extracting…", "جارٍ فك الضغط…"), async (p, c) => { made = (await host.Tools.Api("archive.take", new { path, names, target, password }, p, c)).Text("path"); })) { Say(T("Done.", "تم."), false); host.Reveal(made); }
    }

    internal async Task Peek() {
        var one = Chosen(); if (one.Length != 1) { Say(T("Select one file.", "حدد ملفًا واحدًا."), false); return; }
        if (!host.CanOpen(one[0])) { Say(T("MoDocs has no viewer for this type. Extract it instead.", "لا يوجد عارض لهذا النوع في MoDocs. فك ضغطه بدلًا من ذلك."), false); return; }
        string file = null;
        if (await Guarded(T("Opening…", "جارٍ الفتح…"), async (p, c) => { file = (await host.Tools.Api("archive.peek", new { path, name = one[0], password }, p, c)).Text("path"); })) await host.OpenFile(file);
    }

    async Task Change(string action, string[] names, string[] files, string new_name) {
        if (!await Guarded(T("Updating the archive…", "جارٍ تحديث الأرشيف…"), (p, c) => host.Tools.Api("archive.change", new { path, action, names, files, new_name, password }, p, c))) return;
        await Load();
        Say(T("Updated. The earlier archive is beside it.", "تم التحديث. النسخة السابقة بجانبه."), false);
    }
}
