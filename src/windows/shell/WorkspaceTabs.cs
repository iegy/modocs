using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using System.Windows.Forms;

internal sealed partial class Shell
{
    readonly ToolStripDropDownButton tabsLink = new ToolStripDropDownButton();
    readonly ContextMenuStrip tabContext = new ContextMenuStrip();
    readonly List<string> recentlyClosed = new List<string>();
    bool verticalTabs, reopening, bulkClosing, restoringWorkspace, rememberWorkspace;
    string[] restoreEntries = new string[0];

    // Keep the searchable labels, menus, and shortcuts on the same bilingual entries.
    static readonly Dictionary<string,string[]> TabLabels = new Dictionary<string,string[]> {
        { "tabs", new[] { "Tabs", "التبويبات" } },
        { "findTab", new[] { "Search open tabs", "بحث في التبويبات المفتوحة" } },
        { "reopenTab", new[] { "Reopen closed tab", "إعادة فتح التبويب المغلق" } },
        { "restoreTabs", new[] { "Restore last workspace", "استعادة مساحة العمل السابقة" } },
        { "pinTab", new[] { "Pin tab", "تثبيت التبويب" } },
        { "unpinTab", new[] { "Unpin tab", "إلغاء تثبيت التبويب" } },
        { "pinned", new[] { "Pinned", "مثبّت" } },
        { "closeTab", new[] { "Close tab", "إغلاق التبويب" } },
        { "closeOthers", new[] { "Close other tabs", "إغلاق التبويبات الأخرى" } },
        { "closeAll", new[] { "Close all tabs", "إغلاق كل التبويبات" } },
        { "vertical", new[] { "Vertical tabs", "تبويبات عمودية" } },
        { "horizontal", new[] { "Horizontal tabs", "تبويبات أفقية" } },
        { "matchingTabs", new[] { "Matching tabs", "التبويبات المطابقة" } }
    };

    string TabLabel(string key) { return TabLabels[key][arabic ? 1 : 0]; }

    void InitTabs()
    {
        verticalTabs=WorkspaceSettings.Read("TabLayout","horizontal")=="vertical";
        rememberWorkspace=WorkspaceSettings.Read("RememberWorkspace","off")=="on";
        if(rememberWorkspace) restoreEntries=WorkspaceSettings.Paths("WorkspaceTabs").Take(5).ToArray();
        header.Items.Add(tabsLink);
        tabsLink.DropDownOpening+=delegate { FillTabMenu(tabsLink.DropDownItems,Current); };
        tabs.TabMenuRequested+=(page,point)=>{
            FillTabMenu(tabContext.Items,page);
            tabContext.RightToLeft=arabic ? RightToLeft.Yes : RightToLeft.No;
            tabContext.Show(point);
        };
        tabs.FilesDropped+=async paths=>{ foreach(string path in paths) await OpenDocument(path); };
        Disposed+=delegate { tabContext.Dispose(); };
    }

    void FillTabMenu(ToolStripItemCollection items,DocumentTab page)
    {
        while(items.Count!=0) items[0].Dispose();
        AddTabAction(items,"findTab",page,tabs.Pages.Count>0,"Ctrl+Shift+A");
        AddTabAction(items,"reopenTab",page,recentlyClosed.Count>0 && !reopening,"Ctrl+Shift+T");
        if(rememberWorkspace) AddTabAction(items,"restoreTabs",page,restoreEntries.Length>0 && !restoringWorkspace);
        if(page!=null) {
            items.Add(new ToolStripSeparator());
            AddTabAction(items,tabs.IsPinned(page) ? "unpinTab" : "pinTab",page,true);
            AddTabAction(items,"closeTab",page,!page.Busy || page.Opening,"Ctrl+W");
            AddTabAction(items,"closeOthers",page,tabs.Pages.Count>1 && !bulkClosing);
            AddTabAction(items,"closeAll",page,!bulkClosing);
        }
        items.Add(new ToolStripSeparator());
        AddTabAction(items,verticalTabs ? "horizontal" : "vertical",page,true);
    }

    void AddTabAction(ToolStripItemCollection items,string key,DocumentTab page,bool enabled,string shortcut="")
    {
        var item=new ToolStripMenuItem(TabLabel(key)) {Name=key,AccessibleName=TabLabel(key),Enabled=enabled,ShortcutKeyDisplayString=shortcut};
        item.Click+=async delegate { await TabCommand(key,page); };
        items.Add(item);
    }

    async Task TabCommand(string key,DocumentTab page)
    {
        switch(key) {
            case "findTab": await FindTab();break;
            case "reopenTab": await ReopenTab();break;
            case "restoreTabs": await RestoreTabs();break;
            case "pinTab":case "unpinTab": tabs.TogglePin(page);RefreshUI();break;
            case "closeTab": if(page!=null && !page.IsDisposed) await CloseDocument(page);break;
            case "closeOthers":case "closeAll": await CloseTabs(key=="closeOthers" ? page : null);break;
            case "vertical":case "horizontal":
                verticalTabs=key=="vertical";
                WorkspaceSettings.Write("TabLayout",verticalTabs ? "vertical" : "horizontal");
                RefreshUI();break;
        }
    }

    async Task FindTab()
    {
        if(tabs.Pages.Count==0) return;
        var options=tabs.Pages.Select(p=>new KeyValuePair<string,string>(p.Id.ToString(CultureInfo.InvariantCulture),
            (p.Dirty ? "* " : "")+(p.FilePath??p.Title))).ToList();
        string selected=FindChoice(TabLabel("findTab"),TabLabel("matchingTabs"),options,"TabSearch");
        var target=tabs.Pages.FirstOrDefault(p=>p.Id.ToString(CultureInfo.InvariantCulture)==selected);
        if(target==null) { await FocusTab(Current);return; }
        homeSelected=false;
        tabs.SelectPage(target);
        RefreshUI();
        await FocusTab(target);
    }

    void RememberClosed(string path)
    {
        if(path==null || closing) return;
        recentlyClosed.RemoveAll(candidate=>String.Equals(candidate,path,StringComparison.OrdinalIgnoreCase));
        recentlyClosed.Insert(0,path);
        if(recentlyClosed.Count>16) recentlyClosed.RemoveAt(16);
    }

    async Task ReopenTab()
    {
        if(reopening || recentlyClosed.Count==0) return;
        string path=recentlyClosed[0];
        reopening=true;
        try {
            if(await OpenDocument(path)) recentlyClosed.Remove(path);
        } finally { reopening=false; }
    }

    async Task CloseTabs(DocumentTab keep)
    {
        if(bulkClosing) return;
        bulkClosing=true;
        try {
            foreach(var page in tabs.Pages.ToArray()) {
                if(page!=keep && !page.IsDisposed && !await CloseDocument(page)) break;
            }
        } finally { bulkClosing=false; }
    }

    string[] CaptureWorkspace()
    {
        return tabs.Pages.Where(page=>!page.Opening && page.FilePath!=null).Take(5)
            .Select(page=>(tabs.IsPinned(page) ? "+" : "-")+(page==Current ? "*" : "-")+page.FilePath).ToArray();
    }

    void SaveWorkspace(string[] entries)
    {
        try { WorkspaceSettings.WritePaths("WorkspaceTabs",entries); }
        catch(IOException ex) { RecordError(ex); }
        catch(UnauthorizedAccessException ex) { RecordError(ex); }
    }

    async Task RestoreTabs()
    {
        if(!rememberWorkspace || restoringWorkspace) return;
        restoringWorkspace=true;
        DocumentTab selected=null;
        int skipped=0;
        try {
            foreach(string entry in restoreEntries) {
                if(closing) return;
                if(entry.Length<3 || (entry[0]!='+' && entry[0]!='-') || (entry[1]!='*' && entry[1]!='-')) { skipped++;continue; }
                string path=entry.Substring(2);
                var page=tabs.Pages.FirstOrDefault(item=>String.Equals(item.FilePath,path,StringComparison.OrdinalIgnoreCase));
                if(page==null) {
                    // Restore only an existing local file and keep remote/reparse checks in OpenDocument.
                    if(!await Task.Run(()=>IsLocalRestoreFile(path)) || !await OpenDocument(path)) { skipped++;continue; }
                    page=tabs.Pages.FirstOrDefault(item=>String.Equals(item.FilePath,path,StringComparison.OrdinalIgnoreCase));
                    if(page==null) { skipped++;continue; }
                }
                if(entry[0]=='+' && !tabs.IsPinned(page)) tabs.TogglePin(page);
                if(entry[1]=='*') selected=page;
            }
            if(selected!=null && !selected.IsDisposed) tabs.SelectPage(selected);
            RefreshUI();
            if(skipped>0) message.Text=L("Some files could not be restored.","تعذرت استعادة بعض الملفات.");
        } finally { restoringWorkspace=false; }
    }

    static bool IsLocalRestoreFile(string path)
    {
        if(path.Length<4 || path[1]!=':' || path[2]!='\\' || !Char.IsLetter(path[0]) || path.IndexOf(':',2)>=0) return false;
        try {
            if(!String.Equals(Path.GetFullPath(path),path,StringComparison.OrdinalIgnoreCase)) return false;
            string part=Path.GetPathRoot(path);
            var drive=new DriveInfo(part);
            if(drive.DriveType!=DriveType.Fixed && drive.DriveType!=DriveType.Removable) return false;
            var attributes=File.GetAttributes(part);
            if((attributes & FileAttributes.ReparsePoint)!=0) return false;
            foreach(var name in path.Substring(part.Length).Split('\\')) {
                part=Path.Combine(part,name);
                attributes=File.GetAttributes(part);
                if((attributes & FileAttributes.ReparsePoint)!=0) return false;
            }
            return (attributes & FileAttributes.Directory)==0;
        } catch(ArgumentException) { return false; }
        catch(NotSupportedException) { return false; }
        catch(IOException) { return false; }
        catch(UnauthorizedAccessException) { return false; }
    }
}
