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

internal sealed partial class Shell
{
    readonly Panel home = new Panel { Dock = DockStyle.Fill, AutoScroll = true, Padding = new Padding(28,18,28,18) };
    readonly ToolStrip header = new ToolStrip { GripStyle = ToolStripGripStyle.Hidden, Padding = new Padding(10,6,10,6) };
    readonly ToolStripLabel wordmark = new ToolStripLabel("MoDocs");
    readonly ToolStripLabel section = new ToolStripLabel();
    readonly ToolStripButton homeLink = new ToolStripButton(), findLink = new ToolStripButton(), settingsLink = new ToolStripButton();
    readonly ToolStripButton star = new ToolStripButton();
    bool dark, homeSelected, homeDirty = true;
    Color Canvas { get { return dark ? Color.FromArgb(26,32,47) : Color.FromArgb(243,246,251); } }
    Color Card { get { return dark ? Color.FromArgb(40,49,67) : Color.White; } }
    Color Ink { get { return dark ? Color.WhiteSmoke : Color.FromArgb(24,38,72); } }
    static readonly Color BrandBlue = Color.FromArgb(35,60,156);
    static readonly Color Navy = Color.FromArgb(18,30,80);

    void InitWorkspace()
    {
        arabic = WorkspaceSettings.Read("Language", arabic ? "ar" : "en") == "ar";
        dark = WorkspaceSettings.Read("Theme","light") == "dark";
        wordmark.Font = new Font("Segoe UI", 15, FontStyle.Bold);
        wordmark.Image = Icon.ToBitmap(); wordmark.Margin = new Padding(5,0,18,0);
        section.Margin = new Padding(6,0,12,0);
        header.Items.AddRange(new ToolStripItem[] { wordmark, homeLink, findLink, settingsLink });
        header.RenderMode = tools.RenderMode = ToolStripRenderMode.System;
        tools.Items.Insert(0,section);
        tools.Items.Insert(tools.Items.IndexOf(buttons["language"]),star);
        Bind(homeLink,"home"); Bind(findLink,"search"); Bind(settingsLink,"settings"); Bind(star,"star");
        var icons = new Dictionary<string,string> {{"new","\uE710"},{"open","\uE8E5"},{"save","\uE74E"},
            {"close","\uE711"},{"export","\uE72D"},{"language","\uE774"}};
        foreach (var pair in icons) SetGlyph(buttons[pair.Key],pair.Value,BrandBlue);
        SetGlyph(homeLink,"\uE80F",Color.White); SetGlyph(findLink,"\uE721",Color.White);
        SetGlyph(settingsLink,"\uE713",Color.White); SetGlyph(star,"\uE734",BrandBlue);
        InitArabic();
        header.AccessibleRole = tools.AccessibleRole = AccessibleRole.ToolBar;
        home.AccessibleRole = AccessibleRole.Pane;
    }

    static void SetGlyph(ToolStripButton button, string glyph, Color color) {
        var image = new Bitmap(20,20);
        using (var g=Graphics.FromImage(image))
        using (var font=new Font("Segoe MDL2 Assets",11))
        using (var brush=new SolidBrush(color))
            g.DrawString(glyph,font,brush,0,0);
        button.Image=image; button.DisplayStyle=ToolStripItemDisplayStyle.ImageAndText;
    }
    void Bind(ToolStripButton button, string action) {
        button.Click += async delegate { await Command(action); };
    }
    void RefreshWorkspace()
    {
        bool showHome = tabs.TabCount == 0 || homeSelected;
        home.Visible = showHome; tabs.Visible = !showHome;
        var dir = arabic ? RightToLeft.Yes : RightToLeft.No;
        header.RightToLeft = home.RightToLeft = dir;
        header.BackColor=Navy; header.ForeColor=Color.White;
        home.BackColor=BackColor=Canvas; tools.BackColor=status.BackColor=Card;
        tools.ForeColor=status.ForeColor=Ink;
        tabs.AccessibleName=L("Open documents","المستندات المفتوحة");
        header.AccessibleName=L("Workspace navigation","التنقل في مساحة العمل");
        home.AccessibleName=homeLink.Text=L("Home","الرئيسية");
        findLink.Text=L("Find a tool","بحث عن أداة");
        findLink.ToolTipText=findLink.Text+" (Ctrl+K)";
        settingsLink.Text=L("Settings","الإعدادات");
        foreach (ToolStripItem item in header.Items) item.ForeColor=Color.White;
        var tab=Current;
        section.Text=showHome ? L("Workspace","مساحة العمل") : tab == null ? "" : tab.Extension.Substring(1).ToUpperInvariant();
        section.ForeColor=dark ? Color.LightSkyBlue : BrandBlue;
        tools.AccessibleName=L("Contextual ribbon","شريط الأدوات السياقي");
        foreach (string id in new[]{"save","close"}) buttons[id].Visible=!showHome;
        arabicMenu.Visible=!showHome && tab!=null && !tab.ReadOnly;
        arabicMenu.Enabled=tab!=null && !tab.Busy && !bridge.IsDisconnected;
        arabicMenu.AccessibleName=L("Mo Arabic text tools","أدوات Mo Arabic للنص");
        star.Visible=!showHome && tab!=null && tab.FilePath!=null;
        if (star.Visible) {
            star.Checked = WorkspaceSettings.Paths("Favorites").Contains(tab.FilePath,StringComparer.OrdinalIgnoreCase);
            star.Text=star.Checked ? L("Unfavorite","إزالة من المفضلة") : L("Favorite","إضافة للمفضلة");
        }
        if (showHome && homeDirty) { BuildHome(); homeDirty=false; }
    }
    void NewHome() { homeDirty=true; RefreshUI(); }
    void BuildHome()
    {
        home.SuspendLayout();
        while (home.Controls.Count > 0) home.Controls[0].Dispose();
        var stack=new TableLayoutPanel { Dock=DockStyle.Top, AutoSize=true, ColumnCount=1, GrowStyle=TableLayoutPanelGrowStyle.AddRows };
        stack.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100));
        home.Controls.Add(stack);
        AddHeading(stack,L("Document workspace","مساحة المستندات"),21);
        AddHeading(stack,L("Start from a template","إنشاء من قالب"),12);
        var cards=new FlowLayoutPanel { AutoSize=true,Dock=DockStyle.Fill,WrapContents=true };
        stack.Controls.Add(cards);
        foreach (string key in new[]{"blank","minutes","budget","slides"}) {
            string template=key;
            var card=HomeButton(TemplateLabel(key),true);
            card.Click+=async delegate { await OpenDocument(null,template); };
            cards.Controls.Add(card);
        }
        AddHeading(stack,L("Favorites","المفضلة"),13);
        AddFiles(stack,"Favorites",L("Star an open document to keep it here.","أضف المستند المفتوح إلى المفضلة ليظهر هنا."));
        AddHeading(stack,L("Recent files","الملفات الأخيرة"),13);
        AddFiles(stack,"Recent",L("Files you open will appear here.","ستظهر هنا الملفات التي تفتحها."));
        if (tabs.TabCount>0) {
            var back=HomeButton(L("Return to document","العودة إلى المستند"),false);
            back.Click+=async delegate { homeSelected=false; RefreshUI(); await FocusTab(Current); };
            stack.Controls.Add(back);
        }
        home.ResumeLayout(true);
    }
    string TemplateLabel(string key) {
        switch(key) {
            case "minutes": return L("Meeting notes","محضر اجتماع");
            case "budget": return L("Expense sheet","جدول المصروفات");
            case "slides": return L("Title slide","شريحة عنوان");
            default: return L("Blank document","مستند فارغ");
        }
    }
    void AddHeading(TableLayoutPanel panel,string text,float size) {
        var label=new Label {Text=text,ForeColor=Ink,AutoSize=true,Margin=new Padding(4,12,4,7),Font=new Font("Segoe UI",size,FontStyle.Bold)};
        panel.Controls.Add(label);
    }
    Button HomeButton(string text,bool tile) {
        var button=new Button {Text=text,AccessibleName=text,AutoSize=true,FlatStyle=FlatStyle.Flat,BackColor=Card,ForeColor=Ink,
            AutoSizeMode=AutoSizeMode.GrowAndShrink,Padding=new Padding(12,tile?14:5,12,tile?14:5),Margin=new Padding(3)};
        button.FlatAppearance.BorderColor=dark ? Color.SlateGray : Color.LightSteelBlue;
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
        using(var box=Dialog(L("Settings","الإعدادات"))) {
            var layout=new FlowLayoutPanel {Dock=DockStyle.Fill, FlowDirection=FlowDirection.TopDown,Padding=new Padding(14),WrapContents=false};
            var night=new CheckBox {Text=L("Dark workspace","مساحة عمل داكنة"),Checked=dark,AutoSize=true};
            var rtl=new CheckBox {Text="العربية",Checked=arabic,AutoSize=true};
            var remember=new CheckBox {Text=L("Remember recent paths on this PC","تذكر مسارات الملفات الأخيرة على هذا الجهاز"),Checked=WorkspaceSettings.Read("History","on")=="on",AutoSize=true};
            var clear=new CheckBox {Text=L("Clear recent paths on save","مسح قائمة الملفات الأخيرة عند الحفظ"),AutoSize=true};
            var ok=HomeButton(L("Apply","تطبيق"),false); ok.DialogResult=DialogResult.OK;
            layout.Controls.AddRange(new Control[]{night,rtl,remember,clear,ok});box.Controls.Add(layout);box.AcceptButton=ok;
            if(box.ShowDialog(this)!=DialogResult.OK) return;
            dark=night.Checked;arabic=rtl.Checked;
            WorkspaceSettings.Write("Theme",dark?"dark":"light");WorkspaceSettings.Write("Language",arabic?"ar":"en");
            WorkspaceSettings.Write("History",remember.Checked?"on":"off");if(clear.Checked) WorkspaceSettings.ClearRecent();
            NewHome();
        }
    }
    Form Dialog(string title) { return new Form { Text=title,Font=Font,StartPosition=FormStartPosition.CenterParent,
        BackColor=Canvas,ForeColor=Ink,RightToLeft=arabic?RightToLeft.Yes:RightToLeft.No, RightToLeftLayout=arabic,
        MinimizeBox=false,MaximizeBox=false,Size=new Size(460,300),ShowInTaskbar=false }; }
    async System.Threading.Tasks.Task FindTool() {
        string action=null;
        using(var box=Dialog(findLink.Text)) {
            var field=new TextBox { Dock=DockStyle.Top,AccessibleName=findLink.Text };
            var list=new ListBox {Dock=DockStyle.Fill,AccessibleName=L("Matching commands","الأوامر المطابقة"),DisplayMember="Value"};
            var items=buttons.Where(x=>x.Value.Available && x.Value.Enabled)
                .Select(x=>new KeyValuePair<string,string>(x.Key,x.Value.Text)).ToList();
            items.Add(new KeyValuePair<string,string>("settings",settingsLink.Text));
            EventHandler filter=delegate {list.Items.Clear();foreach(var item in items)
                if(item.Value.IndexOf(field.Text,StringComparison.CurrentCultureIgnoreCase)>=0) list.Items.Add(item);
                if(list.Items.Count>0)list.SelectedIndex=0;};
            field.TextChanged+=filter;filter(null,EventArgs.Empty);
            Action choose=delegate {if(list.SelectedItem!=null){action=((KeyValuePair<string,string>)list.SelectedItem).Key;box.Close();}};
            field.KeyDown+=(s,e)=>{if(e.KeyCode==Keys.Down){list.Focus();e.SuppressKeyPress=true;}};
            box.KeyPreview=true; box.KeyDown+=(s,e)=>{if(e.KeyCode==Keys.Enter){choose();e.SuppressKeyPress=true;}};
            list.DoubleClick+=delegate {choose();};box.Controls.Add(list);box.Controls.Add(field);box.Shown+=delegate{field.Focus();};box.ShowDialog(this);
        }
        if(action!=null)await Command(action);
    }
}
