using System;
using System.Drawing;
using System.Threading.Tasks;
using System.Windows.Forms;

internal sealed partial class Shell
{
    static bool WriterFormat(string extension) {
        return extension==".docx" || extension==".odt" || extension==".rtf" || extension==".doc";
    }

    static bool WriterDocument(DocumentTab tab) { return tab!=null && WriterFormat(tab.Extension); }

    bool CanUseWriterTools(DocumentTab tab) {
        return !homeSelected && WriterDocument(tab) && !tab.ReadOnly && !tab.Busy &&
            tab.Editor!=null && !tab.Editor.IsDisconnected;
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
