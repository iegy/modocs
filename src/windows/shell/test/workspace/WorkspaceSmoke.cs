using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Threading.Tasks;
using System.Windows.Forms;
using System.Xml.Linq;

internal static class WorkspaceSmoke
{
    static void Require(bool condition, string reason)
    {
        if (!condition) throw new InvalidOperationException(reason);
    }

    static IEnumerable<Control> Children(Control parent)
    {
        return parent.Controls.Cast<Control>().SelectMany(c => new[] { c }.Concat(Children(c)));
    }

    static async Task Wait(Func<bool> condition, string stage, int milliseconds = 10000)
    {
        var clock = Stopwatch.StartNew();
        while (!condition() && clock.ElapsedMilliseconds < milliseconds) await Task.Delay(40);
        Require(condition(), stage);
    }

    static ToolStripItem Item(Shell shell, string label)
    {
        return Children(shell).OfType<ToolStrip>().SelectMany(strip => strip.Items.Cast<ToolStripItem>())
            .Single(item => item.Available && item.Text == label);
    }

    static void Capture(Shell shell, string evidence, string name)
    {
        using (var bitmap = new Bitmap(shell.Width, shell.Height))
        using (var graphics = Graphics.FromImage(bitmap)) {
            graphics.CopyFromScreen(shell.Location, Point.Empty, bitmap.Size);
            bitmap.Save(Path.Combine(evidence, name + ".png"));
        }
    }

    static async Task SetOptions(Shell shell, bool dark, bool arabic, bool remember, bool clear)
    {
        shell.BeginInvoke((Action)delegate { shell.Command("settings").GetAwaiter().GetResult(); });
        await Wait(() => Application.OpenForms["WorkspaceSettings"] != null, "Open settings");
        var dialog = Application.OpenForms["WorkspaceSettings"];
        var boxes = Children(dialog).OfType<CheckBox>().ToArray();
        Require(boxes.Length == 4 && boxes.All(c => c.AccessibilityObject.Name.Length > 0), "Settings accessible names");
        boxes.Single(c => c.Name == "theme").Checked = dark;
        boxes.Single(c => c.Name == "language").Checked = arabic;
        boxes.Single(c => c.Text.StartsWith("Remember") || c.Text.StartsWith("تذكر")).Checked = remember;
        boxes.Single(c => c.Text.StartsWith("Clear") || c.Text.StartsWith("مسح")).Checked = clear;
        ((Button)dialog.Controls.Find("apply", true).Single()).PerformClick();
        await Wait(() => Application.OpenForms["WorkspaceSettings"] == null, "Apply settings");
    }

    static void CheckHome(Shell shell, bool dark, bool arabic)
    {
        var cards = Children(shell).OfType<TemplateButton>().Where(control => control.Visible).ToArray();
        Require(cards.Length == 4, "Four visible creation choices");
        var first = cards.Single(c => c.Text == (arabic ? "مستند فارغ" : "Blank document"));
        var last = cards.Single(c => c.AccessibleDescription == "PPTX");
        Require((first.Left > last.Left) == arabic && first.RightToLeft == (arabic ? RightToLeft.Yes : RightToLeft.No), "Physical template order and reading direction");
        Require((shell.BackColor.GetBrightness() < 0.4) == dark, "Visible workspace theme");
        foreach (var card in cards)
            Require(card.CanSelect && card.AccessibilityObject.Name == card.Text &&
                card.AccessibilityObject.Role == AccessibleRole.PushButton, "Keyboard-accessible template button " + card.Text);
        Require(Item(shell, arabic ? "بحث عن أداة" : "Find a tool").AccessibilityObject.Name.Length > 0, "Accessible command finder");
    }

    static XDocument Part(string path, string name)
    {
        using (var zip = ZipFile.OpenRead(path))
        using (var source = zip.GetEntry(name).Open()) return XDocument.Load(source);
    }

    static async Task Template(Shell shell, string label, string path)
    {
        var tile = Children(shell).OfType<TemplateButton>().Single(b => b.Visible && b.Text == label);
        tile.Focus();
        Require(tile.Focused, "Template keyboard focus");
        SendKeys.SendWait("{SPACE}");
        await Wait(() => shell.Current != null && !shell.Current.Busy && shell.Current.Child != IntPtr.Zero,
            "Create " + label, 45000);
        var tab = shell.Current;
        Require(Shell.IsChild(tab.Surface.Handle, tab.Child), "Embedded template");
        Require(await shell.SaveDocument(tab, path), "Save template " + shell.LastError);
        Require(await shell.CloseDocument(tab), "Close saved template");
        Require(await shell.OpenDocument(path), "Reopen template");
        Require(await shell.CloseDocument(shell.Current), "Close reopened template");
        Console.WriteLine("Created, saved and reopened " + Path.GetFileName(path));
    }

    static async Task Search(Shell shell, string query, string result)
    {
        shell.Activate();
        var card = Children(shell).OfType<TemplateButton>().First(c => c.Visible);
        card.Focus();
        SendKeys.SendWait("^k");
        await Wait(() => Application.OpenForms["CommandSearch"] != null, "Ctrl+K opened search");
        var dialog = Application.OpenForms["CommandSearch"];
        var field = Children(dialog).OfType<TextBox>().Single();
        var list = Children(dialog).OfType<ListBox>().Single();
        Require(field.Focused && field.AccessibilityObject.Name.Length > 0, "Initial search focus and label");
        field.Text = "zz-no-command";
        Require(list.Items.Count == 0, "Unmatched command");
        field.Text = query;
        Require(list.Items.Count == 1 && list.GetItemText(list.SelectedItem) == result, "Filtered localized command");
        SendKeys.SendWait("{DOWN}");
        Require(list.Focused, "Keyboard result navigation");
        SendKeys.SendWait("{ENTER}");
        await Wait(() => Application.OpenForms["CommandSearch"] == null, "Execute command");
    }

    static async Task Exercise(Shell shell, string evidence)
    {
        // The package job uses a disposable runner profile. Check all four combinations.
        foreach (bool arabic in new[] { false, true }) {
            foreach (bool dark in new[] { false, true }) {
                await SetOptions(shell, dark, arabic, true, false);
                CheckHome(shell, dark, arabic);
                await Task.Delay(150);
                Capture(shell, evidence, (arabic ? "ar" : "en") + (dark ? "-dark" : "-light"));
            }
        }
        await Search(shell, "الرئيسية", "الرئيسية");
        string notes = Path.Combine(evidence, "minutes.docx");
        string sheet = Path.Combine(evidence, "budget.xlsx");
        string slide = Path.Combine(evidence, "title.pptx");
        await Template(shell, "محضر اجتماع", notes);
        var paragraphs = Part(notes, "word/document.xml").Descendants().Where(x => x.Name.LocalName == "t").Select(x => x.Value);
        Require(new[] { "محضر اجتماع", "جدول الأعمال", "القرارات", "الإجراءات التالية" }.All(paragraphs.Contains), "Writer template contents");
        await SetOptions(shell, false, false, true, false);
        await Search(shell, "Home", "Home");
        await Template(shell, "Expense sheet", sheet);
        Require(Part(sheet, "xl/worksheets/sheet1.xml").Descendants().Any(x => x.Name.LocalName == "f" && x.Value == "SUM(B2:B11)"), "Saved expense formula");
        await Template(shell, "Title slide", slide);
        Require(Part(slide, "ppt/slides/slide1.xml").Descendants().Any(x => x.Name.LocalName == "t" && x.Value == "Presentation title"), "Saved slide title");

        var recent = Children(shell).OfType<Button>().Single(b => b.Visible && b.Text.StartsWith("minutes.docx"));
        recent.PerformClick();
        await Wait(() => shell.Current != null && shell.Current.FilePath == notes && !shell.Current.Busy, "Open recent");
        var handle = shell.Current.Child;
        Item(shell, "Favorite").PerformClick();
        await SetOptions(shell, true, true, false, true);
        Require(shell.Current.Child == handle && Shell.IsChild(shell.Handle, handle), "Editor survived theme and RTL change");
        Require(WorkspaceSettings.Paths("Recent").Length == 0, "Clear history");
        await shell.CloseDocument(shell.Current);
        Require(await shell.OpenDocument(sheet), "Open with disabled history");
        Require(await shell.CloseDocument(shell.Current), "Close with disabled history");
        Require(WorkspaceSettings.Paths("Recent").Length == 0, "Disabled history stayed empty");
        Console.WriteLine("PASS themes, RTL, templates, search, recent files, favorite and settings.");
    }

    static async Task Restart(Shell shell, string evidence)
    {
        CheckHome(shell, true, true);
        var button = Children(shell).OfType<Button>().Single(b => b.Visible && b.Text.StartsWith("minutes.docx"));
        button.PerformClick();
        await Wait(() => shell.Current != null && !shell.Current.Busy && shell.Current.FilePath == Path.Combine(evidence,"minutes.docx"), "Reopen persisted favorite");
        Item(shell, "إزالة من المفضلة").PerformClick();
        Require(await shell.CloseDocument(shell.Current), "Close favorite");
        Require(!Children(shell).OfType<Button>().Any(b => b.Visible && b.Text.StartsWith("minutes.docx")), "Removed favorite while history disabled");
        Console.WriteLine("PASS fresh process restored theme, language, history policy and favorite.");
    }

    [STAThread] static int Main(string[] args)
    {
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        var shell = new Shell();
        shell.Shown += async delegate {
            try {
                if (args[0] == "workspace") await Exercise(shell, args[1]); else await Restart(shell, args[1]);
                shell.Close();
            } catch (Exception ex) {
                Console.Error.WriteLine(ex);
                Capture(shell, args[1], args[0] + "-failure");
                Environment.Exit(1);
            }
        };
        Application.Run(shell);
        return 0;
    }
}
