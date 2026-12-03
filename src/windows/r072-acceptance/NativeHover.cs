using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows.Forms;

internal static partial class HybridAcceptance
{
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr window,out uint process);
    [DllImport("user32.dll")] static extern IntPtr WindowFromPoint(Point point);

    static HashSet<IntPtr> VisibleNativeWindows(uint pid) {
        var found=new HashSet<IntPtr>();
        EnumWindows(delegate(IntPtr window,IntPtr data) {
            uint owner;
            GetWindowThreadProcessId(window,out owner);
            if(owner==pid && IsWindowVisible(window)) found.Add(window);
            return true;
        },IntPtr.Zero);
        return found;
    }

    static async Task<Dictionary<string,object>[]> NativeToolbar(DocumentTab tab,string evidence,string script)
    {
        var shared=await tab.SharedHost.Call(new { cmd="shared_start",ui_language=tab.SharedHost.OfficeLocale });
        string program=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"runtime","program");
        string core=Directory.GetDirectories(program,"python-core-*").Single();
        var start=new ProcessStartInfo(Path.Combine(core,"bin","python.exe"),"-B -s \""+script+"\" "+shared["pipe"]+" "+tab.Id) {
            UseShellExecute=false,WorkingDirectory=program,CreateNoWindow=true,RedirectStandardOutput=true,RedirectStandardError=true
        };
        start.EnvironmentVariables["PATH"]=program+";"+start.EnvironmentVariables["PATH"];
        start.EnvironmentVariables["PYTHONHOME"]=core;
        start.EnvironmentVariables["PYTHONPATH"]=start.EnvironmentVariables["UNO_PATH"]=program;
        start.EnvironmentVariables["URE_BOOTSTRAP"]="vnd.sun.star.pathname:"+Path.Combine(program,"fundamental.ini");
        start.EnvironmentVariables["PYTHONIOENCODING"]="utf-8";
        using(var process=Process.Start(start)) {
            var stdout=process.StandardOutput.ReadToEndAsync();
            var stderr=process.StandardError.ReadToEndAsync();
            if(!await Task.Run(()=>process.WaitForExit(20000))) { process.Kill();throw new TimeoutException("Read native Writer toolbar"); }
            string data=await stdout,error=await stderr;
            File.WriteAllText(Path.Combine(evidence,"native-toolbar.json"),data);
            Require(process.ExitCode==0,"Native Writer accessible controls: "+error);
            return new JavaScriptSerializer().Deserialize<Dictionary<string,object>[]>(data);
        }
    }

    static async Task CheckNativeHover(Shell shell,string evidence,string fixtures,string script)
    {
        Require(await shell.OpenDocument(Path.Combine(fixtures,"writer.docx")),"Open real Arabic Writer for native hover");
        shell.Size=new Size(1536,Math.Min(700,Screen.FromHandle(shell.Handle).WorkingArea.Height));
        var document=shell.Current;
        var locale=await document.Editor.Call(new { cmd="ui_locale",tab=document.Id });
        const string expected="اضبط تباعد الأسطر";
        Require((string)locale["locale"]=="ar" && (string)locale["line_spacing_tooltip"]==expected,
            "Embedded Writer loaded Arabic Line Spacing tooltip");
        var entries=await NativeToolbar(document,evidence,script);
        var spacing=entries.FirstOrDefault(entry=>((string)entry["help"]+" "+(string)entry["name"]).Contains("تباعد الأسطر"));
        Require(spacing!=null && (int)spacing["width"]>0 && (int)spacing["height"]>0,
            "Embedded formatting toolbar exposes the real line-spacing control");
        var screen=Screen.FromHandle(shell.Handle).Bounds;
        Point point=new Point((int)spacing["x"]+(int)spacing["width"]/2,(int)spacing["y"]+(int)spacing["height"]/2);
        int target=Math.Max(screen.Left+180,Math.Min(screen.Right-180,point.X));
        shell.Left+=target-point.X;
        point.X=target;
        Require(screen.Contains(point),"Real line-spacing target is on the input desktop");
        uint pid,pointPid;
        GetWindowThreadProcessId(document.Child,out pid);
        GetWindowThreadProcessId(WindowFromPoint(point),out pointPid);
        Require(pid==pointPid && pid!=0,"Pointer target belongs to the embedded Office process");
        Require(SetCursorPos(point.X,point.Y+70),"Place pointer away from the requested toolbar item");
        await Task.Delay(200);
        var before=VisibleNativeWindows(pid);
        Require(SetCursorPos(point.X,point.Y),"Move the real pointer over the native line-spacing control");
        Rectangle tooltip=Rectangle.Empty;
        await Wait(()=> {
            foreach(var window in VisibleNativeWindows(pid).Except(before)) {
                var bounds=WindowBounds(window);
                if(bounds.Width<35 || bounds.Width>450 || bounds.Height<12 || bounds.Height>110) continue;
                var near=bounds;
                near.Inflate(85,85);
                if(!near.Contains(point)) continue;
                tooltip=bounds;
                return true;
            }
            return false;
        },"Real pointer made a visible native Office tooltip appear",3500);
        SaveScreen(screen,Path.Combine(evidence,"ar-office-hover-desktop.png"));
        SaveScreen(Rectangle.Intersect(screen,tooltip),Path.Combine(evidence,"ar-native-line-spacing-tooltip.png"));
        Console.WriteLine("PASS actual mouse hover displayed the embedded Arabic Office tooltip at {0}; expected {1}",tooltip,expected);
    }
}
