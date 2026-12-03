using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Threading.Tasks;
using System.Windows.Forms;
using System.Xml.Linq;

internal static class GuiSmoke
{
    [StructLayout(LayoutKind.Sequential)] struct Keyboard { public ushort virtualKey, scan; public uint flags, time; public UIntPtr extra; }
    [StructLayout(LayoutKind.Explicit, Size=32)] struct InputData { [FieldOffset(0)] public Keyboard key; }
    [StructLayout(LayoutKind.Sequential)] struct Input { public uint type; public InputData data; }
    [DllImport("user32.dll", SetLastError=true)] static extern uint SendInput(uint count, Input[] input, int size);
    [DllImport("user32.dll")] static extern bool GetClientRect(IntPtr window, out Rectangle rect);

    static void Require(bool value, string reason) { if (!value) throw new Exception(reason); }
    static string Hash(string path) { using (var hash = SHA256.Create()) using (var s = File.OpenRead(path)) return BitConverter.ToString(hash.ComputeHash(s)); }
    static async Task TypeText(string text, int delayMs = 100)
    {
        foreach (char c in text)
        {
            var down = new Input { type = 1, data = new InputData { key = new Keyboard { scan = c, flags = 4 } } };
            var up = down; up.data.key.flags = 6;
            Require(SendInput(2, new[] { down, up }, Marshal.SizeOf(typeof(Input))) == 2, "SendInput");
            if (delayMs > 0) await Task.Delay(delayMs);
        }
    }

    [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetClassName(IntPtr hwnd, StringBuilder name, int size);
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr hwnd, out int process);

    [StructLayout(LayoutKind.Sequential)]
    struct GuiThread { public int size, flags; public IntPtr active, focus, capture, menu, move, caret; public Rectangle caretRect; }
    [DllImport("user32.dll")] static extern bool GetGUIThreadInfo(uint thread, ref GuiThread info);
    [DllImport("user32.dll")] static extern IntPtr WindowFromPoint(Point point);
    [DllImport("user32.dll")] static extern void mouse_event(uint flags, uint dx, uint dy, uint data, UIntPtr extra);

    static bool EditorFocused(DocumentTab tab)
    {
        var info = new GuiThread { size = Marshal.SizeOf(typeof(GuiThread)) };
        return GetGUIThreadInfo(0, ref info) && (info.focus == tab.Child || Shell.IsChild(tab.Surface.Handle, info.focus));
    }

    static async Task ClickEditor(Shell shell, DocumentTab tab)
    {
        // A background CI launcher cannot grant keyboard focus. Exercise the same
        // user activation as clicking the document, only after hit-testing it.
        shell.TopMost = true;
        shell.Activate();
        await Task.Delay(150);
        var point = tab.Surface.PointToScreen(new Point(tab.Surface.Width / 2, tab.Surface.Height / 2));
        var hit = WindowFromPoint(point);
        Require(hit == tab.Child || Shell.IsChild(tab.Surface.Handle, hit), "Document hit test");
        Cursor.Position = point;
        mouse_event(2, 0, 0, 0, UIntPtr.Zero);
        mouse_event(4, 0, 0, 0, UIntPtr.Zero);
        shell.TopMost = false;
        var wait = Stopwatch.StartNew();
        while (!EditorFocused(tab) && wait.ElapsedMilliseconds < 5000) await Task.Delay(25);
        Require(EditorFocused(tab), "Native editor did not receive pointer focus");
    }

    static bool SaveDialogFocused()
    {
        IntPtr window = GetForegroundWindow();
        var name = new StringBuilder(64);
        int pid;
        GetWindowThreadProcessId(window, out pid);
        GetClassName(window, name, name.Capacity);
        return pid == Process.GetCurrentProcess().Id && name.ToString() == "#32770";
    }

    static async Task SaveThroughKeyboard(DocumentTab tab, string path)
    {
        // Ctrl+S follows the text in the same OS input stream as it does for a user.
        Shortcut(0x53);
        var watch = Stopwatch.StartNew();
        while (!SaveDialogFocused() && watch.ElapsedMilliseconds < 12000) await Task.Delay(30);
        Require(SaveDialogFocused(), "Ctrl+S did not open the shell save dialog");
        Clipboard.SetText(path);
        SendKeys.SendWait("^a");
        SendKeys.SendWait("^v");
        SendKeys.SendWait("{ENTER}");
        watch.Restart();
        while ((!File.Exists(path) || tab.Busy) && watch.ElapsedMilliseconds < 15000) await Task.Delay(50);
        Require(File.Exists(path) && !tab.Busy, "Keyboard save did not publish the document");
    }

    static void Shortcut(ushort key)
    {
        var keys = new[] { new Keyboard { virtualKey = 0x11 }, new Keyboard { virtualKey = key },
            new Keyboard { virtualKey = key, flags = 2 }, new Keyboard { virtualKey = 0x11, flags = 2 } };
        var inputs = keys.Select(k => new Input { type = 1, data = new InputData { key = k } }).ToArray();
        Require(SendInput(4, inputs, Marshal.SizeOf(typeof(Input))) == 4, "Shortcut input");
    }

    [DllImport("user32.dll")] static extern IntPtr GetDlgItem(IntPtr hwnd, int id);
    [DllImport("user32.dll")] static extern bool PostMessage(IntPtr hwnd,uint msg,IntPtr w,IntPtr l);
    [DllImport("user32.dll",CharSet=CharSet.Unicode)] static extern int GetWindowText(IntPtr hwnd,StringBuilder title,int size);

    static async Task<bool> ConfirmClear(Shell shell, bool confirm)
    {
        bool answered=false;
        using (var timer=new Timer { Interval=40 }) {
            timer.Tick+=delegate {
                IntPtr dialog=GetForegroundWindow();
                var title=new StringBuilder(80);
                GetWindowText(dialog,title,title.Capacity);
                if(!SaveDialogFocused() || title.ToString()!="Mo Arabic") return;
                timer.Stop();
                answered=PostMessage(GetDlgItem(dialog,confirm?1:2),0x00F5,IntPtr.Zero,IntPtr.Zero);
            };
            timer.Start();
            bool edited=await shell.ArabicEdit("clear",null);
            Require(answered,"Mo Arabic selection confirmation was not shown: "+shell.LastError);
            return edited;
        }
    }
    static void Screenshot(Shell shell,string path) {
        using(var image=new Bitmap(shell.Width,shell.Height))
        using(var g=Graphics.FromImage(image)) {g.CopyFromScreen(shell.Location,Point.Empty,image.Size);image.Save(path);}
    }
    static string DocumentText(string path) {
        using(var zip=ZipFile.OpenRead(path))
        using(var xml=zip.GetEntry("word/document.xml").Open())
            return String.Concat(XDocument.Load(xml).Descendants().Where(x=>x.Name.LocalName=="t").Select(x=>x.Value));
    }
    static async Task ArabicRoundTrip(Shell shell,string evidence)
    {
        Require(await shell.OpenDocument(null),"Create Writer document");
        var tab=shell.Current;
        await ClickEditor(shell,tab);
        await TypeText("Keep بَ"); SendKeys.SendWait("{ENTER}");
        await TypeText("q\u0301 س");
        await Task.Delay(150);
        foreach(char mark in "ًٌٍَُِّْٰ")
            Require(await shell.ArabicEdit("insert",mark.ToString()),"Insert Arabic mark "+shell.LastError);
        Require(EditorFocused(tab),"Mo Arabic returned editor focus");
        string marked=Path.Combine(evidence,"arabic-marked.docx");
        Require(await shell.SaveDocument(tab,marked),"Save Arabic marks");
        string original=DocumentText(marked);
        foreach(char mark in "ًٌٍَُِّْٰ") Require(original.Contains(mark),"Missing mark in OOXML");
        Require(original.Contains("q\u0301") && original.Contains("Keep بَ"),"Mixed text or outside mark changed");
        Require(await shell.CloseDocument(tab) && await shell.OpenDocument(marked),"Reopen marked document");
        tab=shell.Current;
        await shell.FocusTab(tab);
        SendKeys.SendWait("^{END}"); SendKeys.SendWait("+{HOME}"); await Task.Delay(200);
        Require(!await ConfirmClear(shell,false),"Cancel modified the selection");
        Require(await ConfirmClear(shell,true),"Remove selected Arabic marks "+shell.LastError);
        string cleared=Path.Combine(evidence,"arabic-cleared.docx");
        Require(await shell.SaveDocument(tab,cleared),"Save cleared copy");
        string clean=DocumentText(cleared);
        Require(clean=="Keep بَq\u0301 س","Selection-only removal including unrelated mark");
        Require(await shell.ArabicEdit("undo",null),"Undo removal");
        string undone=Path.Combine(evidence,"arabic-undo.docx");
        Require(await shell.SaveDocument(tab,undone) && DocumentText(undone)==original,"Undo restored original text");
        Require(await shell.ArabicEdit("redo",null),"Redo removal");
        string redone=Path.Combine(evidence,"arabic-redo.docx");
        Require(await shell.SaveDocument(tab,redone) && DocumentText(redone)==clean,"Redo restored cleared text");
        shell.arabicMenu.ShowDropDown();
        ((ToolStripMenuItem)shell.arabicMenu.DropDownItems[0]).ShowDropDown();
        await Task.Delay(200);Screenshot(shell,Path.Combine(evidence,"mo-arabic.png"));
        shell.arabicMenu.HideDropDown();
        Require(await shell.CloseDocument(tab),"Close Arabic document");
        Console.WriteLine("PASS: Mo Arabic nine marks, retained focus, reopen, confirmation/cancel, selected removal, undo/redo.");
    }

    static async Task Run(Shell shell, string fixtures, string evidence)
    {
        await Task.Delay(250); Screenshot(shell,Path.Combine(evidence,"home.png"));
        string original = Path.Combine(fixtures, "writer.docx");
        string digest = Hash(original);
        var ticks = new Timer { Interval = 50 };
        int count = 0;
        ticks.Tick += delegate { count++; };
        ticks.Start();
        var watch = Stopwatch.StartNew();
        Require(await shell.OpenDocument(original), "Open Writer " + shell.LastError);
        Console.WriteLine("Writer attached after {0} ms with {1} shell timer ticks", watch.ElapsedMilliseconds, count);
        Require(count > 0, "UI thread did not tick during cold open");
        var first = shell.Current;
        Require(Shell.IsChild(shell.Handle, first.Child), "Writer not inside shell");
        shell.Size = new Size(900, 620);
        await Task.Delay(400);
        Rectangle size;
        Require(GetClientRect(first.Child, out size) && Math.Abs(size.Width - first.Surface.ClientSize.Width) < 8, "Resize");
        Require(await shell.OpenDocument(Path.Combine(fixtures, "calc.xlsx")), "Open Calc " + shell.LastError);
        var sheet = shell.Current;
        Require(sheet != first && Shell.IsChild(sheet.Surface.Handle, sheet.Child), "Second tab");
        await ClickEditor(shell, sheet);
        Shortcut(9);
        var switchTime = Stopwatch.StartNew();
        while (shell.Current != first && switchTime.ElapsedMilliseconds < 3000) await Task.Delay(25);
        Require(shell.Current == first, "Ctrl+Tab failed inside native editor");
        await ClickEditor(shell, first);
        await shell.FocusTab(first);
        await Task.Delay(350);
        const string marker = "MoDocs English العربية";
        await TypeText(marker);
        await Task.Delay(400);
        string cancelled = Path.Combine(evidence, "cancelled.pdf");
        var conversion = shell.ExportFile(original, cancelled);
        await Task.Delay(250);
        await shell.Command("export");
        Require(await conversion == "cancelled" && !File.Exists(cancelled), "Background cancellation");
        Require(Shell.IsChild(shell.Handle, first.Child), "Export cancelled the editor");
        await shell.FocusTab(first);
        const string burst = " Quick1234";
        await TypeText(burst, 0);
        string copy = Path.Combine(evidence, "نسخة.docx");
        await SaveThroughKeyboard(first, copy);
        using (var zip = ZipFile.OpenRead(copy))
        using (var xml = zip.GetEntry("word/document.xml").Open()) {
            string value = String.Concat(XDocument.Load(xml).Descendants().Where(x => x.Name.LocalName == "t").Select(x => x.Value));
            Require(value.Contains(marker + burst), "Keyboard edit missing from independently parsed OOXML");
        }
        Require(Hash(original) == digest, "Original changed");
        Require(!await shell.SaveDocument(first, copy), "Overwrote an existing document");
        await shell.Command("language");
        await Task.Delay(350);
        using (var picture = new Bitmap(shell.Width, shell.Height))
        using (var g = Graphics.FromImage(picture)) {
            g.CopyFromScreen(shell.Location, Point.Empty, picture.Size);
            picture.Save(Path.Combine(evidence, "workspace.png"));
        }
        Require(await shell.CloseDocument(first), "Close edited tab " + shell.LastError);
        Require(await shell.OpenDocument(copy), "Reopen published copy " + shell.LastError);
        Require(Shell.IsChild(shell.Handle, shell.Current.Child), "Reopened frame not embedded");
        Require(await shell.CloseDocument(shell.Current), "Close reopened copy " + shell.LastError);
        Require(await shell.CloseDocument(sheet), "Close sheet " + shell.LastError);
        foreach (string name in new[] { "impress.pptx", "original.png" }) {
            Require(await shell.OpenDocument(Path.Combine(fixtures, name)), "Open " + name + " " + shell.LastError);
            Require(Shell.IsChild(shell.Handle, shell.Current.Child), "Viewer ancestry");
            Require(await shell.CloseDocument(shell.Current), "Close " + name + " " + shell.LastError);
        }
        string pdf = Path.Combine(evidence, "saved.pdf");
        Require(await shell.ExportFile(original, pdf) == "completed", "Real background export");
        Require(await shell.OpenDocument(pdf) && shell.Current.ReadOnly, "Open exported PDF " + shell.LastError);
        Require(await shell.CloseDocument(shell.Current), "Close PDF " + shell.LastError);
        string text = Path.Combine(evidence, "source.txt");
        File.WriteAllText(text, marker, new System.Text.UTF8Encoding(false));
        Require(await shell.OpenDocument(text), "Open UTF-8 text " + shell.LastError);
        string textCopy = Path.Combine(evidence, "text-copy.txt");
        Require(await shell.SaveDocument(shell.Current, textCopy) && File.ReadAllText(textCopy).Contains(marker), "UTF-8 copy");
        Require(await shell.CloseDocument(shell.Current), "Close text " + shell.LastError);
        await ArabicRoundTrip(shell,evidence);
        ticks.Dispose();
        Console.WriteLine("PASS: embedded Writer/Calc, resize, tabs, bilingual keyboard input, save-copy, conflict and reopen.");
    }

    [STAThread] static int Main(string[] args)
    {
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        Directory.CreateDirectory(args[1]);
        var shell = new Shell();
        int result = 1;
        shell.Shown += async delegate {
            try { await Run(shell, args[0], args[1]); result = 0; shell.Close(); }
            catch (Exception error) {
                Console.Error.WriteLine(error);
                using (var image = new Bitmap(shell.Width, shell.Height))
                using (var g = Graphics.FromImage(image)) {
                    g.CopyFromScreen(shell.Location, Point.Empty, image.Size);
                    image.Save(Path.Combine(args[1], "failure.png"));
                }
                Environment.Exit(1);
            }
        };
        Application.Run(shell);
        return result;
    }
}
