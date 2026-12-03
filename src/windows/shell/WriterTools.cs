using System;
using System.Drawing;
using System.Threading.Tasks;
using System.Windows.Forms;

internal sealed partial class Shell
{
    readonly ToolStripDropDownButton writerInsert=new ToolStripDropDownButton();
    readonly ToolStripDropDownButton writerPage=new ToolStripDropDownButton();

    static bool WriterFormat(string extension) {
        return extension==".docx" || extension==".odt" || extension==".rtf" || extension==".doc";
    }

    static bool WriterDocument(DocumentTab tab) { return tab!=null && WriterFormat(tab.Extension); }

    static bool SupportsWriterTracking(DocumentTab tab) {
        return tab!=null && (tab.Extension==".odt" || tab.Extension==".docx");
    }

    bool CanUseWriterTools(DocumentTab tab) {
        return !homeSelected && WriterDocument(tab) && !tab.ReadOnly && !tab.Busy &&
            tab.Editor!=null && !tab.Editor.IsDisconnected;
    }

    void InitWriterTools() {
        tools.Items.Insert(tools.Items.IndexOf(buttons["writerSearch"]),writerInsert);
        tools.Items.Insert(tools.Items.IndexOf(buttons["writerSearch"]),writerPage);
        writerInsert.DropDown.Renderer=workspaceRenderer;
        writerPage.DropDown.Renderer=workspaceRenderer;
        writerInsert.DropDownOpening+=delegate {
            while(writerInsert.DropDownItems.Count>0) writerInsert.DropDownItems[0].Dispose();
            var table=new ToolStripMenuItem(L("Insert table…")) {Name="writerTable"};
            var comment=new ToolStripMenuItem(L("Add comment…")) {Name="writerComment"};
            table.Click+=async delegate {await Command("writerTable");};
            comment.Click+=async delegate {await Command("writerComment");};
            writerInsert.DropDownItems.AddRange(new ToolStripItem[]{table,comment});
        };
        writerPage.DropDownOpening+=delegate {
            while(writerPage.DropDownItems.Count>0) writerPage.DropDownItems[0].Dispose();
            foreach(var entry in new[] {new[]{"portrait","Portrait"},new[]{"landscape","Landscape"},
                new[]{"header","Edit header"},new[]{"footer","Edit footer"}}) {
                string mode=entry[0];
                var item=new ToolStripMenuItem(L(entry[1])) {Name=mode};
                item.Click+=async delegate {await SetWriterPage(Current,mode,item.Text);};
                writerPage.DropDownItems.Add(item);
            }
        };
    }

    void RefreshWriterTools(DocumentTab tab,bool showHome) {
        writerPage.Visible=writerInsert.Visible=buttons["writerSearch"].Visible=!showHome && WriterDocument(tab);
        writerPage.Enabled=writerInsert.Enabled=buttons["writerSearch"].Enabled=CanUseWriterTools(tab);
        writerInsert.Text=writerInsert.AccessibleName=L("Insert");
        writerInsert.DropDown.RightToLeft=arabic ? RightToLeft.Yes : RightToLeft.No;
        writerPage.Text=writerPage.AccessibleName=L("Page layout");
        writerPage.DropDown.RightToLeft=writerInsert.DropDown.RightToLeft;
        var tracking=buttons["writerTrack"];
        tracking.Text=tracking.AccessibleName=L("Track changes");
        tracking.Visible=!showHome && SupportsWriterTracking(tab);
        tracking.Enabled=SupportsWriterTracking(tab) && CanUseWriterTools(tab);
        tracking.Checked=tab!=null && tab.TrackingChanges;
        tracking.ToolTipText=tracking.Text+" (Ctrl+Shift+E)";
    }

    async Task SetWriterPage(DocumentTab tab,string mode,string label) {
        if(!CanUseWriterTools(tab)) return;
        LastError=null;
        await RunWriterInsert(tab,new {cmd="writer_page",tab=tab.Id,mode,undo_label=label});
        await FocusTab(tab);
    }

    async Task TrackWriterChanges(DocumentTab tab) {
        if(!SupportsWriterTracking(tab) || !CanUseWriterTools(tab)) return;
        tab.Busy=true;
        RefreshUI();
        try {
            var result=await tab.Editor.Call(new {cmd="writer_track",tab=tab.Id,enabled=!tab.TrackingChanges});
            tab.TrackingChanges=(bool)result["enabled"];
        } catch(Exception ex) {Error(ex);}
        finally {tab.Busy=false;RefreshUI();ShowLastError();}
        await FocusTab(tab);
    }

    async Task InsertWriterTable(DocumentTab tab) {
        if(!CanUseWriterTools(tab)) return;
        using(var dialog=Dialog(L("Insert table…"))) {
            dialog.Name="WriterTable";
            var rows=new NumericUpDown {Name="rows",Minimum=1,Maximum=100,Value=2,AccessibleName=L("Rows")};
            var columns=new NumericUpDown {Name="columns",Minimum=1,Maximum=20,Value=2,AccessibleName=L("Columns")};
            var insert=HomeButton(L("Insert"),false);
            insert.Name="confirm";
            SetWriterPrompt(dialog,insert,new Control[]{new Label {Text=rows.AccessibleName,AutoSize=true},rows,
                new Label {Text=columns.AccessibleName,AutoSize=true},columns});
            if(dialog.ShowDialog(this)==DialogResult.OK)
                await RunWriterInsert(tab,new {cmd="writer_insert",tab=tab.Id,kind="table",rows=(int)rows.Value,
                    columns=(int)columns.Value,undo_label=L("Insert table…")});
        }
        await FocusTab(tab);
    }

    async Task AddWriterComment(DocumentTab tab) {
        if(!CanUseWriterTools(tab)) return;
        using(var dialog=Dialog(L("Add comment…"))) {
            dialog.Name="WriterComment";
            var field=new TextBox {Name="comment",Width=310,Height=78,Multiline=true,MaxLength=2048,
                AccessibleName=L("Comment text")};
            var add=HomeButton(L("Add comment…"),false);
            add.Name="confirm";
            add.Enabled=false;
            field.TextChanged+=delegate {add.Enabled=!String.IsNullOrWhiteSpace(field.Text);};
            SetWriterPrompt(dialog,add,new Control[]{new Label {Text=field.AccessibleName,AutoSize=true},field});
            if(dialog.ShowDialog(this)==DialogResult.OK)
                await RunWriterInsert(tab,new {cmd="writer_insert",tab=tab.Id,kind="comment",value=field.Text,
                    undo_label=L("Add comment…")});
        }
        await FocusTab(tab);
    }

    void SetWriterPrompt(Form dialog,Button confirm,Control[] fields) {
        var layout=new FlowLayoutPanel {Dock=DockStyle.Fill,FlowDirection=FlowDirection.TopDown,
            Padding=new Padding(14),WrapContents=false,AutoScroll=true};
        layout.Controls.AddRange(fields);
        var cancel=HomeButton(L("Cancel"),false);
        cancel.DialogResult=DialogResult.Cancel;
        confirm.DialogResult=DialogResult.OK;
        var actions=new FlowLayoutPanel {AutoSize=true};
        actions.Controls.AddRange(new Control[]{confirm,cancel});
        layout.Controls.Add(actions);
        dialog.Controls.Add(layout);
        dialog.AcceptButton=confirm;
        dialog.CancelButton=cancel;
        Colorize(dialog);
    }

    async Task RunWriterInsert(DocumentTab tab,object request) {
        if(!CanUseWriterTools(tab)) return;
        tab.Busy=true;
        RefreshUI();
        try {await tab.Editor.Call(request);}
        catch(Exception ex) {Error(ex);}
        finally {tab.Busy=false;RefreshUI();ShowLastError();}
    }

    async Task FindAndReplace(DocumentTab tab) {
        if(!CanUseWriterTools(tab)) return;
        using(var dialog=Dialog(L("Find and replace…"))) {
            dialog.Name="WriterSearch";
            var layout=new TableLayoutPanel {Dock=DockStyle.Fill,Padding=new Padding(14),ColumnCount=1,AutoScroll=true};
            layout.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100));
            var query=new TextBox {Name="query",Dock=DockStyle.Top,MaxLength=512,AccessibleName=L("Find text")};
            var replacement=new TextBox {Name="replacement",Dock=DockStyle.Top,MaxLength=1024,AccessibleName=L("Replace with")};
            var matchCase=new CheckBox {Name="matchCase",AutoSize=true,Text=L("Match case")};
            var feedback=new Label {Name="feedback",AutoSize=true,MinimumSize=new Size(0,22),AccessibleRole=AccessibleRole.StatusBar};
            var find=HomeButton(L("Find next"),false);
            find.Name="find";
            var replace=HomeButton(L("Replace selection"),false);
            replace.Name="replace";
            var close=HomeButton(L("Close"),false);
            close.Name="close";
            close.DialogResult=DialogResult.Cancel;
            dialog.AcceptButton=find;
            dialog.CancelButton=close;
            var actions=new FlowLayoutPanel {Dock=DockStyle.Top,AutoSize=true};
            actions.Controls.AddRange(new Control[]{find,replace,close});
            layout.Controls.AddRange(new Control[]{new Label {Text=query.AccessibleName,AutoSize=true},query,
                new Label {Text=replacement.AccessibleName,AutoSize=true},replacement,matchCase,actions,feedback});
            dialog.Controls.Add(layout);
            Colorize(dialog);

            bool busy=false,match=false;
            Action update=delegate {
                find.Enabled=!busy && query.TextLength>0;
                replace.Enabled=find.Enabled && match;
                query.Enabled=replacement.Enabled=matchCase.Enabled=close.Enabled=!busy;
            };
            Func<bool,Task> execute=async replacing=> {
                if(busy || !CanUseWriterTools(tab) || query.TextLength==0) return;
                busy=tab.Busy=true;
                update();
                try {
                    var result=await tab.Editor.Call(new {cmd="writer_search",tab=tab.Id,query=query.Text,
                        replacement=replacing ? replacement.Text : null,match_case=matchCase.Checked,undo_label=replace.Text});
                    string state=(string)result["state"];
                    match=state=="found";
                    feedback.Text=match ? L("Match selected.") : state=="replaced" ? L("Selection replaced.") :
                        state=="changed" ? L("Selection changed. Find the text again.") : L("Text not found.");
                } catch(Exception ex) {
                    match=false;
                    Error(ex);
                    feedback.Text=message.Text;
                } finally {
                    busy=tab.Busy=false;
                    update();
                    RefreshUI();
                }
            };
            query.TextChanged+=delegate {match=false;feedback.Text="";update();};
            matchCase.CheckedChanged+=delegate {match=false;feedback.Text="";update();};
            find.Click+=async delegate {await execute(false);};
            replace.Click+=async delegate {await execute(true);};
            dialog.FormClosing+=delegate(object sender,FormClosingEventArgs e) {if(busy) e.Cancel=true;};
            dialog.ActiveControl=query;
            update();
            dialog.ShowDialog(this);
        }
        await FocusTab(tab);
    }
}
