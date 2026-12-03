using System;
using System.Drawing;
using System.Runtime.InteropServices;
using System.Windows.Forms;

internal sealed partial class Shell
{
    readonly ToolStripDropDownButton viewLink = new ToolStripDropDownButton();
    readonly Panel navigator = new Panel { Dock=DockStyle.Left,Width=170,Padding=new Padding(8) };
    readonly Panel properties = new Panel { Dock=DockStyle.Right,Width=205,Padding=new Padding(8) };
    readonly ListBox navigationList = new ListBox { Dock=DockStyle.Fill,DisplayMember="Text" };
    readonly TextBox propertiesPath = new TextBox { Dock=DockStyle.Top,ReadOnly=true,TabStop=true,RightToLeft=RightToLeft.No };
    readonly Label propertiesName = new Label { Dock=DockStyle.Top,AutoEllipsis=true,Height=30 };
    readonly Label propertiesState = new Label { Dock=DockStyle.Top,AutoEllipsis=true,Height=28 };
    bool compactRibbon, showNavigation, showProperties, distractionFree, fullScreen, updatingNavigator;
    int normalStyle;
    Rectangle normalBounds;
    FormWindowState previousWindowState;

    [DllImport("user32.dll", EntryPoint="GetWindowLongW")]
    static extern int GetWorkspaceWindowStyle(IntPtr window,int request);
    [DllImport("user32.dll", EntryPoint="SetWindowLongW")]
    static extern int SetWorkspaceWindowStyle(IntPtr window,int request,int style);

    void InitWorkspaceView()
    {
        compactRibbon=WorkspaceSettings.Read("CompactRibbon","off")=="on";
        showNavigation=WorkspaceSettings.Read("NavigationPanel","off")=="on";
        showProperties=WorkspaceSettings.Read("PropertiesPanel","off")=="on";
        header.Items.Add(viewLink);
        navigator.AccessibleRole=properties.AccessibleRole=AccessibleRole.Pane;
        navigator.Controls.Add(navigationList);
        properties.Controls.Add(propertiesState);
        properties.Controls.Add(propertiesPath);
        properties.Controls.Add(propertiesName);
        tabs.AddSidePanels(navigator,properties);
        navigationList.SelectedIndexChanged+=delegate {
            var selected=navigationList.SelectedItem as DocumentTab;
            if(!updatingNavigator && selected!=null) tabs.SelectPage(selected);
        };
        viewLink.DropDownOpening+=delegate {
            while(viewLink.DropDownItems.Count!=0) viewLink.DropDownItems[0].Dispose();
            AddViewAction("compactRibbon",L("Compact ribbon","شريط أدوات مضغوط"),compactRibbon);
            AddViewAction("navigationPanel",L("Navigation panel","لوحة التنقل"),showNavigation);
            AddViewAction("propertiesPanel",L("Document properties","خصائص المستند"),showProperties);
            AddViewAction("fullScreen",L("Full screen","ملء الشاشة"),fullScreen,"Ctrl+Alt+Shift+F11");
            AddViewAction("distractionFree",L("Distraction-free editing","تحرير بلا تشتيت"),distractionFree,"Ctrl+Alt+Shift+F12");
        };
    }

    void AddViewAction(string id,string title,bool active,string shortcut="") {
        var item=new ToolStripMenuItem(title) { Name=id,AccessibleName=title,Checked=active,ShortcutKeyDisplayString=shortcut };
        item.Click+=delegate { WorkspaceViewCommand(id); };
        viewLink.DropDownItems.Add(item);
    }

    internal void WorkspaceViewCommand(string id)
    {
        switch(id) {
            case "compactRibbon":compactRibbon=ToggleViewPreference("CompactRibbon",compactRibbon);break;
            case "navigationPanel":showNavigation=ToggleViewPreference("NavigationPanel",showNavigation);break;
            case "propertiesPanel":showProperties=ToggleViewPreference("PropertiesPanel",showProperties);break;
            case "fullScreen":ToggleFullScreen();break;
            case "distractionFree":
                if(Current==null) return;
                homeSelected=false;
                distractionFree=!distractionFree;
                break;
        }
        RefreshUI();
    }

    static bool ToggleViewPreference(string key,bool previous) {
        WorkspaceSettings.Write(key,previous ? "off" : "on");
        return !previous;
    }

    void ToggleFullScreen()
    {
        const int styleIndex=-16;
        const int windowFrame=0x00CF0000;
        const uint frameChanged=0x0020, noActivate=0x0010, noZOrder=0x0004;
        if(!fullScreen) {
            previousWindowState=WindowState;
            normalBounds=previousWindowState==FormWindowState.Maximized ? RestoreBounds : Bounds;
            var monitor=Screen.FromHandle(Handle).Bounds;
            WindowState=FormWindowState.Normal;
            normalStyle=GetWorkspaceWindowStyle(Handle,styleIndex);
            SetWorkspaceWindowStyle(Handle,styleIndex,normalStyle & ~windowFrame);
            SetWindowPos(Handle,IntPtr.Zero,monitor.X,monitor.Y,monitor.Width,monitor.Height,frameChanged | noActivate | noZOrder);
        } else {
            SetWorkspaceWindowStyle(Handle,styleIndex,normalStyle);
            SetWindowPos(Handle,IntPtr.Zero,normalBounds.X,normalBounds.Y,normalBounds.Width,normalBounds.Height,frameChanged | noActivate | noZOrder);
            WindowState=previousWindowState;
        }
        fullScreen=!fullScreen;
    }

    void RefreshWorkspaceView(bool showHome)
    {
        viewLink.Text=viewLink.AccessibleName=L("View","عرض");
        bool showChrome=!distractionFree || showHome;
        header.Visible=tools.Visible=status.Visible=showChrome;
        tabs.ShowTabStrip(showChrome);
        tools.Padding=compactRibbon ? new Padding(4,1,4,1) : new Padding(8,4,8,4);
        foreach(ToolStripItem item in tools.Items)
            if(item is ToolStripButton && item.Image!=null) item.DisplayStyle=compactRibbon ? ToolStripItemDisplayStyle.Image : ToolStripItemDisplayStyle.ImageAndText;
        navigator.Visible=showChrome && !showHome && showNavigation;
        properties.Visible=showChrome && !showHome && showProperties;
        navigator.Dock=arabic ? DockStyle.Right : DockStyle.Left;
        properties.Dock=arabic ? DockStyle.Left : DockStyle.Right;
        navigator.RightToLeft=properties.RightToLeft=arabic ? RightToLeft.Yes : RightToLeft.No;
        navigationList.AccessibleName=navigator.AccessibleName=L("Open document navigation","التنقل في المستندات المفتوحة");
        properties.AccessibleName=L("Document properties","خصائص المستند");
        propertiesPath.AccessibleName=L("Document path","مسار المستند");
        if(navigator.Visible) UpdateNavigator();
        var tab=Current;
        if(properties.Visible && tab!=null) {
            propertiesName.Text=tab.Title;
            propertiesPath.Text=tab.FilePath??L("Unsaved document","مستند غير محفوظ");
            propertiesState.Text=tab.Extension.TrimStart('.').ToUpperInvariant()+" · "+(tab.Dirty ? L("Unsaved changes","تعديلات غير محفوظة") :
                tab.ReadOnly ? L("View only","للعرض فقط") : L("Editable","قابل للتحرير"));
        }
        foreach(var panel in new[]{navigator,properties}) if(panel.Visible) Colorize(panel);
    }

    void UpdateNavigator()
    {
        updatingNavigator=true;
        navigationList.BeginUpdate();
        try {
            navigationList.Items.Clear();
            foreach(var tab in tabs.Pages) navigationList.Items.Add(tab);
            navigationList.SelectedItem=Current;
        } finally { navigationList.EndUpdate();updatingNavigator=false; }
    }
}
