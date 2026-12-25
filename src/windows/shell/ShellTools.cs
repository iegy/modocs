using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using System.Windows.Forms;

// The workspace side of the tool pages: one shared tool service, one tab per page.
internal sealed partial class Shell : IToolHost
{
    readonly ToolClient toolClient = new ToolClient();
    readonly ToolStripButton toolsLink = new ToolStripButton { Name = "toolsLink" };
    readonly ToolStripButton fileTools = new ToolStripButton { Name = "fileTools", DisplayStyle = ToolStripItemDisplayStyle.Text, Margin = new Padding(4, 1, 4, 1) };
    static readonly string[] DocumentTypes = { ".docx", ".odt", ".rtf", ".doc", ".dotx", ".ott", ".xlsx", ".xltx", ".xls", ".ods", ".ots", ".csv", ".tsv",
        ".pptx", ".odp", ".ppt", ".potx", ".otp", ".txt", ".pdf", ".tmo", ".png", ".jpg", ".jpeg" };

    bool IToolHost.Arabic { get { return arabic; } }
    bool IToolHost.HighContrast { get { return highContrast; } }
    Color IToolHost.Canvas { get { return Canvas; } }
    Color IToolHost.Card { get { return Card; } }
    Color IToolHost.Ink { get { return Ink; } }
    Color IToolHost.Accent { get { return highContrast ? SystemColors.Highlight : theme.Accent; } }
    Color IToolHost.Outline { get { return OutlineSurface; } }
    Color IToolHost.Selection { get { return highContrast ? SystemColors.Window : theme.Selection(dark); } }
    ToolClient IToolHost.Tools { get { return toolClient; } }
    bool IToolHost.CanOpen(string path) {
        string kind = Path.GetExtension(path).ToLowerInvariant();
        return DocumentTypes.Contains(kind) || TextPage.Kinds.Contains(kind) || ArchivePage.Kinds.Contains(kind) || kind == ".epub";
    }
    async Task IToolHost.OpenFile(string path) { await OpenDocument(path); }
    void IToolHost.ShowPage(string name, string[] files) { ShowToolPage(name, files); }
    void IToolHost.Reveal(string path) {
        try { Process.Start(new ProcessStartInfo("explorer.exe", "/select,\"" + path + "\"") { UseShellExecute = false }); }
        catch (System.ComponentModel.Win32Exception ex) { Error(ex); }
    }

    void InitTools() {
        header.Items.Insert(header.Items.IndexOf(findLink), toolsLink);
        Bind(toolsLink, "tools");
        tools.Items.Insert(tools.Items.IndexOf(star), fileTools);
        Bind(fileTools, "fileTools");
    }

    void RefreshTools(DocumentTab tab, bool showHome) {
        toolsLink.Text = L("Mo Tools");
        WorkspaceText.Describe(toolsLink, L("Every tool for your files in one place"), "Ctrl+T");
        fileTools.Text = L("Tools for this file");
        fileTools.Available = !showHome && tab != null && tab.Page == null && tab.FilePath != null;
        WorkspaceText.Describe(fileTools, L("Convert, protect, compare or send the saved file"));
    }

    void OpenHelp() {
        string page = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, arabic ? "help-ar.html" : "help-en.html");
        try { Process.Start(new ProcessStartInfo(page) { UseShellExecute = true }); }
        catch (System.ComponentModel.Win32Exception) { message.Text = L("Could not open the default browser."); }
    }

    ToolPage CreateToolPage(string name, string[] files) {
        switch (name) {
            case "vault": return new VaultPage(this, files);
            case "drop": return new DropPage(this, files);
            case "versions": return new VersionsPage(this, files);
            case "compare": return new ComparePage(this, files);
            case "rename": return new RenamePage(this, files);
            case "find": return new FindPage(this);
            case "automation": return new AutomationPage(this, files);
            case "pdfedit": return new PdfEditPage(this, files.FirstOrDefault());
            case "text": return new TextPage(this, files.FirstOrDefault());
            case "book": return new BookPage(this, files.FirstOrDefault());
            case "archive": return new ArchivePage(this, files.FirstOrDefault());
            case "studio": return new TmoStudio(this, files);
            case "toolbox": return new ToolboxPage(this, files);
            default: return new ToolboxPage(this, files, name);
        }
    }

    // Five editors at a time, because each one uses the engine's memory. PDF, picture, text and tool tabs are light.
    static bool Heavy(string extension) { return WriterFormat(extension) || CalcFormat(extension) || PresentationFormat(extension) || extension == ".txt"; }
    bool Full(string extension) { return tabs.Pages.Count >= 10 || (Heavy(extension) && tabs.Pages.Count(t => t.Page == null && Heavy(t.Extension)) >= 5); }

    internal DocumentTab ShowToolPage(string name, string[] files) {
        files = files ?? new string[0];
        var open = new[] { "pdfedit", "text", "book", "archive" }.Contains(name) ? null : tabs.Pages.FirstOrDefault(t => t.Page != null && t.PageName == name);
        if (open != null) {
            homeSelected = false;
            tabs.SelectPage(open);
            if (files.Length > 0) open.Page.Take(files);
            RefreshUI();
            return open;
        }
        if (Full(".tools")) { message.Text = L("Close a tab to open another."); return null; }
        var page = CreateToolPage(name, files);
        var tab = new DocumentTab { Id = ++sequence, Extension = ".tools", ReadOnly = true, Page = page, PageName = name, Title = page.Title };
        page.AllowDrop = true;
        page.DragEnter += delegate(object sender, DragEventArgs e) { if (e.Data.GetDataPresent(DataFormats.FileDrop)) e.Effect = DragDropEffects.Copy; };
        page.DragDrop += async delegate(object sender, DragEventArgs e) {
            var paths = e.Data.GetData(DataFormats.FileDrop) as string[];
            if (paths != null && !page.Take(paths)) foreach (string path in paths) await OpenDocument(path);
        };
        homeSelected = false; homeDirty = true;
        tab.Surface.Controls.Add(page);
        tabs.Add(tab);
        page.Rebuild();
        page.Start();
        RefreshUI();
        return tab;
    }

    async Task<bool> CloseToolPage(DocumentTab tab) {
        tab.Busy = true;
        try { if (!await tab.Page.Leave()) return false; }
        catch (IOException ex) { Error(ex); }
        catch (ToolFailure ex) { message.Text = arabic ? ex.Arabic : ex.English; return false; }
        finally { if (!tab.IsDisposed) tab.Busy = false; }
        RemoveTab(tab, false);
        return true;
    }

    // Text, books and archives have their own pages. Other pictures go to the tools that accept them.
    bool OfferTools(string path) {
        string kind = Path.GetExtension(path).ToLowerInvariant();
        string page = ArchivePage.Kinds.Contains(kind) ? "archive" : TextPage.Kinds.Contains(kind) ? "text" : kind == ".epub" ? "book" :
            new[] { ".webp", ".tif", ".tiff", ".bmp", ".gif" }.Contains(kind) ? "toolbox" : null;
        if (page == null) return false;
        Remember(path);
        ShowToolPage(page, new[] { path });
        return true;
    }

    // Time Machine: every completed save adds an encrypted local version. Closing waits for it.
    Task keeping = Task.FromResult(0);
    void KeepVersion(string path) { keeping = Task.WhenAll(keeping, AddVersion(path)); }
    async Task AddVersion(string path) {
        if (WorkspaceSettings.Read("Versions", "on") != "on") return;
        bool idle = !toolClient.Started;
        try { await toolClient.Api("versions.add", new { path }); }
        catch (ToolFailure ex) { if (!closing) message.Text = arabic ? ex.Arabic : ex.English; }
        catch (IOException ex) { RecordError(ex); }
        catch (InvalidOperationException ex) { RecordError(ex); return; }
        if (lowMemory && idle && !tabs.Pages.Any(t => t.Page != null)) toolClient.Rest();
    }

    // A TMO document is shown by the native PDF viewer from a private copy made by its own engine.
    async Task<string> ViewTmo(string path) {
        string password = "";
        while (true) {
            try { return (await toolClient.Api("tmo.view", new { path, password })).Text("path"); }
            catch (ToolFailure failure) {
                if (failure.Cancelled || failure.English.IndexOf("password", StringComparison.OrdinalIgnoreCase) < 0) throw;
                password = AskPassword(Path.GetFileName(path), arabic ? failure.Arabic : failure.English);
                if (password == null) throw new OperationCanceledException();
            }
        }
    }

    string AskPassword(string title, string question) {
        using (var box = Dialog(title)) {
            box.Name = "DocumentPassword"; box.ClientSize = new Size(420, 170); box.FormBorderStyle = FormBorderStyle.FixedDialog;
            var layout = new TableLayoutPanel { Dock = DockStyle.Fill, Padding = new Padding(16), ColumnCount = 1 };
            var field = new TextBox { Name = "password", AccessibleName = L("Password"), UseSystemPasswordChar = true, Dock = DockStyle.Top };
            var ok = HomeButton(L("Open…"), false); ok.DialogResult = DialogResult.OK;
            var cancel = HomeButton(L("Cancel"), false); cancel.DialogResult = DialogResult.Cancel;
            var actions = new FlowLayoutPanel { AutoSize = true, Dock = DockStyle.Fill };
            actions.Controls.AddRange(new Control[] { ok, cancel });
            layout.Controls.Add(new Label { Text = question, AutoSize = true, MaximumSize = new Size(380, 0) });
            layout.Controls.Add(field); layout.Controls.Add(actions);
            box.Controls.Add(layout); box.AcceptButton = ok; box.CancelButton = cancel;
            box.Shown += delegate { field.Focus(); };
            Colorize(box);
            return box.ShowDialog(this) == DialogResult.OK ? field.Text : null;
        }
    }
}
