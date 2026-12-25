using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using System.Windows.Forms;

// Mo Drop: a private room on the local network. The phone needs only its browser.
internal sealed class DropPage : ToolPage
{
    readonly List<string> files = new List<string>();
    readonly Timer poll = new Timer { Interval = 1000 };
    Dictionary<string, object> room;
    string folder = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), "Downloads"), seen = "";
    bool asking;

    internal DropPage(IToolHost host, string[] start) : base(host) {
        files.AddRange(start);
        if (!Directory.Exists(folder)) folder = Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments);
        poll.Tick += async delegate { await Refresh(host.Tools.Api("drop.status")); };
    }

    internal override string Title { get { return T("Mo Drop", "مو دروب"); } }

    async Task Refresh(Task<Dictionary<string, object>> call) {
        if (asking || room == null) return;
        asking = true;
        try {
            var next = await call;
            if (IsDisposed || room == null) return;
            room = next;
            string now = Mark();
            if (now != seen) Rebuild();
        }
        catch (ToolFailure) { Close(T("The room closed by itself after a quiet period.", "أُغلقت الغرفة تلقائيًا بعد فترة بدون استخدام.")); }
        catch (IOException) { Close(T("The room stopped.", "توقفت الغرفة.")); }
        catch (ObjectDisposedException) { }
        finally { asking = false; }
    }

    string Mark() {
        var copy = new Dictionary<string, object>(room); copy.Remove("left");
        return new System.Web.Script.Serialization.JavaScriptSerializer().Serialize(copy);
    }

    void Close(string note) {
        if (IsDisposed) return;
        poll.Stop(); room = null; Rebuild(); Say(note, false);
    }

    internal override bool Take(string[] more) {
        more = more.Where(File.Exists).ToArray();
        if (room != null) { var ignored = Refresh(host.Tools.Api("drop.offer", new { files = more })); }
        else { files.AddRange(more.Where(m => !files.Contains(m))); Rebuild(); }
        return true;
    }

    internal override async Task<bool> Leave() {
        poll.Stop();
        await base.Leave();
        if (room != null) { room = null; await host.Tools.Api("drop.stop"); }
        return true;
    }

    protected override void Build(TableLayoutPanel page) {
        page.Controls.Add(Text(Title, 19, true));
        page.Controls.Add(Text(T("Powered by Jisr. Both devices on the same Wi‑Fi, no internet and no account.", "مدعوم من «جسر». الجهازان على نفس شبكة الواي فاي، بدون إنترنت وبدون حساب.")));
        if (room == null) BuildStart(page); else { seen = Mark(); BuildRoom(page); }
    }

    void BuildStart(TableLayoutPanel page) {
        page.Controls.Add(Heading("1. " + T("Files to send (optional)", "ملفات للإرسال (اختياري)")));
        page.Controls.Add(Row(Inline(files.Count == 0 ? T("None — you can also only receive.", "لا يوجد — يمكنك الاستقبال فقط أيضًا.") : String.Join("، ", files.Take(4).Select(Path.GetFileName)) + (files.Count > 4 ? " …" : "")),
            Button(T("Add files…", "إضافة ملفات…"), delegate { files.AddRange(PickFiles(null).Where(f => !files.Contains(f))); Rebuild(); }, "dropAdd")));
        page.Controls.Add(Heading("2. " + T("Save received files in", "حفظ الملفات المستلمة في")));
        page.Controls.Add(Row(Inline(folder), Button(T("Choose a folder…", "اختر مجلدًا…"), delegate { folder = PickFolder(T("Received files", "الملفات المستلمة")) ?? folder; Rebuild(); }, "dropFolder")));
        page.Controls.Add(Row(Button(T("Open the room", "افتح الغرفة"), async delegate {
            if (!await Work(T("Opening the room…", "جارٍ فتح الغرفة…"), async (p, c) => { room = await host.Tools.Api("drop.start", new { folder, files = files.ToArray() }, p, c); })) return;
            Rebuild(); poll.Start();
        }, "dropStart", true)));
        page.Controls.Add(Text(T("Windows may ask once to allow MoDocs on private networks. Allow it so the phone can reach this PC.", "قد يسألك ويندوز مرة واحدة عن السماح لـ MoDocs على الشبكات الخاصة. اسمح له ليتمكن الهاتف من الوصول لهذا الجهاز.")));
    }

    void BuildRoom(TableLayoutPanel page) {
        var guests = Reply.Rows(room.Get("guests"));
        foreach (var guest in guests.Where(g => g.Text("state") != "allowed")) {
            string id = guest.Text("id");
            page.Controls.Add(Heading(T("A device wants to join: ", "جهاز يريد الدخول: ") + guest.Text("kind") + "  " + guest.Text("address")));
            page.Controls.Add(Row(Button(T("Allow", "اسمح"), async delegate { await Refresh(host.Tools.Api("drop.allow", new { id, yes = true })); }, "dropAllow", true),
                Button(T("Refuse", "ارفض"), async delegate { await Refresh(host.Tools.Api("drop.allow", new { id, yes = false })); }, "dropRefuse")));
        }
        var rows = Reply.Words(room.Get("qr"));
        int cell = Math.Max(3, Px(210) / Math.Max(1, rows.Count + 8)), side = cell * (rows.Count + 8);
        var code = new Panel { Width = side, Height = side, BackColor = Color.White, Margin = new Padding(3, 3, 18, 3), AccessibleName = T("QR code for the phone", "رمز QR للهاتف"), AccessibleRole = AccessibleRole.Graphic, Name = "dropCode" };
        code.Paint += delegate(object sender, PaintEventArgs e) {
            for (int y = 0; y < rows.Count; y++) for (int x = 0; x < rows[y].Length; x++)
                if (rows[y][x] == '1') e.Graphics.FillRectangle(Brushes.Black, (x + 4) * cell, (y + 4) * cell, cell, cell);
        };
        var steps = new FlowLayoutPanel { AutoSize = true, FlowDirection = FlowDirection.TopDown, WrapContents = false };
        foreach (string line in new[] {
            T("1. Point the phone's camera at the code.", "١. وجّه كاميرا الهاتف إلى الرمز."),
            T("2. The browser warns about the certificate because this PC made it itself. Continue.", "٢. سيحذرك المتصفح من الشهادة لأن هذا الجهاز أنشأها بنفسه. اختر المتابعة."),
            T("3. Press Allow here when the phone appears.", "٣. اضغط «اسمح» هنا عندما يظهر الهاتف.") })
            steps.Controls.Add(new Label { Text = line, AutoSize = true, MaximumSize = new Size(Px(470), 0), Margin = new Padding(3, 6, 3, 6), ForeColor = host.Ink });
        steps.Controls.Add(Inline(T("Or open this address and write the PIN:", "أو افتح هذا العنوان واكتب الرقم السري:")));
        var link = Input(room.Text("url"), T("Address", "العنوان"), 300); link.ReadOnly = true; link.RightToLeft = RightToLeft.No;
        steps.Controls.Add(link);
        steps.Controls.Add(new Label { Text = "PIN  " + room.Text("pin"), AutoSize = true, Font = new Font("Segoe UI", 17, FontStyle.Bold), ForeColor = host.Ink, RightToLeft = RightToLeft.No, Name = "dropPin" });
        page.Controls.Add(Row(code, steps));

        page.Controls.Add(Heading(T("Sending", "للإرسال")));
        foreach (var offer in Reply.Rows(room.Get("offers"))) {
            string id = offer.Text("id");
            page.Controls.Add(Row(Inline(offer.Text("name") + "  " + Size(offer.Number("size"), host.Arabic) + (offer.Number("sent") > 0 ? T("  ✓ sent", "  ✓ أُرسل") : "")),
                Button(T("Remove", "إزالة"), async delegate { await Refresh(host.Tools.Api("drop.withdraw", new { id })); })));
        }
        page.Controls.Add(Row(Button(T("Add files…", "إضافة ملفات…"), delegate { var more = PickFiles(null); if (more.Length > 0) Take(more); }, "dropMore")));
        page.Controls.Add(Heading(T("Received", "المستلم")));
        foreach (var item in Reply.Rows(room.Get("incoming")))
            page.Controls.Add(Text(item.Text("name") + "  " + (item.Number("size") > 0 ? item.Number("done") * 100 / item.Number("size") : 0) + "%"));
        var received = Reply.Words(room.Get("received"));
        foreach (string path in received) {
            string file = path;
            var row = Row(Inline("✓  " + Path.GetFileName(file)));
            if (host.CanOpen(file)) row.Controls.Add(Button(T("Open", "فتح"), async delegate { await host.OpenFile(file); }));
            row.Controls.Add(Button(T("Show in folder", "إظهار في المجلد"), delegate { host.Reveal(file); }));
            page.Controls.Add(row);
        }
        if (received.Count == 0) page.Controls.Add(Text(T("Nothing yet.", "لا شيء حتى الآن.")));
        page.Controls.Add(Row(Button(T("Close the room", "أغلق الغرفة"), async delegate {
            poll.Stop(); room = null; Rebuild();
            await Work(T("Closing…", "جارٍ الإغلاق…"), (p, c) => host.Tools.Api("drop.stop", null, p, c));
        }, "dropStop")));
    }

    protected override void Dispose(bool disposing) { if (disposing) poll.Dispose(); base.Dispose(disposing); }
}
