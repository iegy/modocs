using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using System.Windows.Forms;

// Rename or sort many files. Nothing moves before the preview, and the last change can be undone.
internal sealed class RenamePage : ToolPage
{
    readonly List<string> files = new List<string>();
    List<Dictionary<string, object>> rows;
    string pattern = "{name}", find = "", replace = "", folder, by = "type";
    int start = 1;
    bool changed, interrupted;

    internal RenamePage(IToolHost host, string[] start) : base(host) { files.AddRange(start); }
    internal override string Title { get { return T("Rename many files", "إعادة تسمية ملفات كثيرة"); } }
    internal override bool Take(string[] more) { files.AddRange(more.Where(m => File.Exists(m) && !files.Contains(m))); rows = null; Rebuild(); return true; }
    internal override async void Start() {
        await Work(T("Checking…", "جارٍ الفحص…"), async (p, c) => { interrupted = Reply.Words((await host.Tools.Api("batch.interrupted", null, p, c)).Get("items")).Count > 0; });
        if (interrupted && !IsDisposed) Rebuild();
    }

    protected override void Build(TableLayoutPanel page) {
        page.Controls.Add(Text(Title, 19, true));
        if (interrupted) page.Controls.Add(Row(Inline(T("The last change was interrupted.", "آخر عملية لم تكتمل.")), Button(T("Put the files back", "أعد الملفات كما كانت"), async delegate { await Undo(); }, "renameRepair", true)));
        page.Controls.Add(Heading("1. " + T("Files", "الملفات")));
        page.Controls.Add(Row(Button(T("Add files…", "إضافة ملفات…"), delegate { Take(PickFiles(null)); }, "renameAdd"),
            Inline(T(files.Count + " files", "عدد الملفات: " + files.Count)), Button(T("Clear", "مسح"), delegate { files.Clear(); rows = null; Rebuild(); }, "renameClear")));
        page.Controls.Add(Heading("2. " + T("New name", "الاسم الجديد")));
        var name = Input(pattern, T("Name pattern", "شكل الاسم"), 320); name.Name = "renamePattern"; name.TextChanged += delegate { pattern = name.Text; };
        var parts = Row(Inline(T("Pattern", "الشكل")), name);
        foreach (var part in new[] { new[] { "{name}", "Old name", "الاسم القديم" }, new[] { "{n}", "Number", "رقم" }, new[] { "{date}", "Date", "التاريخ" }, new[] { "{folder}", "Folder", "المجلد" } }) {
            string code = part[0];
            parts.Controls.Add(Button("+ " + T(part[1], part[2]), delegate { name.SelectedText = code; name.Focus(); }));
        }
        page.Controls.Add(parts);
        var number = new NumericUpDown { Minimum = 0, Maximum = 1000000, Value = start, Width = Px(80), AccessibleName = T("First number", "أول رقم"), BackColor = host.Card, ForeColor = host.Ink };
        number.ValueChanged += delegate { start = (int)number.Value; };
        var old = Input(find, T("Find", "ابحث عن"), 150); old.TextChanged += delegate { find = old.Text; };
        var fresh = Input(replace, T("Replace with", "استبدل بـ"), 150); fresh.TextChanged += delegate { replace = fresh.Text; };
        page.Controls.Add(Row(Inline(T("First number", "أول رقم")), number, Inline(T("Replace", "استبدل")), old, Inline(T("with", "بـ")), fresh));
        page.Controls.Add(Row(Button(T("Preview", "معاينة"), async delegate {
            await Plan("batch.rename", new { files = files.ToArray(), pattern, find, replace, start });
        }, "renamePreview", true)));

        page.Controls.Add(Heading(T("Or sort a folder", "أو رتّب مجلدًا")));
        var kinds = new[] { "type", "date" };
        var how = Choice(T("Sort by", "الترتيب حسب"), new[] { T("File type", "نوع الملف"), T("Month", "الشهر") }, Array.IndexOf(kinds, by), 160);
        how.SelectedIndexChanged += delegate { by = kinds[how.SelectedIndex]; };
        page.Controls.Add(Row(how, Button(T("Choose the folder and preview…", "اختر المجلد وشاهد المعاينة…"), async delegate {
            folder = PickFolder(T("Folder to sort", "المجلد المراد ترتيبه")); if (folder != null) await Plan("batch.organise", new { folder, by });
        }, "renameSort")));

        if (rows != null) {
            page.Controls.Add(Heading("3. " + T("Preview — nothing has changed yet", "معاينة — لم يتغير شيء بعد")));
            var list = List(260, T("Now", "الآن"), 40, T("After", "بعد التغيير"), 60); list.Name = "renameRows"; list.AccessibleName = T("Preview", "معاينة");
            foreach (var row in rows.Take(2000)) {
                string target = row.Text("target"), shown = folder == null ? Path.GetFileName(target) : target.Substring(folder.Length).TrimStart('\\', '/');
                list.Items.Add(new ListViewItem(new[] { Path.GetFileName(row.Text("source")), row.Text("en") == "" ? shown : "!  " + row.Label(host.Arabic) }));
            }
            page.Controls.Add(list);
            page.Controls.Add(Row(Button(T("Apply", "نفّذ"), async delegate { await Apply(); }, "renameApply", true)));
        }
        if (changed) page.Controls.Add(Row(Button(T("Undo the last change", "تراجع عن آخر تغيير"), async delegate { await Undo(); }, "renameUndo")));
    }

    async Task Plan(string call, object arguments) {
        if (call == "batch.rename") folder = null;
        if (await Work(T("Preparing the preview…", "جارٍ تجهيز المعاينة…"), async (p, c) => { rows = Reply.Rows((await host.Tools.Api(call, arguments, p, c)).Get("rows")); })) Rebuild();
    }

    async Task Apply() {
        long count = 0;
        if (!await Work(T("Renaming…", "جارٍ التنفيذ…"), async (p, c) => { count = (await host.Tools.Api("batch.apply", new { rows, title = Title }, p, c)).Number("changed"); })) return;
        rows = null; files.Clear(); changed = true; Rebuild();
        Say(T(count + " files changed.", "تم تغيير " + count + " ملف."), false);
    }

    async Task Undo() {
        long back = 0, left = 0;
        if (!await Work(T("Putting the files back…", "جارٍ إرجاع الملفات…"), async (p, c) => { var r = await host.Tools.Api("batch.undo", null, p, c); back = r.Number("restored"); left = r.Number("left"); })) return;
        changed = interrupted = false; Rebuild();
        Say(left == 0 ? T(back + " files are back as they were.", "رجع " + back + " ملف كما كان.") : T(left + " files could not be moved back.", "تعذر إرجاع " + left + " ملف."), left > 0);
    }
}
