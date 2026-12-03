using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Windows.Forms;
using Microsoft.Win32;

// Workspace preferences are local to the signed-in Windows user. Only paths
// explicitly opened or starred by the user are kept, never document contents.
internal sealed class WorkspaceSettings
{
    const string Key = @"Software\iegy\MoDocs\Workspace";
    internal static string Read(string name, string fallback) {
        return Registry.GetValue(@"HKEY_CURRENT_USER\" + Key, name, fallback) as string ?? fallback;
    }
    internal static void Write(string name, string value) {
        using (var key = Registry.CurrentUser.CreateSubKey(Key)) key.SetValue(name, value);
    }
    internal static string[] Paths(string name) {
        return Registry.GetValue(@"HKEY_CURRENT_USER\" + Key, name, null) as string[] ?? new string[0];
    }
    internal static void WritePaths(string name,string[] values) {
        using (var key=Registry.CurrentUser.CreateSubKey(Key)) key.SetValue(name,values,RegistryValueKind.MultiString);
    }
    internal static void Update(string name, string path, bool add) {
        using (var key = Registry.CurrentUser.CreateSubKey(Key)) {
            var paths = ((string[])key.GetValue(name, new string[0])).Where(p =>
                !String.Equals(p, path, StringComparison.OrdinalIgnoreCase)).ToList();
            if (add) paths.Insert(0, path);
            key.SetValue(name, paths.Take(32).ToArray(), RegistryValueKind.MultiString);
        }
    }
    internal static void ClearRecent() {
        using (var key = Registry.CurrentUser.CreateSubKey(Key)) key.DeleteValue("Recent", false);
    }
}

// A focusable Windows button with a format preview. Native keyboard and
// accessibility behavior comes from Button; the diagram is decorative.
internal sealed class TemplateButton : Button
{
    readonly string format, kind;
    readonly Color accent, surface, ink;
    bool hover;
    public TemplateButton(string name,string type,Color background,Color foreground,bool dark)
    {
        Text=AccessibleName=name; kind=type;
        format=type=="budget"?"XLSX":type=="slides"?"PPTX":"DOCX";
        AccessibleDescription=format; surface=BackColor=background;ink=ForeColor=foreground;
        AccessibleRole=AccessibleRole.PushButton;
        var formatInk=type=="budget"?(dark?Color.MediumAquamarine:Color.SeaGreen):
            type=="slides"?(dark?Color.LightSalmon:Color.Sienna):(dark?Color.LightSkyBlue:Color.FromArgb(35,60,156));
        accent=WorkspaceTheme.Contrast(formatInk,surface)>=4.5 ? formatInk : ink;
        FlatStyle=FlatStyle.Flat;Margin=new Padding(4);Size=new Size(164,110);
        SetStyle(ControlStyles.OptimizedDoubleBuffer|ControlStyles.UserPaint,true);
    }
    protected override void OnMouseEnter(EventArgs e) {hover=true;Invalidate();base.OnMouseEnter(e);}
    protected override void OnMouseLeave(EventArgs e) {hover=false;Invalidate();base.OnMouseLeave(e);}
    protected override void OnPaint(PaintEventArgs e)
    {
        var g=e.Graphics;g.Clear(surface);
        bool rtl=RightToLeft==RightToLeft.Yes;
        int x=rtl?Width-43:15;
        using(var outline=new Pen(hover||Focused?accent:Color.FromArgb(150,155,170)))
        using(var strokes=new Pen(accent,2)) {
            g.DrawRectangle(outline,0,0,Width-1,Height-1);
            g.DrawLine(strokes,1,1,Width-2,1);
            if(kind=="slides") {
                g.DrawRectangle(strokes,x,18,29,18);g.DrawLine(strokes,x+14,37,x+14,42);g.DrawLine(strokes,x+8,42,x+20,42);
            } else {
                g.DrawRectangle(strokes,x,14,24,28);
                for(int i=0;i<3;i++) g.DrawLine(strokes,x+4,21+6*i,x+19,21+6*i);
                if(kind=="budget") g.DrawLine(strokes,x+12,18,x+12,38);
            }
        }
        var flags=TextFormatFlags.VerticalCenter|TextFormatFlags.EndEllipsis|TextFormatFlags.NoPrefix;
        if(rtl) flags|=TextFormatFlags.RightToLeft|TextFormatFlags.Right;
        TextRenderer.DrawText(g,Text,Font,new Rectangle(13,49,Width-26,30),ink,flags);
        TextRenderer.DrawText(g,format,Font,new Rectangle(13,77,Width-26,24),accent,flags);
        if(Focused && ShowFocusCues) ControlPaint.DrawFocusRectangle(g,new Rectangle(4,4,Width-8,Height-8),ink,surface);
    }
}

// Keep the text and background paired when Windows highlights a dark toolbar
// button or the active document tab, including keyboard selection.
internal sealed class WorkspaceStripRenderer : ToolStripSystemRenderer
{
    Color menuSurface=SystemColors.Menu, menuInk=SystemColors.MenuText;
    Color selectedSurface=SystemColors.Highlight, selectedInk=SystemColors.HighlightText;

    internal void SetColors(Color surface,Color ink,Color selection,Color selectionInk)
    {
        menuSurface=surface;
        menuInk=ink;
        selectedSurface=selection;
        selectedInk=selectionInk;
    }

    static bool Highlighted(ToolStripItem item)
    {
        var button = item as ToolStripButton;
        return item.Enabled && (item.Selected || item.Pressed || (button!=null && button.Checked));
    }
    protected override void OnRenderButtonBackground(ToolStripItemRenderEventArgs e)
    {
        if (Highlighted(e.Item))
            PaintHighlight(e);
        else base.OnRenderButtonBackground(e);
    }
    protected override void OnRenderDropDownButtonBackground(ToolStripItemRenderEventArgs e)
    {
        if(Highlighted(e.Item)) PaintHighlight(e);
        else base.OnRenderDropDownButtonBackground(e);
    }
    protected override void OnRenderMenuItemBackground(ToolStripItemRenderEventArgs e)
    {
        if(Highlighted(e.Item)) PaintHighlight(e);
        else if(!(e.ToolStrip is ToolStripDropDown)) base.OnRenderMenuItemBackground(e);
    }
    protected override void OnRenderToolStripBackground(ToolStripRenderEventArgs e)
    {
        if(e.ToolStrip is ToolStripDropDown) {
            using(var brush=new SolidBrush(menuSurface)) e.Graphics.FillRectangle(brush,e.AffectedBounds);
        } else base.OnRenderToolStripBackground(e);
    }
    protected override void OnRenderImageMargin(ToolStripRenderEventArgs e)
    {
        using(var brush=new SolidBrush(menuSurface)) e.Graphics.FillRectangle(brush,e.AffectedBounds);
    }
    void PaintHighlight(ToolStripItemRenderEventArgs e)
    {
        using(var brush=new SolidBrush(selectedSurface)) e.Graphics.FillRectangle(brush,new Rectangle(Point.Empty,e.Item.Size));
    }
    protected override void OnRenderItemText(ToolStripItemTextRenderEventArgs e)
    {
        if (Highlighted(e.Item)) e.TextColor = selectedInk;
        else if(e.Item.Enabled && e.ToolStrip is ToolStripDropDown) e.TextColor=menuInk;
        base.OnRenderItemText(e);
    }
}

internal sealed partial class Shell
{
    readonly Panel home = new Panel { Dock = DockStyle.Fill, AutoScroll = true, Padding = new Padding(28,18,28,18) };
    readonly ToolStrip header = new ToolStrip { GripStyle = ToolStripGripStyle.Hidden, Padding = new Padding(10,6,10,6) };
    readonly ToolStripLabel wordmark = new ToolStripLabel("MoDocs");
    readonly ToolStripLabel section = new ToolStripLabel();
    readonly ToolStripButton homeLink = new ToolStripButton(), findLink = new ToolStripButton(), settingsLink = new ToolStripButton();
    readonly ToolStripButton star = new ToolStripButton();
    readonly WorkspaceStripRenderer workspaceRenderer = new WorkspaceStripRenderer();
    bool dark, highContrast, homeSelected, homeDirty = true;
    WorkspaceTheme theme;
    string appearance;
    Color Canvas { get { return highContrast ? SystemColors.Window : theme.Canvas(dark); } }
    Color Card { get { return highContrast ? SystemColors.Window : theme.Card(dark); } }
    Color Ink { get { return highContrast ? SystemColors.WindowText : dark ? Color.WhiteSmoke : theme.Primary; } }
    Color HeaderInk { get { return highContrast ? SystemColors.WindowText : Color.White; } }
    Color AccentInk(Color background) { return highContrast ? SystemColors.HotTrack : theme.AccentText(background); }

    void InitWorkspace()
    {
        arabic = WorkspaceSettings.Read("Language", arabic ? "ar" : "en") == "ar";
        theme = WorkspaceTheme.Find(WorkspaceSettings.Read("ThemePalette", "ocean"));
        appearance = WorkspaceTheme.NormalizeMode(WorkspaceSettings.Read("Theme", "auto"));
        dark = WorkspaceTheme.IsDark(appearance);
        highContrast = SystemInformation.HighContrast;
        wordmark.Font = new Font("Segoe UI", 15, FontStyle.Bold);
        wordmark.Image = Icon.ToBitmap(); wordmark.Margin = new Padding(5,0,18,0);
        section.Margin = new Padding(6,0,12,0);
        header.Items.AddRange(new ToolStripItem[] { wordmark, homeLink, findLink, settingsLink });
        header.Renderer = tools.Renderer = status.Renderer = workspaceRenderer;
        tabs.SetStripRenderer(workspaceRenderer);
        tabContext.Renderer=workspaceRenderer;
        tools.Items.Insert(0,section);
        tools.Items.Insert(tools.Items.IndexOf(buttons["language"]),star);
        Bind(homeLink,"home"); Bind(findLink,"search"); Bind(settingsLink,"settings"); Bind(star,"star");
        InitTabs();
        InitWorkspaceView();
        InitWriterTools();
        RefreshGlyphs();
        SystemEvents.UserPreferenceChanged += SystemAppearanceChanged;
        Disposed += delegate { SystemEvents.UserPreferenceChanged -= SystemAppearanceChanged; };
        InitArabic();
        arabicMenu.DropDown.Renderer=tabsLink.DropDown.Renderer=viewLink.DropDown.Renderer=workspaceRenderer;
        header.TabStop = tools.TabStop = true;
        header.AccessibleRole = tools.AccessibleRole = AccessibleRole.ToolBar;
        home.AccessibleRole = AccessibleRole.Pane;
    }

    void RefreshGlyphs()
    {
        var ink = AccentInk(Card);
        var icons = new Dictionary<string,string> {{"new","\uE710"},{"open","\uE8E5"},{"save","\uE74E"},{"writerSearch","\uE721"},
            {"close","\uE711"},{"export","\uE72D"},{"language","\uE774"}};
        foreach (var pair in icons) SetGlyph(buttons[pair.Key],pair.Value,ink);
        SetGlyph(star,"\uE734",ink);
        SetGlyph(homeLink,"\uE80F",HeaderInk);
        SetGlyph(findLink,"\uE721",HeaderInk);
        SetGlyph(settingsLink,"\uE713",HeaderInk);
    }

    void SystemAppearanceChanged(object sender, UserPreferenceChangedEventArgs e)
    {
        if (!IsHandleCreated || IsDisposed) return;
        try { BeginInvoke((Action)delegate { ApplyAppearance(theme, appearance); }); }
        catch (InvalidOperationException) { /* The window closed before the notification arrived. */ }
    }

    void ApplyAppearance(WorkspaceTheme next, string mode)
    {
        bool nextDark = WorkspaceTheme.IsDark(mode), nextHighContrast = SystemInformation.HighContrast;
        bool changed = theme != next || dark != nextDark || highContrast != nextHighContrast;
        theme = next;
        appearance = mode;
        dark = nextDark;
        highContrast = nextHighContrast;
        if (!changed) return;
        RefreshGlyphs();
        foreach (var page in tabs.Pages) {
            if (page.ImageView != null) Colorize(page.ImageView);
            if (page.PdfView != null) Colorize(page.PdfView);
        }
        NewHome();
    }

    internal static void SetGlyph(ToolStripButton button, string glyph, Color color) {
        var image = new Bitmap(20,20);
        using (var g=Graphics.FromImage(image))
        using (var font=new Font("Segoe MDL2 Assets",11))
        using (var brush=new SolidBrush(color))
            g.DrawString(glyph,font,brush,0,0);
        var previous=button.Image;
        button.Image=image;
        if(previous!=null) previous.Dispose();
        button.DisplayStyle=ToolStripItemDisplayStyle.ImageAndText;
    }
    void Bind(ToolStripButton button, string action) {
        button.Click += async delegate { await Command(action); };
    }
    void RefreshWorkspace()
    {
        bool showHome = tabs.Pages.Count == 0 || homeSelected;
        home.Visible = showHome; tabs.Visible = !showHome;
        var dir = arabic ? RightToLeft.Yes : RightToLeft.No;
        workspaceRenderer.SetColors(Card,Ink,highContrast ? SystemColors.Highlight : AccentInk(Card),
            highContrast ? SystemColors.HighlightText : Card);
        header.RightToLeft = home.RightToLeft = dir;
        header.BackColor=highContrast ? SystemColors.Window : theme.Primary; header.ForeColor=HeaderInk;
        home.BackColor=BackColor=Canvas; tools.BackColor=status.BackColor=Card;
        tools.ForeColor=status.ForeColor=Ink;
        if(tools.OverflowButton.HasDropDownItems) tools.OverflowButton.DropDown.Renderer=workspaceRenderer;
        tabs.BackColor=Canvas;
        foreach (var page in tabs.Pages) page.BackColor=page.Surface.BackColor=Canvas;
        tabs.UpdateHeaders(dir,Card,Ink,L("Open documents"),verticalTabs,TabLabel("pinned"));
        header.AccessibleName=L("Workspace navigation");
        home.AccessibleName=homeLink.Text=L("Home");
        findLink.Text=L("Find a tool");
        findLink.ToolTipText=findLink.Text+" (Ctrl+K)";
        settingsLink.Text=L("Settings");
        tabsLink.Text=tabsLink.AccessibleName=TabLabel("tabs");
        foreach (ToolStripItem item in header.Items) item.ForeColor=HeaderInk;
        var tab=Current;
        section.Text=showHome ? L("Workspace") : tab == null ? "" : tab.Extension.Substring(1).ToUpperInvariant();
        section.ForeColor=AccentInk(Card);
        tools.AccessibleName=L("Contextual ribbon");
        foreach (string id in new[]{"save","saveAs","copy","print","preview","close","export"}) buttons[id].Visible=!showHome;
        RefreshWriterTools(tab,showHome);
        arabicMenu.Visible=!showHome && tab!=null && !tab.ReadOnly;
        arabicMenu.Enabled=tab!=null && !tab.Busy && tab.Editor != null && !tab.Editor.IsDisconnected;
        arabicMenu.AccessibleName=L("Mo Arabic text tools");
        star.Visible=!showHome && tab!=null && tab.FilePath!=null;
        if (star.Available) {
            star.Checked = WorkspaceSettings.Paths("Favorites").Contains(tab.FilePath,StringComparer.OrdinalIgnoreCase);
            star.Text=star.Checked ? L("Unfavorite") : L("Favorite");
        }
        if (showHome && homeDirty) { BuildHome(); homeDirty=false; }
        RefreshWorkspaceView(showHome);
    }
    void NewHome() { homeDirty=true; RefreshUI(); }
    void SetWorkspaceLanguage(bool ar) {
        arabic=ar;
        foreach(var page in tabs.Pages) {
            if(page.ImageView!=null) page.ImageView.SetLanguage(ar);
            if(page.PdfView!=null) page.PdfView.SetLanguage(ar);
        }
        WorkspaceSettings.Write("Language",ar ? "ar" : "en");
    }
    const string Credit = "Mohammed Hussein | iegy.net";

    void OpenCredit() {
        try { launchPublisher(new Uri("https://iegy.net")); }
        catch (System.ComponentModel.Win32Exception) { message.Text = L("Could not open the default browser."); }
    }

    LinkLabel CreditLink() {
        var link = new LinkLabel { Text = Credit, AccessibleName = Credit, AutoSize = true, TabStop = true,
            LinkColor = AccentInk(Canvas), VisitedLinkColor = AccentInk(Canvas), Margin = new Padding(4, 8, 4, 8) };
        link.LinkClicked += delegate { OpenCredit(); };
        return link;
    }

    void BuildHome()
    {
        home.SuspendLayout();
        while (home.Controls.Count > 0) home.Controls[0].Dispose();
        var stack=new TableLayoutPanel { Dock=DockStyle.Top, AutoSize=true, ColumnCount=1, GrowStyle=TableLayoutPanelGrowStyle.AddRows };
        stack.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100));
        home.Controls.Add(stack);
        AddHeading(stack,L("Document workspace"),21);
        AddHeading(stack,L("Start from a template"),12);
        var cards=new FlowLayoutPanel { AutoSize=true,Dock=DockStyle.Fill,WrapContents=true };
        stack.Controls.Add(cards);
        foreach (string key in new[]{"blank","minutes","budget","slides"}) {
            string template=key;
            var card=new TemplateButton(TemplateLabel(key),key,Card,Ink,dark);
            card.Click+=async delegate { await OpenDocument(null,template); };
            cards.Controls.Add(card);
        }
        AddHeading(stack,L("Favorites"),13);
        AddFiles(stack,"Favorites",L("Star an open document to keep it here."));
        AddHeading(stack,L("Recent files"),13);
        AddFiles(stack,"Recent",L("Files you open will appear here."));
        if (tabs.Pages.Count>0) {
            var back=HomeButton(L("Return to document"),false);
            back.Click+=async delegate { homeSelected=false; RefreshUI(); await FocusTab(Current); };
            stack.Controls.Add(back);
        }
        var recover = HomeButton(L("Recover a document…"), false);
        recover.Click += async delegate { await RestoreCopy(); };
        stack.Controls.Add(recover);
        stack.Controls.Add(CreditLink());
        var about = HomeButton(L("About MoDocs"), false);
        about.Click += delegate {
            using (var box = Dialog(about.Text)) {
                var layout = new FlowLayoutPanel { Dock = DockStyle.Fill, FlowDirection = FlowDirection.TopDown, Padding = new Padding(12) };
                layout.Controls.Add(new Label { Text = "MoDocs", AutoSize = true });
                layout.Controls.Add(CreditLink());
                var logs = HomeButton(L("Export error log…"), false);
                logs.Click += delegate { ExportErrorLog(); };
                layout.Controls.Add(logs);
                box.Controls.Add(layout);
                box.ShowDialog(this);
            }
        };
        stack.Controls.Add(about);
        home.ResumeLayout(true);
    }
    static string NewDocumentExtension(string template) {
        switch (template) {
            case "sheet": case "budget": return ".xlsx";
            case "presentation": case "slides": return ".pptx";
            case "text": return ".txt";
            case "odt": return ".odt";
            case "rtf": return ".rtf";
            case "doc": return ".doc";
            default: return ".docx";
        }
    }

    string TemplateLabel(string key) {
        switch(key) {
            case "odt": return L("OpenDocument Text (.odt)");
            case "rtf": return L("Rich Text Format (.rtf)");
            case "doc": return L("Word 97–2003 document (.doc)");
            case "sheet": return L("Spreadsheet (.xlsx)");
            case "presentation": return L("Presentation (.pptx)");
            case "text": return L("Plain text (.txt)");
            case "minutes": return L("Meeting notes");
            case "budget": return L("Expense sheet");
            case "slides": return L("Title slide");
            default: return L("Blank document");
        }
    }
    void AddHeading(TableLayoutPanel panel,string text,float size) {
        var label=new Label {Text=text,ForeColor=Ink,AutoSize=true,Margin=new Padding(4,12,4,7),Font=new Font("Segoe UI",size,FontStyle.Bold)};
        panel.Controls.Add(label);
    }
    Button HomeButton(string text,bool tile) {
        var button=new Button {Text=text,AccessibleName=text,AutoSize=true,FlatStyle=FlatStyle.Flat,BackColor=Card,ForeColor=Ink,
            AutoSizeMode=AutoSizeMode.GrowAndShrink,Padding=new Padding(12,tile?14:5,12,tile?14:5),Margin=new Padding(3)};
        button.FlatAppearance.BorderColor=AccentInk(Card);
        return button;
    }
    void AddFiles(TableLayoutPanel stack,string name,string hint) {
        var paths=WorkspaceSettings.Paths(name);
        if(paths.Length==0) { stack.Controls.Add(new Label {Text=hint,ForeColor=Ink,AutoSize=true,Margin=new Padding(5,3,5,8)}); return; }
        foreach(var path in paths) {
            string file=path;
            var item=HomeButton(Path.GetFileName(file)+"     "+Path.GetDirectoryName(file),false);
            item.Click+=async delegate { await OpenDocument(file); };
            stack.Controls.Add(item);
        }
    }
    void Settings()
    {
        using(var box=Dialog(L("Settings"))) {
            box.Name="WorkspaceSettings";
            var savedTheme=theme;
            string savedAppearance=appearance;
            var layout=new FlowLayoutPanel {Dock=DockStyle.Fill, FlowDirection=FlowDirection.TopDown,Padding=new Padding(14),WrapContents=false,AutoScroll=true};
            var palette=SettingsChoice("themePalette",L("Theme"),
                WorkspaceTheme.Choices.Select(choice => (object)L(choice.Name)).ToArray());
            string[] modes={"light","dark","auto"};
            var mode=SettingsChoice("theme",L("Appearance"),
                new object[]{L("Light"),L("Dark"),L("Automatic (system)")});
            palette.SelectedIndex=Array.IndexOf(WorkspaceTheme.Choices,savedTheme);
            mode.SelectedIndex=Array.IndexOf(modes,savedAppearance);
            var reset=HomeButton(L("Reset appearance"),false);reset.Name="resetTheme";
            var rtl=new CheckBox {Name="language",Text="العربية",Checked=arabic,AutoSize=true};
            var officeLanguage=new Label {Text=L("Close open Office tabs to apply the interface language to their native controls."),AutoSize=true,MaximumSize=new Size(360,0)};
            var remember=new CheckBox {Name="remember",Text=L("Remember recent paths on this PC"),Checked=WorkspaceSettings.Read("History","on")=="on",AutoSize=true};
            var saveTabs=new CheckBox {Name="saveTabs",Text=L("Remember workspace paths for manual restore"),Checked=rememberWorkspace,AutoSize=true};
            var clear=new CheckBox {Name="clearRecent",Text=L("Clear recent paths on save"),AutoSize=true};
            var memory = new ComboBox { Name="memoryMode", DropDownStyle=ComboBoxStyle.DropDownList, Width=330,
                AccessibleName=L("Office memory mode (next launch)") };
            memory.Items.AddRange(new object[] { L("Automatic (low on 4 GB or less)"),
                L("Low memory — shared Office engine"), L("Standard — isolated Office engines") });
            memory.SelectedIndex = memoryPreference == "low" ? 1 : memoryPreference == "standard" ? 2 : 0;
            var memoryLabel = new Label { Text=memory.AccessibleName, AutoSize=true };
            var ok=HomeButton(L("Apply"),false); ok.Name="apply"; ok.DialogResult=DialogResult.OK;
            var cancel=HomeButton(L("Cancel"),false);cancel.DialogResult=DialogResult.Cancel;
            var actions=new FlowLayoutPanel {AutoSize=true};
            actions.Controls.AddRange(new Control[]{ok,cancel});
            layout.Controls.AddRange(new Control[]{new Label {Text=palette.AccessibleName,AutoSize=true},palette,
                new Label {Text=mode.AccessibleName,AutoSize=true},mode,reset,rtl,officeLanguage,remember,saveTabs,clear,memoryLabel,memory,actions});
            box.Height = 550;
            box.Controls.Add(layout); box.AcceptButton=ok; box.CancelButton=cancel;Colorize(box);
            EventHandler preview=delegate {
                ApplyAppearance(WorkspaceTheme.Choices[palette.SelectedIndex],modes[mode.SelectedIndex]);
                Colorize(box);
            };
            palette.SelectedIndexChanged+=preview;
            mode.SelectedIndexChanged+=preview;
            reset.Click+=delegate {palette.SelectedIndex=0;mode.SelectedIndex=2;};
            if(box.ShowDialog(this)!=DialogResult.OK) {
                ApplyAppearance(savedTheme,savedAppearance);
                return;
            }
            memoryPreference = new[] { "auto", "low", "standard" }[memory.SelectedIndex];
            WorkspaceSettings.Write("MemoryMode", memoryPreference);
            SetWorkspaceLanguage(rtl.Checked);
            WorkspaceSettings.Write("ThemePalette",theme.Id);WorkspaceSettings.Write("Theme",appearance);
            WorkspaceSettings.Write("History",remember.Checked?"on":"off");if(clear.Checked) WorkspaceSettings.ClearRecent();
            rememberWorkspace=saveTabs.Checked;
            WorkspaceSettings.Write("RememberWorkspace",rememberWorkspace ? "on" : "off");
            if (!rememberWorkspace) {
                restoreEntries=new string[0];
                WorkspaceSettings.WritePaths("WorkspaceTabs",restoreEntries);
            }
            NewHome();
        }
    }

    ComboBox SettingsChoice(string id,string label,object[] choices) {
        var field=new ComboBox {Name=id,AccessibleName=label,DropDownStyle=ComboBoxStyle.DropDownList,Width=330};
        field.Items.AddRange(choices);
        return field;
    }

    void Colorize(Control control) {
        if (control is PictureBox) return;
        var strip=control as ToolStrip;
        if (strip != null) {
            strip.Renderer=tools.Renderer;
            foreach (ToolStripItem item in strip.Items) {
                item.ForeColor=Ink;
                var field=item as ToolStripTextBox;
                if (field != null) field.BackColor=Card;
            }
        }
        var button=control as Button;
        if (button != null) {
            button.FlatStyle=FlatStyle.Flat;
            button.FlatAppearance.BorderColor=AccentInk(Card);
        }
        control.BackColor=button!=null || strip!=null || control is TextBoxBase || control is ComboBox || control is ListBox ? Card : Canvas;
        control.ForeColor=Ink;
        foreach (Control child in control.Controls) Colorize(child);
    }

    Form Dialog(string title) {
        var dialog=new Form { Text=title,Font=Font,StartPosition=FormStartPosition.Manual,
            BackColor=Canvas,ForeColor=Ink,RightToLeft=arabic?RightToLeft.Yes:RightToLeft.No,RightToLeftLayout=arabic,
            MinimizeBox=false,MaximizeBox=false,Size=new Size(460,300),ShowInTaskbar=false,
            AutoScaleMode=AutoScaleMode.Dpi,AutoScaleDimensions=new SizeF(96,96) };
        dialog.Load+=delegate {
            var area=Screen.FromControl(this).WorkingArea;
            int width=Math.Min(dialog.Width,area.Width),height=Math.Min(dialog.Height,area.Height);
            int left=Math.Max(area.Left,Math.Min(area.Right-width,Left+(Width-width)/2));
            int top=Math.Max(area.Top,Math.Min(area.Bottom-height,Top+(Height-height)/2));
            dialog.Bounds=new Rectangle(left,top,width,height);
        };
        return dialog;
    }
    async System.Threading.Tasks.Task FindTool() {
        var items=buttons.Where(x=>x.Value.Available && x.Value.Enabled)
            .Select(x=>new KeyValuePair<string,string>(x.Key,x.Value.Text)).ToList();
        items.Add(new KeyValuePair<string,string>("settings",settingsLink.Text));
        items.Add(new KeyValuePair<string,string>("home",homeLink.Text));
        if(arabicMenu.Available && arabicMenu.Enabled) items.Add(new KeyValuePair<string,string>("arabic","Mo Arabic · "+L("Text tools")));
        if(CanUseWriterTools(Current)) {
            items.Add(new KeyValuePair<string,string>("writerTable",L("Insert table…")));
            items.Add(new KeyValuePair<string,string>("writerComment",L("Add comment…")));
            items.Add(new KeyValuePair<string,string>("writerSpell",L("Check word spelling…")));
            if(WriterPackageFormat(Current)) items.Add(new KeyValuePair<string,string>("writerPicture",L("Insert picture…")));
        }
        if(star.Available) items.Add(new KeyValuePair<string,string>("star",star.Text));
        if(tabs.Pages.Count>0) items.Add(new KeyValuePair<string,string>("findTab",TabLabel("findTab")));
        if(recentlyClosed.Count>0) items.Add(new KeyValuePair<string,string>("reopenTab",TabLabel("reopenTab")));
        string action=FindChoice(findLink.Text,L("Matching commands"),items);
        if(action!=null) await Command(action);
        else await FocusTab(Current);
    }

    string FindChoice(string title,string matches,List<KeyValuePair<string,string>> items,string dialogName="CommandSearch") {
        string action=null;
        using(var box=Dialog(title)) {
            box.Name=dialogName;
            var field=new TextBox { Dock=DockStyle.Top,AccessibleName=title,BackColor=Card,ForeColor=Ink };
            var list=new ListBox {Dock=DockStyle.Fill,BackColor=Card,ForeColor=Ink,AccessibleName=matches,DisplayMember="Value"};
            EventHandler filter=delegate {list.Items.Clear();foreach(var item in items)
                if(item.Value.IndexOf(field.Text,StringComparison.CurrentCultureIgnoreCase)>=0) list.Items.Add(item);
                if(list.Items.Count>0)list.SelectedIndex=0;};
            field.TextChanged+=filter;filter(null,EventArgs.Empty);
            Action choose=delegate {if(list.SelectedItem!=null){action=((KeyValuePair<string,string>)list.SelectedItem).Key;box.Close();}};
            field.KeyDown+=(s,e)=>{if(e.KeyCode==Keys.Down){list.Focus();e.SuppressKeyPress=true;}};
            box.KeyPreview=true;
            box.KeyDown+=(s,e)=>{
                if(e.KeyCode==Keys.Escape) { e.SuppressKeyPress=true;box.Close(); }
                else if(e.KeyCode==Keys.Enter) { e.SuppressKeyPress=true;choose(); }
            };
            list.DoubleClick+=delegate {choose();};box.Controls.Add(list);box.Controls.Add(field);box.Shown+=delegate{field.Focus();};box.ShowDialog(this);
        }
        return action;
    }
}
