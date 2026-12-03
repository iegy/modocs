using System;
using System.Drawing;
using System.Threading.Tasks;
using System.Windows.Forms;

internal sealed partial class Shell
{
    internal readonly ToolStripDropDownButton arabicMenu = new ToolStripDropDownButton("Mo Arabic");
    static readonly string[][] ArabicGroups = {
        new[]{"َ|Fatha|فتحة","ُ|Damma|ضمة","ِ|Kasra|كسرة","ْ|Sukun|سكون","ّ|Shadda|شدة",
            "ً|Fathatan|تنوين فتح","ٌ|Dammatan|تنوين ضم","ٍ|Kasratan|تنوين كسر","ٰ|Dagger alif|ألف خنجرية"},
        new[]{"أ|Alif with hamza above|ألف بهمزة فوق","إ|Alif with hamza below|ألف بهمزة تحت","آ|Alif madda|ألف ممدودة",
            "ؤ|Waw with hamza|واو بهمزة","ئ|Ya with hamza|ياء بهمزة","ء|Hamza|همزة","ٱ|Alif wasla|ألف وصل","ى|Alif maqsura|ألف مقصورة","ة|Ta marbuta|تاء مربوطة"},
        new[]{"،|Comma|فاصلة","؛|Semicolon|فاصلة منقوطة","؟|Question mark|علامة استفهام","«|Opening quotation|علامة اقتباس","»|Closing quotation|علامة اقتباس",
            "٪|Percent|نسبة مئوية","٫|Decimal separator|فاصل عشري","٬|Thousands separator|فاصل الآلاف"}
    };
    void InitArabic() {
        tools.Items.Insert(tools.Items.IndexOf(star),arabicMenu);
        arabicMenu.DropDownOpening+=delegate {BuildArabicMenu();};
    }
    void BuildArabicMenu() {
        while(arabicMenu.DropDownItems.Count>0) arabicMenu.DropDownItems[0].Dispose();
        for(int i=0;i<ArabicGroups.Length;i++) {
            var group=new ToolStripMenuItem(new[]{L("Diacritics","التشكيل"),L("Letters","الحروف"),L("Punctuation","الترقيم")}[i]);
            foreach(string entry in ArabicGroups[i]) {
                string[] parts=entry.Split('|');string value=parts[0];
                string name=L(parts[1],parts[2]);
                var item=new ToolStripMenuItem((i==0?"◌":"")+value+"     "+name) {Name="insert-"+value,AccessibleName=name};
                item.Click+=async delegate {await ArabicEdit("insert",value);};
                group.DropDownItems.Add(item);
            }
            arabicMenu.DropDownItems.Add(group);
        }
        foreach(string action in new[]{"clear","undo","redo"}) {
            string id=action;
            string label=id=="clear"?L("Remove selected diacritics…","إزالة تشكيل التحديد…"):id=="undo"?L("Undo","تراجع"):L("Redo","إعادة");
            var item=new ToolStripMenuItem(label) {Name=id,AccessibleName=label};
            item.Click+=async delegate {await ArabicEdit(id,null);};
            arabicMenu.DropDownItems.Add(item);
        }
    }
    internal async Task<bool> ArabicEdit(string action,string character) {
        var tab=Current;
        if(tab==null || tab.Busy || tab.ReadOnly || tab.Editor == null || tab.Editor.IsDisconnected) return false;
        bool success=await RunArabicEdit(tab,action,character);
        await FocusTab(tab);
        return success;
    }
    async Task<bool> RunArabicEdit(DocumentTab tab,string action,string character) {
        tab.Busy=true; RefreshUI();
        string feedback=null;
        try {
            var result=await tab.Editor.Call(new {cmd="arabic",tab=tab.Id,action=action=="clear"?"preview":action,character});
            if(action=="clear" && (string)result["state"]=="ok") {
                using(var preview=Dialog(L("Remove diacritics","إزالة التشكيل"))) {
                    preview.Name="ArabicPreview";
                    var layout=new TableLayoutPanel {Dock=DockStyle.Fill,Padding=new Padding(14),ColumnCount=1,RowCount=3};
                    layout.RowStyles.Add(new RowStyle(SizeType.AutoSize));layout.RowStyles.Add(new RowStyle(SizeType.Percent,100));
                    layout.RowStyles.Add(new RowStyle(SizeType.AutoSize));
                    var label=new Label {AutoSize=true,Text=String.Format(L("Remove {0} diacritics from the selection?","هل تريد إزالة {0} من علامات التشكيل من التحديد؟"),result["count"])};
                    var sample=new TextBox {ReadOnly=true,Multiline=true,Dock=DockStyle.Fill,Text=(string)result["sample"],
                        AccessibleName=L("Selection after removal","التحديد بعد إزالة التشكيل")};
                    var actions=new FlowLayoutPanel {AutoSize=true,Dock=DockStyle.Fill};
                    var apply=HomeButton(L("Remove","إزالة"),false); apply.Name="confirm";apply.DialogResult=DialogResult.OK;
                    var cancel=HomeButton(L("Cancel","إلغاء"),false);cancel.Name="cancel";cancel.DialogResult=DialogResult.Cancel;
                    actions.Controls.AddRange(new Control[]{cancel,apply});
                    layout.Controls.Add(label);layout.Controls.Add(sample);layout.Controls.Add(actions);preview.Controls.Add(layout);
                    preview.AcceptButton=preview.CancelButton=cancel;
                    if(preview.ShowDialog(this)!=DialogResult.OK) return false;
                }
                result=await tab.Editor.Call(new {cmd="arabic",tab=tab.Id,action="clear"});
            }
            switch((string)result["state"]) {
                case "ok": return true;
                case "empty": feedback=action=="clear"?L("Select text containing diacritics.","حدّد نصًا يحتوي على تشكيل."):L("No edit available.","لا يوجد تعديل متاح.");break;
                case "limit": feedback=L("Select a shorter passage.","حدّد مقطعًا أقصر.");break;
                case "changed": feedback=L("Selection changed. Select the passage again.","تغيّر التحديد. حدّد المقطع من جديد.");break;
                default: feedback=L("Place the caret in editable text.","ضع المؤشر داخل نص قابل للتحرير.");break;
            }
            return false;
        } catch(Exception ex) {Error(ex);feedback=message.Text;return false;}
        finally {tab.Busy=false;RefreshUI();if(feedback!=null) message.Text=feedback;}
    }
}
