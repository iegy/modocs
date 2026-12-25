using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using System.Windows.Forms;

// Time Machine: earlier versions of one file, kept encrypted for this Windows user.
internal sealed class VersionsPage : ToolPage
{
    string path;
    List<Dictionary<string, object>> items = new List<Dictionary<string, object>>();

    internal VersionsPage(IToolHost host, string[] files) : base(host) { path = files.FirstOrDefault(); }
    internal override string Title { get { return T("Time Machine", "آلة الزمن"); } }
    internal override async void Start() { if (path != null) await Load(); }
    internal override bool Take(string[] files) { path = files[0]; var ignored = Load(); return true; }

    async Task Load() {
        await Work(T("Looking for versions…", "جارٍ البحث عن النسخ…"), async (p, c) => { items = Reply.Rows((await host.Tools.Api("versions.list", new { path }, p, c)).Get("items")); });
        if (!IsDisposed) Rebuild();
    }

    protected override void Build(TableLayoutPanel page) {
        page.Controls.Add(Text(Title, 19, true));
        page.Controls.Add(Text(T("Every time you save a document in MoDocs, an encrypted copy is kept here: up to 30 versions of each file.",
            "كلما حفظت مستندًا في MoDocs تُحفظ هنا نسخة مشفّرة منه: حتى ٣٠ نسخة لكل ملف.")));
        page.Controls.Add(Row(Button(path == null ? T("Choose a file…", "اختر ملفًا…") : T("Another file…", "ملف آخر…"), async delegate {
            var chosen = PickFiles(null, false); if (chosen.Length == 0) return; path = chosen[0]; await Load(); }, "versionsPick", path == null), Inline(path == null ? "" : Path.GetFileName(path))));
        if (path == null) return;
        if (items.Count == 0) page.Controls.Add(Text(T("There are no earlier versions of this file yet.", "لا توجد نسخ سابقة لهذا الملف حتى الآن.")));
        else {
            var list = List(280, T("Saved on", "تاريخ الحفظ"), 65, T("Size", "الحجم"), 35);
            list.Name = "versions"; list.AccessibleName = T("Versions, newest first", "النسخ من الأحدث للأقدم");
            foreach (var item in items) {
                var time = new DateTime(1970, 1, 1, 0, 0, 0, DateTimeKind.Utc).AddSeconds(item.Number("time")).ToLocalTime();
                list.Items.Add(new ListViewItem(new[] { time.ToString("dddd d MMMM yyyy  HH:mm", new System.Globalization.CultureInfo(host.Arabic ? "ar-EG" : "en-GB")), Size(item.Number("size"), host.Arabic) }) { Tag = item.Text("id") });
            }
            list.Items[0].Selected = true;
            page.Controls.Add(list);
            page.Controls.Add(Row(Button(T("Open this version as a new file", "افتح هذه النسخة كملف جديد"), async delegate {
                if (list.SelectedItems.Count == 0) return;
                string id = (string)list.SelectedItems[0].Tag, kind = Path.GetExtension(path);
                string target = PickTarget(Path.GetFileNameWithoutExtension(path) + T(" - earlier version", " - نسخة سابقة") + kind, kind);
                if (target == null || !await Work(T("Restoring…", "جارٍ الاسترجاع…"), (p, c) => host.Tools.Api("versions.restore", new { path, id, target }, p, c))) return;
                if (host.CanOpen(target)) await host.OpenFile(target); else host.Reveal(target);
            }, "versionsRestore", true)));
        }
        page.Controls.Add(Row(Button(T("Keep a version now", "احفظ نسخة الآن"), async delegate {
            if (await Work(T("Saving a version…", "جارٍ حفظ نسخة…"), (p, c) => host.Tools.Api("versions.add", new { path }, p, c))) await Load(); }, "versionsAdd"),
            Button(T("Delete the versions of this file", "حذف نسخ هذا الملف"), async delegate {
                if (!Confirm(T("Delete every stored version of this file? The file itself stays.", "هل تريد حذف كل النسخ المحفوظة لهذا الملف؟ الملف نفسه لن يُحذف."))) return;
                if (await Work(T("Deleting…", "جارٍ الحذف…"), (p, c) => host.Tools.Api("versions.clear", new { path }, p, c))) await Load();
            }, "versionsClear")));
    }
}
