using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Net;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Threading.Tasks;
using System.Windows.Automation;
using System.Windows.Forms;

// The ten signature features, used the way a person uses them. Results stay in evidence/outputs for an independent check.
static partial class ToolsSmoke
{
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern IntPtr SendMessage(IntPtr window, int message, IntPtr w, string l);
    [DllImport("user32.dll")] static extern bool PostMessage(IntPtr window, int message, IntPtr w, IntPtr l);
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr window, out uint process);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetClassName(IntPtr window, StringBuilder name, int size);
    [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr window);
    [DllImport("user32.dll")] static extern bool EnumWindows(EachWindow each, IntPtr state);
    [DllImport("user32.dll")] static extern bool EnumChildWindows(IntPtr parent, EachWindow each, IntPtr state);
    [DllImport("user32.dll")] static extern bool IsChild(IntPtr parent, IntPtr window);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern IntPtr SendMessage(IntPtr window, int message, IntPtr w, StringBuilder l);
    delegate bool EachWindow(IntPtr window, IntPtr state);
    static string outputs, fixtureRoot;
    static bool Arabic { get { return WorkspaceSettings.Read("Language", "ar") == "ar"; } }
    static readonly List<string> timings = new List<string>();

    static string Class(IntPtr window) { var name = new StringBuilder(64); GetClassName(window, name, 64); return name.ToString(); }
    static IntPtr NativeDialog() {
        IntPtr found = IntPtr.Zero; uint own = (uint)Process.GetCurrentProcess().Id;
        EnumWindows(delegate(IntPtr window, IntPtr state) { uint process; GetWindowThreadProcessId(window, out process);
            if (process == own && IsWindowVisible(window) && Class(window) == "#32770") { found = window; return false; } return true; }, IntPtr.Zero);
        return found;
    }

    // Answers the next dialog while the button that opened it is still waiting: one of ours, a message box or a file dialog.
    sealed class Answer : IDisposable
    {
        readonly System.Windows.Forms.Timer timer = new System.Windows.Forms.Timer { Interval = 150 };
        internal bool Used; int stage, age;
        internal Answer(Action<Form> ours) {
            timer.Tick += delegate {
                var form = Application.OpenForms.Cast<Form>().LastOrDefault(f => f != shell && f.Modal && f.Visible);
                if (form == null || Used) return;
                Used = true; ours(form);
            };
            timer.Start();
        }
        internal Answer(string file, int button = 1) {
            timer.Tick += delegate {
                var dialog = NativeDialog();
                if (dialog == IntPtr.Zero) return;
                if (++age > 200) { Console.WriteLine("note  a Windows dialog did not take the answer and was closed"); PostMessage(dialog, 0x111, (IntPtr)2, IntPtr.Zero); age = 0; return; }
                if (Used) return;
                if (file == null) { Used = true; PostMessage(dialog, 0x111, (IntPtr)button, IntPtr.Zero); return; }
                if (stage++ > 0) return;
                Task.Run((Action)delegate { Fill(dialog, file); });
                Used = true;
            };
            timer.Start();
        }
        // The accessibility interface sets the name the way a person's typing does. It must not run on the window's own thread.
        static void Fill(IntPtr dialog, string file) {
            try {
                for (int i = 0; i < 100; i++) {
                    var window = AutomationElement.FromHandle(dialog);
                    var box = window.FindAll(TreeScope.Descendants, new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.Edit)).Cast<AutomationElement>()
                        .FirstOrDefault(e => e.Current.AutomationId == "1001" || e.Current.AutomationId == "1148");
                    object value;
                    if (box != null && box.TryGetCurrentPattern(ValuePattern.Pattern, out value)) {
                        ((ValuePattern)value).SetValue(file); System.Threading.Thread.Sleep(200);
                        if (((ValuePattern)value).Current.Value == file) { PostMessage(dialog, 0x111, (IntPtr)1, IntPtr.Zero); return; }
                    }
                    System.Threading.Thread.Sleep(100);
                }
                Console.WriteLine("note  the file dialog has no name box that takes text");
            }
            catch (ElementNotAvailableException) { }
        }
        public void Dispose() { timer.Dispose(); }
    }
    static Action<Form> Write(string text) { return form => { ((TextBox)Find(form, "answer")).Text = text; ((Button)Find(form, "ok")).PerformClick(); }; }
    static async Task Reply_(ToolPage page, string button, Answer answer) {
        using (answer) { Get<Button>(page, button).PerformClick(); await Settle(page); for (int i = 0; i < 30 && !answer.Used; i++) await Task.Delay(100); Require(answer.Used, button + " asked"); }
        await Settle(page);
    }
    static async Task Drag(ToolPage page, Point from, Point to, Answer answer) {
        using (answer) { await Drag(page, from, to); for (int i = 0; i < 30 && !answer.Used; i++) await Task.Delay(100); Require(answer.Used, "the page asked"); }
        await Settle(page);
    }

    static string Sha(string path) { using (var hash = SHA256.Create()) using (var input = File.OpenRead(path)) return BitConverter.ToString(hash.ComputeHash(input)).Replace("-", ""); }
    static string Keep(string path, string name) { string target = Path.Combine(outputs, name); File.Copy(path, target, true); return target; }
    static void Took(string what, Stopwatch clock, string extra = "") { string line = "time  " + clock.ElapsedMilliseconds + " ms  " + what + extra; timings.Add(line); Console.WriteLine(line); }

    static void MakeWord(string path, string author, params string[] lines) {
        using (var zip = ZipFile.Open(path, ZipArchiveMode.Create)) {
            Put(zip, "[Content_Types].xml", "<?xml version=\"1.0\" encoding=\"UTF-8\"?><Types xmlns=\"http://schemas.openxmlformats.org/package/2006/content-types\"><Default Extension=\"rels\" ContentType=\"application/vnd.openxmlformats-package.relationships+xml\"/><Default Extension=\"xml\" ContentType=\"application/xml\"/><Override PartName=\"/word/document.xml\" ContentType=\"application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml\"/><Override PartName=\"/docProps/core.xml\" ContentType=\"application/vnd.openxmlformats-package.core-properties+xml\"/></Types>");
            Put(zip, "_rels/.rels", "<?xml version=\"1.0\" encoding=\"UTF-8\"?><Relationships xmlns=\"http://schemas.openxmlformats.org/package/2006/relationships\"><Relationship Id=\"r1\" Type=\"http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument\" Target=\"word/document.xml\"/><Relationship Id=\"r2\" Type=\"http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties\" Target=\"docProps/core.xml\"/></Relationships>");
            Put(zip, "docProps/core.xml", "<?xml version=\"1.0\" encoding=\"UTF-8\"?><cp:coreProperties xmlns:cp=\"http://schemas.openxmlformats.org/package/2006/metadata/core-properties\" xmlns:dc=\"http://purl.org/dc/elements/1.1/\"><dc:creator>" + author + "</dc:creator><cp:lastModifiedBy>" + author + "</cp:lastModifiedBy></cp:coreProperties>");
            Put(zip, "word/document.xml", "<?xml version=\"1.0\" encoding=\"UTF-8\"?><w:document xmlns:w=\"http://schemas.openxmlformats.org/wordprocessingml/2006/main\"><w:body>" +
                String.Concat(lines.Select(l => "<w:p><w:pPr>" + (l.Any(c => c > 0x600 && c < 0x700) ? "<w:bidi/>" : "") + "</w:pPr><w:r><w:t>" + l + "</w:t></w:r></w:p>")) + "</w:body></w:document>");
        }
    }

    static string MakeScan(string name, double tilt, params string[] lines) {
        string path = Path.Combine(work, name);
        using (var image = new Bitmap(1654, 1100, PixelFormat.Format24bppRgb)) {
            image.SetResolution(200, 200);
            using (var g = Graphics.FromImage(image)) using (var font = new Font("Arial", 17)) {
                g.Clear(Color.FromArgb(250, 249, 245)); g.TextRenderingHint = System.Drawing.Text.TextRenderingHint.AntiAliasGridFit;
                g.TranslateTransform(827, 550); g.RotateTransform((float)tilt); g.TranslateTransform(-827, -550);
                for (int i = 0; i < lines.Length; i++) {
                    bool rtl = lines[i].Any(c => c > 0x600 && c < 0x700);
                    using (var format = new StringFormat(rtl ? StringFormatFlags.DirectionRightToLeft : 0)) g.DrawString(lines[i], font, Brushes.Black, new RectangleF(150, 170 + i * 105, 1354, 100), format);
                }
            }
            image.Save(path, ImageFormat.Png);
        }
        return path;
    }

    static async Task<string> Make(string key, Action<ToolboxPage> set, params string[] files) {
        var before = files.ToDictionary(f => f, Sha);
        var page = (ToolboxPage)await Page(key, files);
        if (set != null) set(page);
        var clock = Stopwatch.StartNew();
        await page.Run(); await Task.Delay(100);
        var results = page.Results;
        Require(results != null && results.Count > 0 && results.All(r => r.Flag("ok")), key + ": " + (results == null ? Status(page) : String.Join("; ", results.Select(r => r.Text("en")))));
        Took(key, clock);
        foreach (var pair in before) if (Sha(pair.Key) != pair.Value) Require(false, key + " changed the original " + Path.GetFileName(pair.Key));
        string output = results[0].Text("output");
        lastReport = results[0];
        used.Add(key);
        await Close();
        return output;
    }
    static Dictionary<string, object> lastReport;
    static readonly HashSet<string> used = new HashSet<string>();
    static string ReportText() { return String.Join("\n", Reply.Rows(Reply.Map(lastReport.Get("report")).Get("rows")).Select(r => r.Text("en"))); }
    static Action<ToolboxPage> With(params string[] pairs) {
        return page => { for (int i = 0; i < pairs.Length; i += 2) {
            var control = Find(page, pairs[i]); Require(control != null, "option " + pairs[i]);
            var list = control as ComboBox; var number = control as NumericUpDown; var check = control as CheckBox;
            if (list != null) list.SelectedIndex = Int32.Parse(pairs[i + 1]);
            else if (number != null) number.Value = Decimal.Parse(pairs[i + 1]);
            else if (check != null) check.Checked = pairs[i + 1] == "yes";
            else control.Text = pairs[i + 1];
        } };
    }
    static Action<ToolboxPage> Choose(string option, string file, params string[] rest) {
        return page => { using (var answer = new Answer(file)) { Get<Button>(page, option).PerformClick(); Require(answer.Used, option + " was chosen"); } With(rest)(page); };
    }

    static async Task Signature(string fixtures) {
        fixtureRoot = fixtures; outputs = Path.Combine(evidence, "outputs"); Directory.CreateDirectory(outputs);
        shell.Location = Point.Empty; shell.Size = new Size(1280, 860); await Task.Delay(500);
        if (Screen.PrimaryScreen.Bounds.Width >= 1600) await StoreShots();
        var scenarios = new List<KeyValuePair<string, Func<Task>>> {
            Named("01 Mo Universal", Universal), Named("02 Mo Rescue", Rescue), Named("03 Mo Time Machine", TimeMachine), Named("04 Mo Privacy Shield", Privacy),
            Named("05 Mo Smart Compare", Compare), Named("06 Mo Automation", Automation), Named("07 Mo Scan", Scan), Named("08 Mo Toolbox", Toolbox),
            Named("09 Mo Vault", Vault), Named("10 Mo Drop", Drop), Named("PDF editor", PdfEditor), Named("TMO Studio", Studio) };
        var failed = new List<string>();
        foreach (var scenario in scenarios) {
            Console.WriteLine("=== " + scenario.Key);
            bool bad = false;
            try { await scenario.Value(); Console.WriteLine("PASS  " + scenario.Key); }
            catch (Exception ex) {
                bad = true; failed.Add(scenario.Key); Console.WriteLine("FAILED  " + scenario.Key + ": " + ex);
                Shot("failure-" + scenario.Key.Substring(0, 2).Trim());
            }
            if (!bad) continue;
            foreach (var form in Application.OpenForms.Cast<Form>().Where(f => f != shell).ToList()) form.Close();
            for (int i = 0; i < 12 && shell.Current != null; i++) { using (new Answer(null, 7)) if (!await shell.CloseDocument(shell.Current)) break; }
        }
        File.WriteAllLines(Path.Combine(evidence, "timings.txt"), timings);
        if (failed.Count > 0) throw new Exception("Failed: " + String.Join(", ", failed));
    }
    // Real screens of the installed application for its Store page, in both languages.
    static async Task StoreShots() {
        var size = shell.Size; shell.Size = new Size(1500, 900); string pdf = Path.Combine(work, "MoDocs.pdf"); File.Copy(Path.Combine(fixtureRoot, "pdf", "bilingual.pdf"), pdf);
        for (int turn = 0; turn < 2; turn++) {
            string language = "store-" + (Arabic ? "ar" : "en") + "-";
            await shell.Command("home"); await Task.Delay(1500); Shot(language + "1-home");
            string[] templates = { "minutes", "budget", "slides" };
            for (int i = 0; i < 3; i++) if (await shell.OpenDocument(null, templates[i])) { for (int w = 0; w < 100 && shell.Current.Busy; w++) await Task.Delay(200); await Task.Delay(2500); Shot(language + (i + 2) + "-" + templates[i]); using (new Answer(null, 7)) await shell.CloseDocument(shell.Current); }
            await Page("toolbox"); await Task.Delay(500); Shot(language + "5-tools"); await Close();
            var page = await Page("pdfedit", pdf); await Task.Delay(1500); await Settle(page); Shot(language + "6-pdf"); await Close();
            page = await Page("automation"); Get<TextBox>(page, "autoSentence").Text = Arabic ? "حولها إلى PDF ثم اضغطها ثم أضف علامة مائية" : "convert to PDF then compress then add a watermark"; await Press(page, "autoUnderstand"); Shot(language + "7-automation"); await Close();
            page = await Page("drop"); Shot(language + "8-drop"); await Close();
            await shell.Command("language"); await Task.Delay(1200);
        }
        shell.Size = size; await Task.Delay(300);
    }
    static KeyValuePair<string, Func<Task>> Named(string name, Func<Task> run) { return new KeyValuePair<string, Func<Task>>(name, run); }

    static void Go(DocumentTab tab) { var host = (DocumentHost)typeof(Shell).GetField("tabs", System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic).GetValue(shell); host.SelectPage(tab); }

    // One workspace, six kinds of file, and a text edit that survives another program changing the file.
    static async Task Universal() {
        string word = Path.Combine(work, "خطاب.docx"), sheet = Path.Combine(work, "calc.xlsx"), slides = Path.Combine(work, "impress.pptx"), text = Path.Combine(work, "ملاحظات.md"), picture = Path.Combine(work, "added.png"), pdf = Path.Combine(work, "bilingual.pdf");
        MakeWord(word, "Mo", "السلام عليكم", "Universal workspace");
        foreach (var pair in new[] { new[] { "windows-engine/calc.xlsx", sheet }, new[] { "windows-engine/impress.pptx", slides }, new[] { "windows-engine/added.png", picture }, new[] { "pdf/bilingual.pdf", pdf } }) File.Copy(Path.Combine(fixtureRoot, pair[0]), pair[1]);
        File.WriteAllText(text, "سطر أول\r\nsecond line\r\n", new UTF8Encoding(false));
        var tabs = new List<DocumentTab>();
        foreach (string file in new[] { word, sheet, slides, pdf, picture, text }) {
            var open = Stopwatch.StartNew(); Require(await shell.OpenDocument(file), "open " + Path.GetFileName(file)); Took("open " + Path.GetExtension(file), open);
            tabs.Add(shell.Current); await Task.Delay(300);
        }
        Require(tabs.Distinct().Count() == 6, "six files in one workspace"); Shot("universal");
        var page = tabs[5].Page; Require(page != null, "the text file has its own page");
        await Settle(page);
        var editor = Get<TextBox>(page, "textEditor"); editor.AppendText("سطر أضافه المستخدم\r\n"); Require(page.Dirty, "typing marks the file as changed");
        foreach (var tab in tabs) { var go = Stopwatch.StartNew(); Go(tab); Application.DoEvents(); Took("switch to " + Path.GetExtension(tab.Title), go); await Task.Delay(200); }
        Go(tabs[5]); Require(Get<TextBox>(page, "textEditor").Text.Contains("أضافه المستخدم"), "unsaved text is still there after visiting other tabs");
        await Press(page, "textSave"); Require(File.ReadAllText(text).Contains("أضافه المستخدم") && !page.Dirty, "saved"); Keep(text, "universal.txt");
        editor = Get<TextBox>(page, "textEditor"); editor.AppendText("mine\r\n"); File.WriteAllText(text, "another program wrote this");
        using (new Answer(null, 2)) Get<Button>(page, "textSave").PerformClick(); await Settle(page);
        Require(File.ReadAllText(text) == "another program wrote this", "a change made outside is not overwritten silently");
        using (new Answer(null, 7)) Require(await shell.CloseDocument(tabs[5]), "close without saving");
        for (int i = 4; i >= 0; i--) { Go(tabs[i]); Require(await shell.CloseDocument(tabs[i]), "close " + tabs[i].Title); }
    }

    static async Task Rescue() {
        string good = Path.Combine(work, "سليم.docx"), broken = Path.Combine(work, "تالف.docx"), pdf = Path.Combine(work, "broken.pdf"), hopeless = Path.Combine(work, "hopeless.docx");
        MakeWord(good, "Mo", Enumerable.Range(1, 400).Select(i => "Rescue line " + i + " سطر رقم " + i + " " + Guid.NewGuid()).ToArray());
        var bytes = File.ReadAllBytes(good); File.WriteAllBytes(broken, bytes.Take(bytes.Length * 7 / 10).ToArray());
        var whole = File.ReadAllBytes(Path.Combine(fixtureRoot, "pdf", "bilingual.pdf")); File.WriteAllBytes(pdf, whole.Take(whole.Length - 280).ToArray());
        var noise = new byte[4000]; new Random(5).NextBytes(noise); File.WriteAllBytes(hopeless, noise);
        foreach (var pair in new[] { new[] { broken, "rescue-word" }, new[] { pdf, "rescue-pdf" } }) {
            string folder = await Make("file.rescue", null, pair[0]); Require(Directory.Exists(folder), "a folder with what was found");
            string target = Path.Combine(outputs, pair[1]); Directory.CreateDirectory(target);
            foreach (string file in Directory.GetFiles(folder)) File.Copy(file, Path.Combine(target, Path.GetFileName(file)), true);
            Require(Directory.GetFiles(folder).Length > 0, "something was recovered");
        }
        var page = (ToolboxPage)await Page("file.rescue", hopeless); await page.Run();
        Require(page.Results.Count == 1 && page.Results[0].Text("en") != "", "a hopeless file is reported honestly: " + page.Results[0].Text("en")); Shot("rescue-hopeless"); await Close();
    }

    static async Task TimeMachine() {
        string path = Path.Combine(work, "عقد الإيجار.docx"); var hashes = new List<string>();
        for (int i = 1; i <= 3; i++) {
            if (File.Exists(path)) File.Delete(path);
            MakeWord(path, "Mo", "النسخة " + i, "Version " + i); hashes.Add(Sha(path));
            var page = await Page("versions", path); await Press(page, "versionsAdd"); Require(Get<ListView>(page, "versions").Items.Count == i, i + " versions"); if (i < 3) await Close(); else Shot("versions");
        }
        var last = shell.Current.Page; var list = Get<ListView>(last, "versions"); list.SelectedItems.Clear(); list.Items[2].Selected = true;
        string back = Path.Combine(work, "restored.docx");
        await Reply_(last, "versionsRestore", new Answer(back));
        for (int i = 0; i < 150 && (!File.Exists(back) || shell.Current.Page == last); i++) await Task.Delay(200);
        Require(File.Exists(back) && Sha(back) == hashes[0], "the first version came back exactly"); Require(Sha(path) == hashes[2], "the current file stayed");
        for (int i = 0; i < 60 && shell.Current.Busy; i++) await Task.Delay(250);
        await Close(); await Close();
        string store = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "MoDocs");
        Require(!Directory.GetFiles(store, "*", SearchOption.AllDirectories).Where(f => new FileInfo(f).Length < 5000000 && f.IndexOf("ersion", StringComparison.Ordinal) > 0).Any(f => Shared(f).Take(4).SequenceEqual(new byte[] { 0x50, 0x4B, 3, 4 })), "stored versions are not readable documents");
    }
    static byte[] Shared(string path) { try { using (var s = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete)) { var b = new byte[s.Length]; s.Read(b, 0, b.Length); return b; } } catch (IOException) { return new byte[0]; } }

    static async Task Privacy() {
        string word = Path.Combine(work, "private.docx"); MakeWord(word, "كاتب سري Secret Author", "Call 0100 123 4567 or write to someone@example.com", "نص عام");
        await Make("protect.inspect", null, word); Require(ReportText().IndexOf("author", StringComparison.OrdinalIgnoreCase) >= 0, "the author is reported: " + ReportText().Replace("\n", " / "));
        string clean = await Make("protect.clean", null, word); Keep(clean, "privacy.docx");
        using (var zip = ZipFile.OpenRead(clean)) foreach (var entry in zip.Entries) using (var reader = new StreamReader(entry.Open())) Require(!reader.ReadToEnd().Contains("Secret Author"), "no author in " + entry.FullName);
        string photo = Path.Combine(work, "photo.jpg");
        using (var image = new Bitmap(300, 200)) { using (var g = Graphics.FromImage(image)) g.Clear(Color.SteelBlue);
            var item = (PropertyItem)System.Runtime.Serialization.FormatterServices.GetUninitializedObject(typeof(PropertyItem)); item.Id = 0x013B; item.Type = 2; item.Value = Encoding.ASCII.GetBytes("Hidden Photographer\0"); item.Len = item.Value.Length; image.SetPropertyItem(item); image.Save(photo, ImageFormat.Jpeg); }
        Require(Encoding.ASCII.GetString(File.ReadAllBytes(photo)).Contains("Hidden Photographer"), "the photo carries a name");
        string bare = await Make("protect.clean", null, photo); Require(!Encoding.ASCII.GetString(File.ReadAllBytes(bare)).Contains("Hidden Photographer"), "the name is gone from the copy");
    }

    static async Task Compare() {
        string a = Path.Combine(work, "old.docx"), b = Path.Combine(work, "new.docx"), same = Path.Combine(work, "same.docx");
        MakeWord(a, "Mo", "السعر ألف جنيه", "Delivery on Sunday", "ثابت"); File.Copy(a, same); MakeWord(b, "Mo", "السعر ألفا جنيه", "Delivery on Monday", "ثابت");
        var page = await Page("compare", a, b); await Press(page, "compareRun"); var shown = Get<RichTextBox>(page, "compareText");
        Require(shown.Text.Contains("ألفا") && shown.Text.Contains("Monday") && shown.Text.Contains("Sunday"), "both sides of the change are shown"); Shot("compare-word"); string changed = shown.Text; await Close();
        page = await Page("compare", a, same); await Press(page, "compareRun"); var none = Find(page, "compareText") as RichTextBox; Shot("compare-same");
        if (none != null) { none.SelectAll(); Require(!none.Rtf.Contains("\\ul "), "identical files show no marked words"); } await Close();
        string one = await Make("convert.office_pdf", null, a), two = await Make("convert.office_pdf", null, b);
        page = await Page("compare", one, two); await Press(page, "compareRun"); shown = Get<RichTextBox>(page, "compareText"); Require(shown.Text.Contains("Monday") && shown.Text.Contains("Sunday"), "PDF changes are found"); Shot("compare-pdf"); await Close();
    }

    static async Task Automation() {
        string folder = Path.Combine(work, "مائة ملف"); Directory.CreateDirectory(folder);
        var files = Enumerable.Range(1, 100).Select(i => { string p = Path.Combine(folder, "مستند " + i.ToString("000") + ".docx"); MakeWord(p, "Mo", "Document number " + i, "مستند رقم " + i); return p; }).ToArray();
        var hashes = files.Select(Sha).ToArray();
        var page = await Page("automation", files);
        Get<TextBox>(page, "autoSentence").Text = Arabic ? "حولها إلى PDF ثم اضغطها ثم أضف علامة مائية" : "convert to PDF then compress then add a watermark";
        await Press(page, "autoUnderstand"); Shot("automation-steps"); Require(Find(page, "stepRemove2") != null && Find(page, "stepRemove3") == null, "three steps were understood");
        var watermark = Find(page, "stepOptions2") as Button; Require(watermark != null, "the watermark has options"); watermark.PerformClick(); await Settle(page);
        Get<TextBox>(page, "text").Text = "نسخة MoDocs"; await Press(page, "autoPreview"); Require(Get<ListView>(page, "autoRows").Items.Count == 100, "every file is in the plan"); Shot("automation-plan");
        string results = Path.Combine(folder, "MoDocs results"); Require(!Directory.Exists(results), "a preview writes nothing");
        var clock = Stopwatch.StartNew(); Get<Button>(page, "autoRun").PerformClick(); await Task.Delay(9000);
        var cancel = Find(page, "stop") as Button; Require(cancel != null && cancel.Visible, "Cancel is there while it works");
        var stop = Stopwatch.StartNew(); cancel.PerformClick(); await Settle(page, 60); Took("cancel a running recipe", stop); Shot("automation-cancelled");
        int part = Directory.Exists(results) ? Directory.GetFiles(results, "*.pdf").Length : 0; Require(part < 100, "stopped after " + part + " files");
        var go = Buttons(page).FirstOrDefault(x => x.Text == "أكمل" || x.Text == "Continue"); Require(go != null, "the stopped run can continue");
        go.PerformClick(); await Settle(page, 900); Took("100 Word files to compressed, watermarked PDF", clock); Shot("automation-done");
        Require(Directory.GetFiles(results, "*.pdf").Length == 100, "one hundred results: " + Directory.GetFiles(results, "*.pdf").Length); Require(files.Select(Sha).SequenceEqual(hashes), "originals unchanged");
        Keep(Directory.GetFiles(results, "*057*.pdf")[0], "recipe-057.pdf"); await Close();

        string many = Path.Combine(work, "many"); Directory.CreateDirectory(many); for (int i = 0; i < 3000; i++) File.WriteAllText(Path.Combine(many, "صورة " + i + ".txt"), i.ToString());
        page = await Page("rename", Directory.GetFiles(many)); Get<TextBox>(page, "renamePattern").Text = "رحلة {n}";
        clock = Stopwatch.StartNew(); await Press(page, "renamePreview"); Took("preview 3000 new names", clock); Shot("rename-preview"); clock = Stopwatch.StartNew(); await Press(page, "renameApply"); Took("rename 3000 files", clock);
        Require(Directory.GetFiles(many, "رحلة *").Length == 3000, "3000 files renamed"); clock = Stopwatch.StartNew(); await Press(page, "renameUndo"); Took("undo 3000 names", clock);
        Require(Enumerable.Range(0, 3000).All(i => File.ReadAllText(Path.Combine(many, "صورة " + i + ".txt")) == i.ToString()), "every name and content came back"); await Close();
    }
    static IEnumerable<Button> Buttons(Control root) { foreach (Control c in root.Controls) { if (c is Button) yield return (Button)c; foreach (var b in Buttons(c)) yield return b; } }

    static readonly string[] ScanArabic = { "بسم الله الرحمن الرحيم", "تقرير المبيعات عن شهر ديسمبر", "بلغ عدد الفواتير خمسين فاتورة", "تم التسليم في موعده دون تأخير" };
    static readonly string[] ScanEnglish = { "Sales report for December", "Fifty invoices were delivered", "The total amount is 12500 pounds", "Every parcel arrived on time" };
    static async Task Scan() {
        string arabic = MakeScan("scan-ar.png", 2.2, ScanArabic), english = MakeScan("scan-en.png", -1.7, ScanEnglish);
        File.WriteAllLines(Path.Combine(outputs, "scan-ar.txt"), ScanArabic); File.WriteAllLines(Path.Combine(outputs, "scan-en.txt"), ScanEnglish);
        Keep(await Make("scan.searchable", null, arabic), "scan-ar.pdf"); Keep(await Make("scan.searchable", null, english), "scan-en.pdf"); Keep(await Make("scan.text", null, arabic), "scan-ar-read.txt"); await Make("scan.clean", null, arabic);
    }

    // Everything not used by another scenario runs here, so that each tool on the shelf has worked from its own page.
    static async Task Toolbox() {
        string pdf = await Make("convert.office_pdf", null, Path.Combine(work, "سليم.docx")), png = Path.Combine(work, "scan-en.png"); string first = pdf; pdf = Path.Combine(work, "كتاب.pdf"); File.Copy(first, pdf);
        string bilingual = Path.Combine(fixtureRoot, "pdf", "bilingual.pdf");
        Keep(await Make("pdf.merge", null, pdf, bilingual), "merged.pdf"); await Make("pdf.split", null, pdf); Keep(await Make("pdf.extract", With("pages", "2-3"), pdf), "extract.pdf"); await Make("pdf.delete", With("pages", "1"), pdf);
        await Make("pdf.rotate", null, pdf); await Make("pdf.images_to_pdf", null, png); await Make("pdf.to_images", With("pages", "1"), pdf); await Make("pdf.to_text", null, pdf); await Make("pdf.extract_images", null, await Make("pdf.images_to_pdf", null, png));
        await Make("pdf.compress", null, pdf); Keep(await Make("pdf.watermark", With("text", "سري للغاية"), pdf), "watermark.pdf"); Keep(await Make("pdf.number", null, pdf), "numbers.pdf"); await Make("pdf.insert", Choose("other", bilingual), pdf);
        await Make("convert.office", null, Path.Combine(work, "سليم.docx")); Keep(await Make("convert.pdf_word", null, bilingual), "back.docx"); await Make("convert.pdf_excel", null, pdf);
        string old = Path.Combine(work, "قديم.txt"); File.WriteAllText(old, "نص عربي قديم من برامج ويندوز القديمة\r\n", Encoding.GetEncoding(1256)); Keep(await Make("convert.encoding", null, old), "encoding.txt");
        string tmo = await Make("convert.to_tmo", null, Path.Combine(work, "خطاب.docx")); await Make("convert.tmo_pdf", null, tmo); await Make("convert.tmo_word", null, tmo);
        await Make("protect.tmo_lock", With("password", "كلمة سر 12", "repeat", "كلمة سر 12"), tmo);
        foreach (string key in new[] { "image.convert", "image.resize", "image.compress", "image.enhance" }) await Make(key, null, png); await Make("image.watermark", With("text", "مو"), png);
        for (int format = 0; format < 3; format++) { string made = await Make("archive.create", With("format", format.ToString()), old, pdf); Keep(made, "archive" + format + Path.GetExtension(made)); await Make("archive.test", null, made); Require(Directory.Exists(await Make("archive.extract", null, made)), "opened " + Path.GetExtension(made)); }
        Keep(await Make("protect.redact", With("terms", "Rescue line 7"), pdf), "redacted.pdf");
        string locked = await Make("protect.lock", With("password", "افتح يا سمسم 1", "repeat", "افتح يا سمسم 1"), pdf); Keep(locked, "locked.pdf");
        var wrong = (ToolboxPage)await Page("protect.unlock", locked); With("password", "nope")(wrong); await wrong.Run(); Require(wrong.Results != null && !wrong.Results[0].Flag("ok"), "a wrong password is refused: " + wrong.Results[0].Text("en")); await Close();
        await Make("protect.unlock", With("password", "افتح يا سمسم 1"), locked);
        string identity = Path.Combine(work, "me.p12"); await ((IToolHost)shell).Tools.Api("sign.create", new { target = identity, name = "Mohammed Hussein", password = "signing-key-1" });
        string signed = await Make("protect.sign", Choose("certificate", identity, "password", "signing-key-1"), pdf); Keep(signed, "signed.pdf"); await Make("protect.signatures", null, signed); Console.WriteLine("note  " + ReportText().Replace("\n", " / "));
        string source = Path.Combine(work, "backup source"); Directory.CreateDirectory(source); File.Copy(old, Path.Combine(source, "a.txt"));
        await ((IToolHost)shell).Tools.Run("file.backup", new string[0], work, new Dictionary<string, object> { { "folder", source }, { "password", "backup-1234" }, { "repeat", "backup-1234" } }, null, System.Threading.CancellationToken.None); used.Add("file.backup");
        var all = Reply.Rows((await ((IToolHost)shell).Tools.Manifest())["tools"]).Select(t => t.Text("key")).ToList();
        Require(!all.Except(used).Any(), "every one of the " + all.Count + " tools worked" + (all.Except(used).Any() ? "; missing " + String.Join(", ", all.Except(used)) : ""));
    }

    static async Task Vault() {
        string file = Path.Combine(work, "سر.txt"); File.WriteAllText(file, "VAULT-PLAINTEXT-MARKER نص سري"); string hash = Sha(file), store = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "MoDocs");
        var page = await Page("vault", file); Require(Find(page, "vaultNew") != null, "the vault starts empty");
        Get<TextBox>(page, "vaultNew").Text = "secret-كلمة-1"; Get<TextBox>(page, "vaultRepeat").Text = "different"; await Press(page, "vaultCreate"); Require(Find(page, "vaultRecovery") == null, "different passwords are refused");
        Get<TextBox>(page, "vaultNew").Text = Get<TextBox>(page, "vaultRepeat").Text = "secret-كلمة-1"; var clock = Stopwatch.StartNew(); await Press(page, "vaultCreate"); Took("create the vault", clock);
        string key = Get<TextBox>(page, "vaultRecovery").Text; await Press(page, "vaultSaved"); await Settle(page); Require(Get<ListView>(page, "vaultFiles").Items.Count == 1, "the file is inside"); Shot("vault");
        Get<ListView>(page, "vaultFiles").Items[0].Selected = true; string outside = Path.Combine(work, "exported.txt"); await Reply_(page, "vaultExport", new Answer(outside)); Require(File.Exists(outside) && Sha(outside) == hash, "the exported copy is exact");
        await Press(page, "vaultLock"); var marker = Encoding.UTF8.GetBytes("VAULT-PLAINTEXT-MARKER");
        foreach (string root in new[] { store, Path.GetTempPath() }) foreach (string f in Directory.GetFiles(root, "*", SearchOption.AllDirectories)) if (!f.StartsWith(work, StringComparison.OrdinalIgnoreCase) && new FileInfo(f).Length < 3000000 && Contains(Shared(f), marker)) Require(false, "plain text left in " + f);
        Require(true, "no plain text in the store or temporary folder");
        Get<TextBox>(page, "vaultPasswordField").Text = "wrong-password"; await Press(page, "vaultUnlock"); Require(Find(page, "vaultFiles") == null, "a wrong password does not open it");
        await Press(page, "vaultForgot"); Get<TextBox>(page, "vaultPasswordField").Text = key; await Press(page, "vaultUnlock"); await Settle(page); Require(Find(page, "vaultFiles") != null, "the recovery key opens it"); await Close();
    }
    static bool Contains(byte[] data, byte[] part) { for (int i = 0; i <= data.Length - part.Length; i++) { int j = 0; while (j < part.Length && data[i + j] == part[j]) j++; if (j == part.Length) return true; } return false; }

    static HttpWebResponse Phone(string url, string method, string cookie, byte[] body, params string[] headers) {
        var request = (HttpWebRequest)WebRequest.Create(url); request.Method = method; request.Proxy = null; request.Timeout = 20000; if (cookie != null) request.Headers["Cookie"] = cookie;
        for (int i = 0; i < headers.Length; i += 2) request.Headers[headers[i]] = headers[i + 1];
        if (body != null) using (var stream = request.GetRequestStream()) stream.Write(body, 0, body.Length);
        try { return (HttpWebResponse)request.GetResponse(); } catch (WebException ex) { if (ex.Response == null) throw; return (HttpWebResponse)ex.Response; }
    }
    static string Read(HttpWebResponse reply) { using (reply) using (var reader = new StreamReader(reply.GetResponseStream(), Encoding.UTF8)) return reader.ReadToEnd(); }
    static async Task Drop() {
        ServicePointManager.SecurityProtocol = (SecurityProtocolType)3072; ServicePointManager.ServerCertificateValidationCallback = delegate { return true; };
        string send = Path.Combine(work, "إلى الهاتف.bin"); var data = new byte[3000000]; new Random(3).NextBytes(data); File.WriteAllBytes(send, data);
        var page = await Page("drop", send); await Press(page, "dropStart"); Shot("drop-room"); string pin = Get<Label>(page, "dropPin").Text.Substring(3).Trim();
        string url = Boxes(page).Select(t => t.Text).First(t => t.StartsWith("https://", StringComparison.Ordinal)).TrimEnd('/');
        Func<string, Task<HttpWebResponse>> pair = code => Task.Run(() => Phone(url + "/pair", "POST", null, Encoding.UTF8.GetBytes("{\"proof\":\"" + code + "\"}")));
        using (var refused = await pair("0000000")) Require((int)refused.StatusCode == 403, "a wrong PIN is refused");
        string cookie; using (var allowed = await pair(pin)) { Require((int)allowed.StatusCode == 200, "the PIN is accepted"); cookie = allowed.Headers["Set-Cookie"].Split(';')[0]; }
        using (var early = await Task.Run(() => Phone(url + "/state", "GET", cookie, null))) Require((int)early.StatusCode == 403, "nothing is shown before the PC allows the device");
        for (int i = 0; i < 60 && Find(page, "dropAllow") == null; i++) await Task.Delay(100); Shot("drop-asks"); Get<Button>(page, "dropAllow").PerformClick(); await Task.Delay(1500);
        var state = (Dictionary<string, object>)new System.Web.Script.Serialization.JavaScriptSerializer().DeserializeObject(Read(await Task.Run(() => Phone(url + "/state", "GET", cookie, null))));
        var offered = Reply.Rows(state["files"])[0]; var got = new MemoryStream(); using (var reply = await Task.Run(() => Phone(url + "/file/" + offered.Text("id"), "GET", cookie, null))) await reply.GetResponseStream().CopyToAsync(got);
        Require(got.ToArray().SequenceEqual(data), "the phone got the exact file");
        string sent = "صورة " + Guid.NewGuid().ToString("N").Substring(0, 6) + ".jpg"; var up = new byte[700000]; new Random(4).NextBytes(up); string digest; using (var hash = SHA256.Create()) digest = BitConverter.ToString(hash.ComputeHash(up)).Replace("-", "").ToLowerInvariant();
        var begun = (Dictionary<string, object>)new System.Web.Script.Serialization.JavaScriptSerializer().DeserializeObject(Read(await Task.Run(() => Phone(url + "/begin", "POST", cookie, Encoding.UTF8.GetBytes("{\"name\":\"../../" + sent + "\",\"size\":700000,\"stamp\":\"1\"}")))));
        using (var bad = await Task.Run(() => Phone(url + "/up/" + begun.Text("id") + "?offset=0", "PUT", cookie, up, "X-SHA256", new string('0', 64)))) Require((int)bad.StatusCode == 422, "a damaged piece is refused");
        using (var fine = await Task.Run(() => Phone(url + "/up/" + begun.Text("id") + "?offset=0", "PUT", cookie, up, "X-SHA256", digest))) Require((int)fine.StatusCode == 200, "a good piece is accepted");
        string landed = Directory.GetFiles(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), "Downloads"), "*" + sent).SingleOrDefault(); Require(landed != null && File.ReadAllBytes(landed).SequenceEqual(up), "the PC got the exact file, inside the chosen folder"); File.Delete(landed);
        await Task.Delay(1500); Shot("drop-received"); await Close();
        bool closed = false; try { using (await Task.Run(() => Phone(url + "/state", "GET", cookie, null))) { } } catch (WebException) { closed = true; } Require(closed, "closing the tab closes the room");
    }
    static IEnumerable<TextBox> Boxes(Control root) { foreach (Control c in root.Controls) { if (c is TextBox) yield return (TextBox)c; foreach (var b in Boxes(c)) yield return b; } }

    static async Task PdfEditor() {
        string source = Path.Combine(work, "سليم.docx"), made = await Make("convert.office_pdf", null, source), pdf = Path.Combine(work, "تعديل.pdf"); File.Copy(made, pdf); string hash = Sha(pdf);
        var page = await Page("pdfedit", pdf); await Task.Delay(500); await Settle(page); int pages = Get<ListView>(page, "pdfPages").Items.Count; Require(pages > 3, pages + " pages");
        var canvas = Get<Control>(page, "pdfPage"); float k = canvas.Width / 595f;
        var lines = Reply.Rows((await ((IToolHost)shell).Tools.Api("pdf.lines", new { path = pdf, page = 0 })).Get("items")); var line = lines[1];
        Func<Dictionary<string, object>, double, double, Point> at = (l, x, y) => new Point((int)((Convert.ToDouble(l["x"]) + Convert.ToDouble(l["w"]) * x) * k), (int)((Convert.ToDouble(l["y"]) + Convert.ToDouble(l["h"]) * y) * k));
        await Press(page, "pdf.edit"); var spot = at(line, 0.5, 0.5); await Drag(page, spot, spot, new Answer(Write("Changed by MoDocs"))); Require(page.Dirty, "a line was rewritten");
        await Press(page, "pdf.text"); await Drag(page, new Point((int)(300 * k), (int)(20 * k)), new Point((int)(300 * k), (int)(20 * k)), new Answer(Write("نص مضاف")));
        int row = 3; foreach (string mark in new[] { "highlight", "underline", "strike" }) { await Press(page, "pdf." + mark); await Drag(page, at(lines[row], 0.02, 0.5), at(lines[row], 0.98, 0.5)); row += 2; }
        await Press(page, "pdf.note"); await Drag(page, new Point(30, 30), new Point(30, 30), new Answer(Write("راجع هذا السطر"))); await Press(page, "pdf.ink"); await Drag(page, new Point(40, 300), new Point(160, 340)); await Press(page, "pdf.ellipse"); await Drag(page, new Point(200, 300), new Point(320, 380));
        await Reply_(page, "pdf.sign", new Answer(form => { using (var ignored = new Answer(Path.Combine(fixtureRoot, "windows-engine", "added.png"))) ((Button)Find(form, "signPicture")).PerformClick(); })); await Drag(page, new Point(200, 500), new Point(320, 560)); Shot("pdfedit-marks");
        await Press(page, "pdf.redact"); var hide = lines[12]; string secret = hide.Text("text"); File.WriteAllText(Path.Combine(outputs, "pdfedit-removed.txt"), secret); await Drag(page, at(hide, 0, -0.1), at(hide, 1, 1.1)); await Press(page, "pdfSave"); Require(Sha(pdf) == hash, "saving waits until the black boxes are applied"); await Reply_(page, "pdfRedactNow", new Answer(null, 6)); Shot("pdfedit-redacted");
        await Press(page, "pageBlank"); Require(Get<ListView>(page, "pdfPages").Items.Count == pages + 1, "a blank page was added"); await Press(page, "pageDown"); await Press(page, "pageTurn"); await Press(page, "pageDelete"); Require(Get<ListView>(page, "pdfPages").Items.Count == pages, "a page was deleted");
        string saved = Path.Combine(outputs, "pdfedit.pdf"); await Reply_(page, "pdfSaveAs", new Answer(saved)); for (int i = 0; i < 50 && !File.Exists(saved); i++) await Task.Delay(200); Require(File.Exists(saved) && !page.Dirty, "saved under a new name"); Require(Sha(pdf) == hash, "the original is untouched"); await Close();
    }

    static async Task Studio() {
        var studio = (TmoStudio)await Page("studio"); for (int i = 0; i < 300 && studio.Core == null; i++) await Task.Delay(100); if (studio.Core == null) { Console.WriteLine("note  WebView2 is not available: " + Status(studio)); await Close(); return; }
        for (int i = 0; i < 200; i++) { await Task.Delay(200); if (await studio.Core.ExecuteScriptAsync("!!document.getElementById('saveBtn')&&!!document.querySelector('[contenteditable]')") == "true") break; if (i == 40) studio.Core.Navigate("https://studio.modocs.invalid/create.html"); }
        await Task.Delay(3000); studio.Focus();
        await studio.Core.ExecuteScriptAsync("(()=>{const e=document.querySelector('[contenteditable]');e.focus();document.execCommand('selectAll');document.execCommand('insertText',false,'مستند من اختبار MoDocs Studio')})()"); await Task.Delay(1500); Shot("studio-written");
        string target = Path.Combine(outputs, "studio.tmo"); using (var answer = new Answer(target)) { await studio.Core.ExecuteScriptAsync("document.getElementById('saveBtn').click()"); for (int i = 0; i < 100 && !File.Exists(target); i++) await Task.Delay(200); }
        Require(File.Exists(target), "Studio saved a file"); await Task.Delay(1000); Shot("studio-saved"); using (new Answer(null, 6)) await Close(); Keep(await Make("convert.tmo_pdf", null, target), "studio.pdf");
    }
}
