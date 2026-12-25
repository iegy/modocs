using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using System.Windows.Forms;

// Search names and the words inside documents, or find files that are exactly the same.
internal sealed class FindPage : ToolPage
{
    string folder = Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments), query = "";
    bool inside = true;
    List<Dictionary<string, object>> rows, groups;
    long wasted;

    internal FindPage(IToolHost host) : base(host) { }
    internal override string Title { get { return T("Find in folders", "بحث في المجلدات"); } }

    protected override void Build(TableLayoutPanel page) {
        page.Controls.Add(Text(Title, 19, true));
        page.Controls.Add(Row(Inline(T("Look in", "ابحث في")), Inline(folder), Button(T("Another folder…", "مجلد آخر…"), delegate { folder = PickFolder(T("Folder", "المجلد")) ?? folder; Rebuild(); }, "findFolder")));
        var field = Input(query, T("Words to find", "الكلمات المطلوبة"), 340); field.Name = "findQuery"; field.TextChanged += delegate { query = field.Text; };
        var check = Check(T("Also look inside documents", "ابحث أيضًا داخل المستندات"), inside); check.CheckedChanged += delegate { inside = check.Checked; };
        EventHandler search = async delegate {
            groups = null;
            if (await Work(T("Searching…", "جارٍ البحث…"), async (p, c) => { rows = Reply.Rows((await host.Tools.Api("search.files", new { folder, query, contents = inside }, p, c)).Get("rows")); })) Rebuild();
        };
        field.KeyDown += delegate(object sender, KeyEventArgs e) { if (e.KeyCode == Keys.Enter) { e.SuppressKeyPress = true; search(sender, e); } };
        page.Controls.Add(Row(field, Button(T("Search", "ابحث"), search, "findRun", true)));
        page.Controls.Add(Row(check));
        page.Controls.Add(Row(Button(T("Find duplicate files here", "اكتشف الملفات المكررة هنا"), async delegate {
            rows = null;
            if (await Work(T("Comparing files…", "جارٍ مقارنة الملفات…"), async (p, c) => { var r = await host.Tools.Api("batch.duplicates", new { folder }, p, c); groups = Reply.Rows(r.Get("groups")); wasted = r.Number("wasted"); })) Rebuild();
        }, "findDuplicates")));
        if (rows != null) {
            page.Controls.Add(Heading(rows.Count == 0 ? T("Nothing found", "لا توجد نتائج") : T(rows.Count + " results", "عدد النتائج: " + rows.Count)));
            if (rows.Count > 0) Results(page, rows.Select(r => new[] { r.Text("path"), r.Text("where") == "inside" ? r.Text("text") : T("In the name", "في الاسم") }));
        }
        if (groups != null) {
            page.Controls.Add(Heading(groups.Count == 0 ? T("No duplicate files", "لا توجد ملفات مكررة") : T("Identical files use " + Size(wasted, false) + " more than needed", "الملفات المتطابقة تستهلك مساحة زائدة: " + Size(wasted, true))));
            int number = 0;
            if (groups.Count > 0) Results(page, groups.SelectMany(g => { number++; return Reply.Words(g.Get("files")).Select(f => new[] { f, T("Group ", "مجموعة ") + number }); }));
            if (groups.Count > 0) page.Controls.Add(Text(T("MoDocs never deletes them for you. Open the folder to decide.", "لا يحذف MoDocs أي ملف منها. افتح المجلد وقرر بنفسك.")));
        }
    }

    void Results(TableLayoutPanel page, IEnumerable<string[]> found) {
        var list = List(330, T("File", "الملف"), 40, T("Details", "التفاصيل"), 60); list.Name = "findResults"; list.AccessibleName = T("Results", "النتائج");
        foreach (var item in found.Take(5000)) list.Items.Add(new ListViewItem(new[] { Path.GetFileName(item[0]), item[1] }) { Tag = item[0], ToolTipText = item[0] });
        Func<string> chosen = () => list.SelectedItems.Count == 0 ? null : (string)list.SelectedItems[0].Tag;
        EventHandler open = async delegate { string path = chosen(); if (path == null) return; if (host.CanOpen(path)) await host.OpenFile(path); else host.Reveal(path); };
        list.DoubleClick += open;
        page.Controls.Add(list);
        page.Controls.Add(Row(Button(T("Open", "فتح"), open, "findOpen"), Button(T("Show in folder", "إظهار في المجلد"), delegate { if (chosen() != null) host.Reveal(chosen()); }, "findReveal")));
    }
}
