using System;
using System.Collections.Generic;
using System.Drawing;
using System.Windows.Forms;

// Keep each embedded HWND under a stable parent while mirroring the separate
// navigation strip. Changing the RTL layout of a native TabControl recreates it.
internal sealed class DocumentHost : Panel
{
    internal readonly List<DocumentTab> Pages = new List<DocumentTab>();
    readonly Panel content = new Panel { Dock = DockStyle.Fill };
    readonly ToolStrip nav = new ToolStrip { Dock=DockStyle.Top,GripStyle=ToolStripGripStyle.Hidden,
        AccessibleRole=AccessibleRole.PageTabList,TabStop=true };
    readonly Dictionary<DocumentTab,ToolStripButton> labels = new Dictionary<DocumentTab,ToolStripButton>();
    internal event EventHandler SelectionChanged;
    internal DocumentTab Selected { get; private set; }
    internal DocumentHost() {
        Dock=DockStyle.Fill;
        nav.Renderer=new WorkspaceStripRenderer();
        Controls.Add(content);Controls.Add(nav);
    }
    internal void Add(DocumentTab page) {
        Pages.Add(page);page.Dock=DockStyle.Fill;content.Controls.Add(page);
        var button=new ToolStripButton {AccessibleRole=AccessibleRole.PageTab,AutoToolTip=false};
        button.Click+=delegate {SelectPage(page);};
        labels.Add(page,button);nav.Items.Add(button);
        SelectPage(page);
    }
    internal void Remove(DocumentTab page) {
        int index=Pages.IndexOf(page);
        Pages.Remove(page);content.Controls.Remove(page);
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
    internal void UpdateHeaders(RightToLeft dir, Color surface, Color ink, string title) {
        nav.RightToLeft=dir;nav.BackColor=surface;nav.ForeColor=ink;nav.AccessibleName=title;
        foreach(var pair in labels) {
            pair.Value.Text=pair.Key.Text;
            pair.Value.AccessibleName=pair.Key.Text;
            pair.Value.ToolTipText=pair.Key.FilePath??pair.Key.Title;
        }
    }
}
