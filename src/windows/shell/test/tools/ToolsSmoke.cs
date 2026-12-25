using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Reflection;
using System.Threading.Tasks;
using System.Windows.Forms;

// Drives the packaged application's own tool pages with real files and saves what a person would see.
static partial class ToolsSmoke
{
    static string evidence, work;
    static Shell shell;
    static readonly Stopwatch clock = Stopwatch.StartNew();

    static void Require(bool good, string what) {
        Console.WriteLine((good ? "ok    " : "FAIL  ") + clock.ElapsedMilliseconds + " ms  " + what);
        if (!good) { Shot("failure"); throw new Exception(what); }
    }

    static void Shot(string name) {
        shell.Activate(); Application.DoEvents();
        using (var image = new Bitmap(shell.Width, shell.Height))
        using (var g = Graphics.FromImage(image)) { g.CopyFromScreen(shell.Location, Point.Empty, image.Size); image.Save(Path.Combine(evidence, name + ".png")); }
    }

    static Control Find(Control root, string name) {
        if (root.Name == name) return root;
        foreach (Control child in root.Controls) { var found = Find(child, name); if (found != null) return found; }
        return null;
    }
    static T Get<T>(ToolPage page, string name) where T : Control {
        var control = Find(page, name) as T;
        Require(control != null, "control " + name);
        return control;
    }
    static async Task Settle(ToolPage page, int limit = 90) {
        await Task.Delay(250);
        for (int i = 0; i < limit * 10 && page.Working; i++) await Task.Delay(100);
        Require(!page.Working, page.GetType().Name + " settled");
        await Task.Delay(200);
    }
    static async Task Press(ToolPage page, string name) { Get<Button>(page, name).PerformClick(); await Settle(page); }
    static async Task Drag(ToolPage page, Point from, Point to) {
        var canvas = Get<Control>(page, "pdfPage");
        Action<string, Point> send = (method, at) => canvas.GetType().GetMethod(method, BindingFlags.Instance | BindingFlags.NonPublic).Invoke(canvas, new object[] { new MouseEventArgs(MouseButtons.Left, 1, at.X, at.Y, 0) });
        send("OnMouseDown", from); send("OnMouseMove", to); send("OnMouseUp", to);
        await Settle(page);
    }
    static async Task<ToolPage> Page(string name, params string[] files) {
        var tab = shell.ShowToolPage(name, files);
        Require(tab != null, "open " + name);
        await Settle(tab.Page);
        return tab.Page;
    }
    static async Task Close() { var tab = shell.Current; Require(await shell.CloseDocument(tab), "close " + tab.Title); }

    static async Task<string> Tool(string key, Dictionary<string, string> values, params string[] files) {
        var page = (ToolboxPage)await Page(key, files);
        if (values != null) foreach (var pair in values) Get<TextBox>(page, pair.Key).Text = pair.Value;
        await page.Run();
        await Task.Delay(150);
        var results = page.Results;
        Require(results != null && results.Count > 0 && results.All(r => r.Flag("ok")), key + ": " + (results == null ? Status(page) : String.Join("; ", results.Select(r => r.Text("en")))));
        Shot("tool-" + key);
        string output = results[0].Text("output");
        await Close();
        return output;
    }
    static string Status(ToolPage page) { return String.Join(" | ", page.Controls.Cast<Control>().SelectMany(c => c.Controls.Cast<Control>()).OfType<Label>().Select(l => l.Text)); }

    static void Put(ZipArchive zip, string name, string text) { using (var writer = new StreamWriter(zip.CreateEntry(name).Open())) writer.Write(text); }

    static async Task CheckReaders(string pdf) {
        string note = Path.Combine(work, "ملاحظات.md");
        File.WriteAllText(note, "# تقرير الشهر\r\n\r\nنص **مهم**.\r\n");
        Require(await shell.OpenDocument(note), "Markdown opens"); await Settle(shell.Current.Page);
        var text = shell.Current.Page;
        Get<TextBox>(text, "textEditor").AppendText("\r\n- بند جديد");
        await Press(text, "textPreview"); await Settle(text); Shot("text-preview");
        Require(Get<RichTextBox>(text, "textRich").Text.Contains("بند جديد"), "preview shows the edit");
        await Press(text, "textSave");
        Require(File.ReadAllText(note).EndsWith("- بند جديد") && File.Exists(note + ".previous") && !text.Dirty, "text saved with the earlier version beside it");
        await Close();
        string pack = Path.Combine(work, "حزمة.zip");
        using (var zip = ZipFile.Open(pack, ZipArchiveMode.Create)) { zip.CreateEntryFromFile(note, "a/ملاحظات.md"); zip.CreateEntryFromFile(pdf, "report.pdf"); }
        Require(await shell.OpenDocument(pack), "archive opens"); await Settle(shell.Current.Page);
        var archive = (ArchivePage)shell.Current.Page;
        var list = Get<ListView>(archive, "archiveFiles"); Require(list.Items.Count == 2, "archive lists its files"); Shot("archive");
        list.Items.Cast<ListViewItem>().Single(i => (string)i.Tag == "report.pdf").Selected = true;
        await archive.Peek(); await Task.Delay(500);
        Require(shell.Current.PdfView != null, "a file inside the archive opens in a tab"); await Close(); await Close();
        string book = Path.Combine(work, "حكاية.epub");
        using (var zip = ZipFile.Open(book, ZipArchiveMode.Create)) {
            Put(zip, "META-INF/container.xml", "<container xmlns='urn:oasis:names:tc:opendocument:xmlns:container'><rootfiles><rootfile full-path='O/p.opf'/></rootfiles></container>");
            Put(zip, "O/p.opf", "<package xmlns='http://www.idpf.org/2007/opf' xmlns:dc='http://purl.org/dc/elements/1.1/'><metadata><dc:title>حكاية قصيرة</dc:title><dc:creator>كاتب</dc:creator></metadata><manifest><item id='a' href='a.xhtml' media-type='application/xhtml+xml'/><item id='b' href='b.xhtml' media-type='application/xhtml+xml'/></manifest><spine page-progression-direction='rtl'><itemref idref='a'/><itemref idref='b'/></spine></package>");
            foreach (string part in new[] { "a", "b" }) Put(zip, "O/" + part + ".xhtml", "<html xmlns='http://www.w3.org/1999/xhtml'><body><h1>الفصل " + (part == "a" ? "الأول" : "الثاني") + "</h1><p>كان يا ما كان، في قديم الزمان، حكاية قصيرة للاختبار.</p></body></html>");
        }
        Require(await shell.OpenDocument(book), "book opens"); var reader = shell.Current.Page; await Settle(reader); await Settle(reader);
        await Press(reader, "bookNext"); Shot("book");
        Require(Get<RichTextBox>(reader, "bookText").Text.Contains("الفصل الثاني"), "second chapter shown"); await Close();
    }

    static async Task CheckPrintedPages(string first, string second, string third) {
        Func<string, string> parse = text => { var pages = PageChoice.Parse(text, 9); return pages == null ? "refused" : String.Join(" ", pages); };
        Require(parse("3-7") == "2 3 4 5 6" && parse("2,5-7") == "1 4 5 6" && parse("٢، ٥-٧") == "1 4 5 6" && parse("4") == "3", "page ranges");
        Require(new[] { "", "0", "10", "7-3", "2-", "x", "1,,2" }.All(t => parse(t) == "refused"), "wrong page ranges are refused");
        const string printer = "Microsoft Print to PDF";
        if (!System.Drawing.Printing.PrinterSettings.InstalledPrinters.Cast<string>().Contains(printer)) { Console.WriteLine("note  no PDF printer on this machine"); return; }
        string source = await Tool("pdf.merge", null, first, second, third), target = Path.Combine(work, "printed.pdf");
        await Task.Run(delegate {
            using (var document = new PdfPrintDocument(source, "MoDocs pages")) {
                Require(document.PageCount >= 3, "merged document has pages to choose from");
                document.PrinterSettings.PrinterName = printer; document.PrinterSettings.PrintToFile = true; document.PrinterSettings.PrintFileName = target;
                document.PrintController = new System.Drawing.Printing.StandardPrintController();
                document.Selection = PageChoice.Parse("1,3", document.PageCount);
                document.Print();
            }
        });
        for (int i = 0; i < 100 && !(File.Exists(target) && new FileInfo(target).Length > 500); i++) await Task.Delay(100);
        await Task.Delay(1000);
        var client = ((IToolHost)shell).Tools;
        Require((await client.Api("pdf.look", new { path = target, page = 0, scale = 0.2 })).Number("pages") == 2, "exactly the two chosen pages were printed");
    }

    static async Task Run(string fixtures) {
        string pdf = Path.Combine(work, "report one.pdf"), word = Path.Combine(work, "عقد.docx"), tmo = Path.Combine(work, "تقرير.tmo");
        File.Copy(Directory.GetFiles(Path.Combine(fixtures, "windows-engine"), "*.docx")[0], word);
        File.Copy(Path.Combine(fixtures, "report-ar.tmo"), tmo);

        // Closing the window releases every helper. One that already ended, or was released before, must not stop that.
        var helper = new EditorBridge("tool_service.py", null, "toolbox"); await helper.Call(new { cmd = "manifest" });
        helper.CancelLoading(); helper.Dispose(); helper.Dispose(); Console.WriteLine("ok  a helper that ended early is released twice without an error");

        await shell.Command("home"); await Task.Delay(800); Shot("home-ar");
        var start = Stopwatch.StartNew();
        var box = await Page("toolbox");
        Console.WriteLine("first tool page ready in " + start.ElapsedMilliseconds + " ms");
        Shot("toolbox-ar");
        await shell.Command("language"); await Task.Delay(600); Shot("toolbox-en");
        await shell.Command("language"); await Task.Delay(300);
        await Close();

        string made = await Tool("convert.office_pdf", null, word);
        Require(File.ReadAllBytes(made).Take(4).SequenceEqual(new byte[] { 0x25, 0x50, 0x44, 0x46 }), "Word became a PDF");
        File.Copy(made, pdf);
        Require(File.Exists(await Tool("pdf.merge", null, pdf, made)), "merged file");
        string locked = await Tool("protect.lock", new Dictionary<string, string> { { "password", "كلمة سر 9" }, { "repeat", "كلمة سر 9" } }, pdf);
        Require(File.Exists(locked), "locked file");
        Require(File.Exists(await Tool("convert.tmo_pdf", null, tmo)), "TMO to PDF");
        Require(File.Exists(await Tool("convert.to_tmo", null, word)), "Word to TMO");
        string zip = await Tool("archive.create", null, word, pdf);
        Require(File.Exists(zip), "ZIP made");
        Require(Directory.Exists(await Tool("archive.extract", null, zip)), "ZIP opened");
        string pictures = await Tool("pdf.to_images", null, pdf);
        string picture = Directory.GetFiles(pictures)[0];
        Require(File.Exists(await Tool("scan.searchable", null, picture)), "OCR made a searchable PDF");

        await CheckPrintedPages(made, pdf, Path.Combine(fixtures, "pdf", "bilingual.pdf"));
        var scan = (ToolboxPage)await Page("scan.searchable");
        Get<Button>(scan, "fromScanner"); scan.Scan(); await Task.Delay(300); Shot("scanner-missing");
        Console.WriteLine("note  scanner: " + Status(scan)); await Close();
        await CheckReaders(pdf);
        var edit = await Page("pdfedit", pdf);
        await Task.Delay(500); await Settle(edit); Shot("pdfedit-ar");
        await Press(edit, "pdf.rectangle");
        await Drag(edit, new Point(80, 120), new Point(260, 220));
        Require(edit.Dirty, "drawing marks the page as changed");
        Shot("pdfedit-box");
        await Press(edit, "pdfUndo"); Require(!edit.Dirty, "undo returns to the saved state");
        await Press(edit, "pdfRedo"); Require(edit.Dirty, "redo");
        var before = File.ReadAllBytes(pdf);
        await Press(edit, "pdfSave");
        Require(!edit.Dirty && !File.ReadAllBytes(pdf).SequenceEqual(before), "saved in place");
        Require(File.ReadAllBytes(Path.Combine(work, "report one.previous.pdf")).SequenceEqual(before), "earlier version kept beside it");
        await Close();

        var vault = await Page("vault", word);
        Get<TextBox>(vault, "vaultNew").Text = Get<TextBox>(vault, "vaultRepeat").Text = "secret-كلمة-1";
        await Press(vault, "vaultCreate"); Shot("vault-recovery");
        await Press(vault, "vaultSaved"); await Settle(vault);
        Require(Get<ListView>(vault, "vaultFiles").Items.Count == 1, "file is in the vault");
        Shot("vault-open");
        await Press(vault, "vaultLock"); Shot("vault-locked");
        Get<TextBox>(vault, "vaultPasswordField").Text = "wrong-password";
        await Press(vault, "vaultUnlock");
        Require(Find(vault, "vaultFiles") == null, "a wrong password does not open it");
        await Close();

        var drop = await Page("drop", pdf);
        Get<Button>(drop, "dropStart").PerformClick(); await Settle(drop);
        Require(Find(drop, "dropCode") != null, "Mo Drop room is open");
        Shot("drop"); await Close();

        var versions = await Page("versions", word);
        await Press(versions, "versionsAdd");
        Require(Get<ListView>(versions, "versions").Items.Count >= 1, "a version is kept"); Shot("versions"); await Close();

        string older = Path.Combine(work, "a.txt"), newer = Path.Combine(work, "b.txt");
        File.WriteAllText(older, "السعر ألف جنيه\nالتسليم يوم الأحد\n"); File.WriteAllText(newer, "السعر ألفا جنيه\nالتسليم يوم الأحد القادم\n");
        var compare = await Page("compare", older, newer);
        await Press(compare, "compareRun"); var shown = Get<RichTextBox>(compare, "compareText");
        shown.Select(shown.Text.IndexOf("ألفا"), 4);
        Require(shown.SelectionColor != shown.ForeColor && shown.SelectionFont.Underline, "added words are marked"); shown.Select(0, 0); Shot("compare"); await Close();

        var auto = await Page("automation", word);
        await Press(auto, "ready.contract"); await Press(auto, "autoRun"); Shot("automation");
        Require(Directory.GetFiles(Path.Combine(work, "MoDocs results"), "*.pdf").Length == 1, "recipe finished"); await Close();

        Require(await shell.OpenDocument(tmo), "TMO opens in the native viewer"); await Task.Delay(700); Shot("tmo-viewer"); await Close();
        var studio = (TmoStudio)await Page("studio", tmo);
        for (int i = 0; i < 300 && studio.Core == null; i++) await Task.Delay(100);
        if (studio.Core == null) Console.WriteLine("note  WebView2 is not available on this machine: " + Status(studio));
        else {
            string pages = "0";
            for (int i = 0; i < 300; i++) { await Task.Delay(100); pages = await studio.Core.ExecuteScriptAsync("document.readyState==='complete'&&document.querySelectorAll('canvas,svg').length"); if (pages != "false" && pages != "0" && i > 40) break; }
            Shot("studio-view");
            Require(await studio.Core.ExecuteScriptAsync("typeof window.__TAURI__.core.invoke") == "\"function\"", "Studio host functions");
            Require(await studio.Core.ExecuteScriptAsync("document.body.innerText.length>20") == "true", "Studio shows the document page");
            await studio.Core.ExecuteScriptAsync("fetch('https://example.com/').then(r=>window.net=r.status,()=>window.net='blocked')");
            await Task.Delay(1500);
            string net = await studio.Core.ExecuteScriptAsync("String(window.net)");
            Require(net == "\"403\"" || net == "\"blocked\"", "Studio cannot reach the network (" + net + ")");
            studio.Core.Navigate("https://studio.modocs.invalid/create.html"); await Task.Delay(6000); Shot("studio-create");
        }
        await Close();
    }

    [STAThread] static int Main(string[] args) {
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        evidence = Path.GetFullPath(args[1]); work = Path.Combine(Path.GetTempPath(), "modocs-smoke-" + Process.GetCurrentProcess().Id);
        Directory.CreateDirectory(evidence); Directory.CreateDirectory(work);
        string scenario = args.Length > 2 ? args[2] : "pages";
        WorkspaceSettings.Write("Language", args.Length > 3 ? args[3] : "ar"); WorkspaceSettings.Write("Theme", args.Length > 5 ? args[5] : "light"); WorkspaceSettings.Write("ThemePalette", args.Length > 4 ? args[4] : "ocean");
        int result = 1;
        // Inside a Store package nobody reads the console, so the caller names a log file.
        if (args.Length > 6) Console.SetOut(new StreamWriter(args[6], false, new System.Text.UTF8Encoding(false)) { AutoFlush = true });
        shell = new Shell();
        shell.Shown += async delegate {
            try { if (scenario == "signature") await Signature(args[0]); else if (scenario == "performance") await Performance(args[0]); else await Run(args[0]); result = 0; Console.WriteLine("ALL PASSED"); }
            catch (Exception ex) { Console.WriteLine(ex); Shot("failure"); Console.WriteLine("FINISHED"); Environment.Exit(1); }
            Console.WriteLine("FINISHED"); shell.Close();
        };
        Application.Run(shell);
        return result;
    }
}
