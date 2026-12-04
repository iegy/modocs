using System;
using System.Collections.Generic;
using System.Drawing;
using System.Windows.Forms;

internal sealed class DocumentTabButton : ToolStripButton { }

// Keep each embedded HWND under a stable parent while mirroring the separate
// navigation strip. Changing the RTL layout of a native TabControl recreates it.
internal sealed class DocumentHost : Panel
{
    internal readonly List<DocumentTab> Pages = new List<DocumentTab>();
    readonly Panel content = new Panel { Dock = DockStyle.Fill };
    readonly ToolStrip nav = new ToolStrip { Dock=DockStyle.Top,GripStyle=ToolStripGripStyle.Hidden,
        AccessibleRole=AccessibleRole.PageTabList,TabStop=true,AllowDrop=true,CanOverflow=true,
        Padding=new Padding(5,3,5,3) };
    readonly Dictionary<DocumentTab,ToolStripButton> labels = new Dictionary<DocumentTab,ToolStripButton>();
    readonly HashSet<DocumentTab> pinned = new HashSet<DocumentTab>();
    readonly ToolStripButton closeSelected = new ToolStripButton {
        Name="closeActiveDocument", Alignment=ToolStripItemAlignment.Right, Overflow=ToolStripItemOverflow.Never,
        AutoSize=false, AutoToolTip=false
    };
    Color tabSurface = SystemColors.Control;
    Color tabInk = SystemColors.ControlText;
    bool systemContrast = SystemInformation.HighContrast;
    DocumentTab dragTab, draggingPage;
    Point dragOrigin;
    internal event EventHandler SelectionChanged;
    internal event Action<DocumentTab,Point> TabMenuRequested;
    internal event Action<DocumentTab> CloseRequested;
    internal event Action<string[]> FilesDropped;
    internal DocumentTab Selected { get; private set; }
    internal DocumentHost() {
        Dock=DockStyle.Fill;
        nav.Renderer=new WorkspaceStripRenderer();
        Controls.Add(content);Controls.Add(nav);
        nav.Items.Add(closeSelected);
        closeSelected.Click+=delegate { RequestClose(Selected); };
        nav.DragEnter+=CheckDrop;
        nav.DragOver+=CheckDrop;
        nav.DragDrop+=DropTab;
    }
    internal void AddSidePanels(Panel navigation,Panel properties) {
        Controls.Add(navigation);Controls.Add(properties);
    }
    internal void ShowTabStrip(bool visible) { nav.Visible=visible; }
    internal int VerticalTabWidth { get { return nav.Visible && nav.Dock!=DockStyle.Top ? nav.Width : 0; } }
    internal void SetStripRenderer(ToolStripRenderer renderer) { nav.Renderer=renderer; }
    internal void Add(DocumentTab page) {
        Pages.Add(page);page.Dock=DockStyle.Fill;content.Controls.Add(page);
        var button=new DocumentTabButton {
            AccessibleRole=AccessibleRole.PageTab,AutoToolTip=true,Overflow=ToolStripItemOverflow.AsNeeded,
            AutoSize=false, Margin=new Padding(2,2,2,2), TextAlign=ContentAlignment.MiddleLeft
        };
        SetFileIcon(button,page.Extension);
        button.Click+=delegate {SelectPage(page);};
        button.MouseDown+=(sender,e)=>{
            if (e.Button!=MouseButtons.Left) return;
            dragTab=page;dragOrigin=Cursor.Position;
        };
        button.MouseUp+=(sender,e)=>{
            dragTab=null;
            if(e.Button==MouseButtons.Right && TabMenuRequested!=null) TabMenuRequested(page,Cursor.Position);
            if(e.Button==MouseButtons.Middle) RequestClose(page);
        };
        button.MouseMove+=(sender,e)=>{
            if (dragTab!=page || e.Button!=MouseButtons.Left) return;
            var size=SystemInformation.DragSize;
            var threshold=new Rectangle(dragOrigin.X-size.Width/2,dragOrigin.Y-size.Height/2,size.Width,size.Height);
            if(threshold.Contains(Cursor.Position)) return;
            dragTab=null;
            // Keep internal drag identity in the owning host. Native drag data never carries document paths or objects.
            draggingPage=page;
            try { nav.DoDragDrop(String.Empty,DragDropEffects.Move); }
            finally { draggingPage=null; }
        };
        labels.Add(page,button);nav.Items.Insert(Pages.Count-1,button);
        SelectPage(page);
    }
    internal void Remove(DocumentTab page) {
        int index=Pages.IndexOf(page);
        Pages.Remove(page);content.Controls.Remove(page);
        pinned.Remove(page);
        if (labels[page].Image != null) labels[page].Image.Dispose();
        labels[page].Dispose();labels.Remove(page);
        if(Selected==page) SelectPage(Pages.Count==0?null:Pages[Math.Min(index,Pages.Count-1)]);
    }
    internal void SelectPage(DocumentTab page) {
        if(Selected==page) return;
        Selected=page;
        foreach(var pair in labels) {
            pair.Value.Checked=pair.Key==page;
            pair.Key.Visible=pair.Key==page;
        }
        if(page!=null) page.BringToFront();
        if(SelectionChanged!=null) SelectionChanged(this,EventArgs.Empty);
    }

    void RequestClose(DocumentTab page)
    {
        if (page!=null && (!page.Busy || page.Opening) && CloseRequested!=null) CloseRequested(page);
    }

    void SetFileIcon(ToolStripButton button,string extension) {
        WorkspaceIcons.Kind icon;
        Color accent;
        switch (extension) {
            case ".xlsx": case ".xls": case ".ods": icon=WorkspaceIcons.Kind.Sheet; accent=Color.SeaGreen; break;
            case ".pptx": case ".odp": case ".ppt": icon=WorkspaceIcons.Kind.Slide; accent=Color.Sienna; break;
            case ".pdf": icon=WorkspaceIcons.Kind.Pdf; accent=Color.Firebrick; break;
            case ".png": case ".jpg": case ".jpeg": icon=WorkspaceIcons.Kind.Image; accent=Color.Teal; break;
            default: icon=WorkspaceIcons.Kind.Document; accent=Color.RoyalBlue; break;
        }
        WorkspaceIcons.Set(button, icon, systemContrast ? tabInk : WorkspaceTheme.ReadableAccent(accent, tabSurface));
    }

    void CheckDrop(object sender,DragEventArgs e) {
        var page=draggingPage;
        e.Effect=page!=null && labels.ContainsKey(page) ? DragDropEffects.Move :
            e.Data.GetDataPresent(DataFormats.FileDrop) ? DragDropEffects.Copy : DragDropEffects.None;
    }

    void DropTab(object sender,DragEventArgs e) {
        var page=draggingPage;
        if (page==null || !labels.ContainsKey(page)) {
            var files=e.Data.GetData(DataFormats.FileDrop) as string[];
            if(files!=null && FilesDropped!=null) FilesDropped(files);
            return;
        }
        var point=nav.PointToClient(new Point(e.X,e.Y));
        var target=nav.GetItemAt(point);
        foreach(var pair in labels) {
            if(pair.Value!=target || IsPinned(page)!=IsPinned(pair.Key)) continue;
            bool before=nav.Dock==DockStyle.Top ? point.X<target.Bounds.Left+target.Width/2 : point.Y<target.Bounds.Top+target.Height/2;
            if(nav.Dock==DockStyle.Top && nav.RightToLeft==RightToLeft.Yes) before=!before;
            int placement=Pages.IndexOf(pair.Key)+(before ? 0 : 1);
            if(Pages.IndexOf(page)<placement) placement--;
            MovePage(page,placement);
            break;
        }
    }

    internal bool IsPinned(DocumentTab page) { return pinned.Contains(page); }

    internal void TogglePin(DocumentTab page) {
        if (!labels.ContainsKey(page)) return;
        if (pinned.Remove(page)) MovePage(page,pinned.Count);
        else { pinned.Add(page);MovePage(page,pinned.Count-1); }
    }

    void MovePage(DocumentTab page,int destination) {
        int index=Pages.IndexOf(page);
        if (index<0 || destination<0 || destination>=Pages.Count || destination==index ||
            IsPinned(page)!=(destination<pinned.Count)) return;
        Pages.RemoveAt(index);Pages.Insert(destination,page);
        var label=labels[page];
        nav.Items.Remove(label);nav.Items.Insert(destination,label);
    }

    internal void UpdateHeaders(RightToLeft dir, Color surface, Color ink, string title, bool vertical,
        string pinnedLabel,string dirtyLabel,string closeLabel) {
        bool contrast = SystemInformation.HighContrast;
        bool redrawIcons = surface != tabSurface || ink != tabInk || contrast != systemContrast;
        tabSurface=surface; tabInk=ink; systemContrast=contrast;
        nav.RightToLeft=dir;nav.BackColor=surface;nav.ForeColor=ink;nav.AccessibleName=title;
        nav.Dock=vertical ? dir==RightToLeft.Yes ? DockStyle.Right : DockStyle.Left : DockStyle.Top;
        nav.LayoutStyle=vertical ? ToolStripLayoutStyle.VerticalStackWithOverflow : ToolStripLayoutStyle.HorizontalStackWithOverflow;
        nav.AutoSize=!vertical;
        float scale=nav.DeviceDpi/96f;
        int height=(int)Math.Round(32*scale);
        if (vertical) nav.Width=(int)Math.Round(164*scale);
        closeSelected.Size=new Size(height,height);
        closeSelected.Enabled=Selected!=null && (!Selected.Busy || Selected.Opening);
        closeSelected.AccessibleName=closeSelected.ToolTipText=closeLabel;
        if (redrawIcons || closeSelected.Image==null) {
            WorkspaceIcons.Set(closeSelected,WorkspaceIcons.Kind.Close,ink);
            closeSelected.DisplayStyle=ToolStripItemDisplayStyle.Image;
        }
        foreach(var pair in labels) {
            pair.Value.Text=(pinned.Contains(pair.Key) ? "● " : "")+pair.Key.Text;
            pair.Value.ForeColor=ink;
            if (redrawIcons) SetFileIcon(pair.Value,pair.Key.Extension);
            int preferred=TextRenderer.MeasureText(pair.Value.Text,nav.Font).Width+(int)(30*scale);
            int width=vertical ? nav.Width-nav.Padding.Horizontal-pair.Value.Margin.Horizontal :
                Math.Min((int)(218*scale),Math.Max((int)(116*scale),preferred));
            pair.Value.Size=new Size(width,height);
            pair.Value.TextAlign=dir==RightToLeft.Yes ? ContentAlignment.MiddleRight : ContentAlignment.MiddleLeft;
            pair.Value.AccessibleName=(pinned.Contains(pair.Key) ? pinnedLabel+": " : "")+pair.Key.Title+
                (pair.Key.Dirty ? ", "+dirtyLabel : "");
            pair.Value.ToolTipText=pair.Key.FilePath==null ? pair.Key.Title : pair.Key.Title+Environment.NewLine+pair.Key.FilePath;
        }
    }

    protected override void Dispose(bool disposing) {
        if(disposing) {
            foreach(var label in labels.Values) if(label.Image!=null) label.Image.Dispose();
            if(closeSelected.Image!=null) closeSelected.Image.Dispose();
        }
        base.Dispose(disposing);
    }
}
