using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using System.Windows.Forms;

// Mo Vault: one password, encrypted files, locked by itself when left alone.
internal sealed class VaultPage : ToolPage
{
    readonly List<string> waiting = new List<string>();
    readonly Timer idle = new Timer { Interval = 15000 };
    bool ready, exists, open;
    string recovery;
    List<Dictionary<string, object>> items = new List<Dictionary<string, object>>();
    const int LockAfter = 300;

    internal VaultPage(IToolHost host, string[] files) : base(host) {
        waiting.AddRange(files);
        idle.Tick += async delegate {
            if (!open || Working || recovery != null) return;
            var state = await Try(host.Tools.Api("vault.state"));
            if (state != null && (!state.Flag("open") || state.Number("idle") >= LockAfter)) await Lock(T("Locked after five minutes without use.", "أُقفلت بعد خمس دقائق بدون استخدام."));
        };
    }

    internal override string Title { get { return T("Mo Vault", "خزنة مو"); } }
    internal override async void Start() { await Load(); idle.Start(); }

    static async Task<Dictionary<string, object>> Try(Task<Dictionary<string, object>> call) {
        try { return await call; }
        catch (IOException) { return null; }
        catch (ToolFailure) { return null; }
        catch (ObjectDisposedException) { return null; }
    }

    async Task Load() {
        await Work(T("Opening…", "جارٍ الفتح…"), async (progress, cancel) => {
            var state = await host.Tools.Api("vault.state");
            exists = state.Flag("exists"); open = state.Flag("open"); ready = true;
            items = open ? Reply.Rows((await host.Tools.Api("vault.list")).Get("items")) : new List<Dictionary<string, object>>();
        });
        if (IsDisposed) return;
        Rebuild();
        if (open && waiting.Count > 0) await AddFiles(waiting.ToArray());
    }

    async Task Lock(string note) {
        await Try(host.Tools.Api("vault.lock"));
        if (IsDisposed) return;
        open = false; items.Clear(); Rebuild(); Say(note, false);
    }

    internal override bool Take(string[] files) {
        if (open) { var ignored = AddFiles(files); } else { waiting.AddRange(files); Rebuild(); }
        return true;
    }

    internal override async Task<bool> Leave() {
        await base.Leave();
        idle.Stop();
        if (open) await Try(host.Tools.Api("vault.lock"));
        return true;
    }

    protected override void Build(TableLayoutPanel page) {
        page.Controls.Add(Text(Title, 19, true));
        if (!ready) return;
        if (recovery != null) { BuildRecovery(page); return; }
        if (!exists) { BuildCreate(page); return; }
        if (!open) { BuildUnlock(page); return; }
        page.Controls.Add(Text(T("Files here are encrypted on this PC. The vault locks itself after five minutes without use, and when you close this tab.",
            "الملفات هنا مشفّرة على هذا الجهاز. تُقفل الخزنة تلقائيًا بعد خمس دقائق بدون استخدام، وعند إغلاق هذا التبويب.")));
        if (Program.FromStore) page.Controls.Add(Text(T("Windows deletes this app's private data, including the vault, when MoDocs is uninstalled. Save copies outside first.",
            "يحذف ويندوز بيانات التطبيق الخاصة، ومنها الخزنة، عند إزالة MoDocs. احفظ نسخًا خارج الخزنة أولًا.")));
        var list = List(300, T("Name", "الاسم"), 70, T("Size", "الحجم"), 30);
        list.Name = "vaultFiles"; list.AccessibleName = T("Files in the vault", "الملفات داخل الخزنة");
        foreach (var item in items) list.Items.Add(new ListViewItem(new[] { item.Text("name"), Size(item.Number("size"), host.Arabic) }) { Tag = item });
        Func<Dictionary<string, object>> chosen = delegate {
            if (list.SelectedItems.Count == 1) return (Dictionary<string, object>)list.SelectedItems[0].Tag;
            Say(T("Select one file first.", "حدد ملفًا أولًا."), false); return null;
        };
        page.Controls.Add(Row(Button(T("Add files…", "إضافة ملفات…"), async delegate { await AddFiles(PickFiles(null)); }, "vaultAdd", true),
            Button(T("Lock now", "اقفل الآن"), async delegate { await Lock(""); }, "vaultLock")));
        page.Controls.Add(list);
        page.Controls.Add(Row(
            Button(T("Save a copy outside…", "حفظ نسخة خارج الخزنة…"), async delegate {
                var item = chosen(); if (item == null) return;
                string target = PickTarget(item.Text("name"), Path.GetExtension(item.Text("name")));
                if (target != null && await Work(T("Decrypting…", "جارٍ فك التشفير…"), (p, c) => host.Tools.Api("vault.export", new { id = item.Text("id"), target }, p, c)))
                    Say(T("Saved. The copy outside the vault is not encrypted.", "تم الحفظ. النسخة خارج الخزنة غير مشفّرة."), false);
            }, "vaultExport"),
            Button(T("Remove from the vault", "حذف من الخزنة"), async delegate {
                var item = chosen();
                if (item == null || !Confirm(T("Delete “" + item.Text("name") + "” from the vault? This cannot be undone.", "هل تريد حذف «" + item.Text("name") + "» من الخزنة؟ لا يمكن التراجع."))) return;
                if (await Work(T("Removing…", "جارٍ الحذف…"), (p, c) => host.Tools.Api("vault.remove", new { id = item.Text("id") }, p, c))) await Load();
            }, "vaultRemove"),
            Button(T("Change password…", "تغيير كلمة السر…"), async delegate {
                string first = Ask(Title, T("New password (8 characters or more)", "كلمة السر الجديدة (٨ أحرف أو أكثر)"), "", false, true);
                if (first == null) return;
                if (Ask(Title, T("Write it again", "اكتبها مرة أخرى"), "", false, true) != first) { Say(T("The two passwords are different.", "كلمتا السر مختلفتان."), true); return; }
                if (await Work(T("Changing…", "جارٍ التغيير…"), (p, c) => host.Tools.Api("vault.password", new { password = first }, p, c))) Say(T("The password was changed.", "تم تغيير كلمة السر."), false);
            }, "vaultPassword")));
    }

    void BuildCreate(TableLayoutPanel page) {
        page.Controls.Add(Text(T("Choose one password. It protects every file you put here, and nobody can read it from this PC — not even MoDocs.",
            "اختر كلمة سر واحدة تحمي كل الملفات التي تضعها هنا. لا أحد يستطيع معرفتها من هذا الجهاز، ولا حتى MoDocs.")));
        var first = Input("", T("Password", "كلمة السر"), 280, true); first.Name = "vaultNew";
        var second = Input("", T("Again", "مرة أخرى"), 280, true); second.Name = "vaultRepeat";
        page.Controls.Add(Row(Inline(T("Password", "كلمة السر")), first));
        page.Controls.Add(Row(Inline(T("Write it again", "اكتبها مرة أخرى")), second));
        page.Controls.Add(Row(Button(T("Create the vault", "إنشاء الخزنة"), async delegate {
            if (first.Text != second.Text) { Say(T("The two passwords are different.", "كلمتا السر مختلفتان."), true); return; }
            string password = first.Text;
            if (await Work(T("Creating…", "جارٍ الإنشاء…"), async (p, c) => { recovery = (await host.Tools.Api("vault.create", new { password }, p, c)).Text("recovery"); })) Rebuild();
        }, "vaultCreate", true)));
    }

    void BuildRecovery(TableLayoutPanel page) {
        page.Controls.Add(Heading(T("Keep this recovery key somewhere safe", "احفظ مفتاح الاسترداد في مكان آمن")));
        page.Controls.Add(Text(T("If you forget the password, this key is the only way in. It is shown once.", "إذا نسيت كلمة السر فهذا المفتاح هو الطريقة الوحيدة لفتح الخزنة. يظهر مرة واحدة فقط.")));
        var key = Input(recovery, T("Recovery key", "مفتاح الاسترداد"), 520); key.ReadOnly = true; key.RightToLeft = RightToLeft.No; key.Name = "vaultRecovery";
        key.Font = new System.Drawing.Font("Consolas", 12);
        page.Controls.Add(Row(key));
        page.Controls.Add(Row(Button(T("I have saved it", "تم حفظه"), async delegate { recovery = null; await Load(); }, "vaultSaved", true)));
    }

    void BuildUnlock(TableLayoutPanel page) {
        page.Controls.Add(Text(waiting.Count > 0 ? T("Unlock the vault to add " + waiting.Count + " file(s).", "افتح الخزنة لإضافة الملفات المختارة (" + waiting.Count + ").") : T("The vault is locked.", "الخزنة مقفولة.")));
        var field = Input("", T("Password", "كلمة السر"), 280, true); field.Name = "vaultPasswordField";
        bool byKey = false;
        var label = Inline(T("Password", "كلمة السر"));
        EventHandler unlock = async delegate {
            string word = field.Text;
            if (await Work(T("Unlocking…", "جارٍ الفتح…"), (p, c) => host.Tools.Api("vault.unlock", byKey ? (object)new { recovery = word } : new { password = word }, p, c))) await Load();
        };
        field.KeyDown += delegate(object sender, KeyEventArgs e) { if (e.KeyCode == Keys.Enter) { e.SuppressKeyPress = true; unlock(sender, e); } };
        page.Controls.Add(Row(label, field, Button(T("Unlock", "فتح"), unlock, "vaultUnlock", true)));
        page.Controls.Add(Row(Button(T("I forgot the password", "نسيت كلمة السر"), delegate {
            byKey = true; field.UseSystemPasswordChar = false; field.Text = ""; label.Text = field.AccessibleName = T("Recovery key", "مفتاح الاسترداد"); field.Focus();
        }, "vaultForgot")));
    }

    async Task AddFiles(string[] files) {
        if (files.Length == 0) return;
        if (!await Work(T("Encrypting…", "جارٍ التشفير…"), (p, c) => host.Tools.Api("vault.add", new { files }, p, c))) return;
        waiting.Clear();
        await Load();
        Say(T("Added. The original files are still in their folders; delete them yourself if you no longer need them there.", "تمت الإضافة. الملفات الأصلية ما زالت في مجلداتها، احذفها بنفسك إذا لم تعد تحتاجها هناك."), false);
    }

    protected override void Dispose(bool disposing) { if (disposing) idle.Dispose(); base.Dispose(disposing); }
}
