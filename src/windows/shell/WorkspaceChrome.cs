using System;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

internal sealed class WorkspaceFooter : StatusStrip
{
    internal const string Attribution = "Mohammed Hussein | iegy.net";
    internal static readonly Uri Publisher = new Uri("https://iegy.net");
    internal static void OpenInBrowser(Uri uri)
    {
        Process.Start(new ProcessStartInfo(uri.AbsoluteUri) { UseShellExecute=true });
    }

    readonly ToolStripButton credit = new ToolStripButton(Attribution) {
        Name = "publisherLink", AccessibleRole = AccessibleRole.Link, AccessibleName = Attribution,
        RightToLeft = RightToLeft.No, Alignment = ToolStripItemAlignment.Right, Overflow = ToolStripItemOverflow.Never
    };

    internal WorkspaceFooter(Action openPublisher)
    {
        Name = "workspaceFooter";
        TabStop = true;
        SizingGrip = false;
        credit.Click += delegate { openPublisher(); };
        Items.Add(credit);
    }

    internal void Apply(RightToLeft direction, WorkspaceStripRenderer renderer, Color surface, Color ink, Color link)
    {
        RightToLeft = direction;
        Renderer = renderer;
        BackColor = surface;
        ForeColor = ink;
        credit.ForeColor = link;
    }
}

internal sealed class ViewerToolbar : ToolStrip
{
    internal ViewerToolbar()
    {
        Dock=DockStyle.Top;
        TabStop=true;
        GripStyle=ToolStripGripStyle.Hidden;
        AccessibleRole=AccessibleRole.ToolBar;
        Padding=new Padding(8,4,8,4);
    }
}

// Original MoDocs line icons. Distributed under the repository MPL-2.0 license.
internal static class WorkspaceIcons
{
    internal enum Kind { New, Open, Save, Search, Close, Export, Language, Favorite, Home, Settings, Document, Sheet, Slide, Pdf, Image, Tools }

    internal static void Set(ToolStripButton button, Kind kind, Color ink)
    {
        var image = new Bitmap(40, 40);
        using (var graphics = Graphics.FromImage(image)) Paint(graphics, kind, ink, Point.Empty, 2);
        var previous = button.Image;
        button.Image = image;
        if (previous != null) previous.Dispose();
        button.DisplayStyle = ToolStripItemDisplayStyle.ImageAndText;
    }

    internal static void Paint(Graphics graphics, Kind kind, Color ink, Point origin, float scale)
    {
        var state = graphics.Save();
        using (var pen = new Pen(ink, 1.65f) { StartCap = LineCap.Round, EndCap = LineCap.Round, LineJoin = LineJoin.Round }) {
            graphics.SmoothingMode = SmoothingMode.AntiAlias;
            graphics.TranslateTransform(origin.X, origin.Y);
            graphics.ScaleTransform(scale, scale);
            Draw(graphics, pen, kind);
        }
        graphics.Restore(state);
    }

    static void Line(Graphics g, Pen p, params Point[] points) { g.DrawLines(p, points); }
    static Point P(int x, int y) { return new Point(x, y); }

    static void Draw(Graphics g, Pen p, Kind kind)
    {
        switch (kind) {
            case Kind.New:
                g.DrawEllipse(p, 2, 2, 16, 16);
                g.DrawLine(p, 6, 10, 14, 10); g.DrawLine(p, 10, 6, 10, 14);
                break;
            case Kind.Open:
                Line(g, p, P(2, 15), P(2, 5), P(8, 5), P(10, 7), P(18, 7), P(16, 16), P(2, 16), P(5, 10), P(17, 10));
                break;
            case Kind.Save:
                Line(g, p, P(3, 17), P(3, 3), P(14, 3), P(17, 6), P(17, 17), P(3, 17));
                g.DrawRectangle(p, 7, 3, 5, 4); g.DrawRectangle(p, 6, 11, 8, 6);
                break;
            case Kind.Search:
                g.DrawEllipse(p, 3, 3, 10, 10); g.DrawLine(p, 12, 12, 17, 17);
                break;
            case Kind.Close:
                g.DrawLine(p, 5, 5, 15, 15); g.DrawLine(p, 5, 15, 15, 5);
                break;
            case Kind.Export:
                Line(g, p, P(3, 12), P(3, 17), P(17, 17), P(17, 12));
                g.DrawLine(p, 10, 13, 10, 3); Line(g, p, P(6, 7), P(10, 3), P(14, 7));
                break;
            case Kind.Language:
                g.DrawEllipse(p, 2, 2, 16, 16); g.DrawEllipse(p, 7, 2, 6, 16); g.DrawLine(p, 2, 10, 18, 10);
                break;
            case Kind.Favorite:
                Line(g, p, P(10, 2), P(12, 7), P(18, 8), P(14, 12), P(15, 18), P(10, 15), P(5, 18), P(6, 12), P(2, 8), P(8, 7), P(10, 2));
                break;
            case Kind.Home:
                Line(g, p, P(2, 9), P(10, 2), P(18, 9));
                Line(g, p, P(4, 8), P(4, 17), P(8, 17), P(8, 12), P(12, 12), P(12, 17), P(16, 17), P(16, 8));
                break;
            case Kind.Settings:
                g.DrawLine(p, 5, 3, 5, 17); g.DrawLine(p, 10, 3, 10, 17); g.DrawLine(p, 15, 3, 15, 17);
                g.DrawLine(p, 3, 7, 7, 7); g.DrawLine(p, 8, 13, 12, 13); g.DrawLine(p, 13, 9, 17, 9);
                break;
            case Kind.Tools:
                g.DrawRectangle(p, 3, 3, 5, 5); g.DrawRectangle(p, 12, 3, 5, 5); g.DrawRectangle(p, 3, 12, 5, 5); g.DrawRectangle(p, 12, 12, 5, 5);
                break;
            case Kind.Sheet:
                g.DrawRectangle(p, 3, 3, 14, 14);
                g.DrawLine(p, 3, 8, 17, 8); g.DrawLine(p, 3, 12, 17, 12); g.DrawLine(p, 9, 3, 9, 17);
                break;
            case Kind.Slide:
                g.DrawRectangle(p, 2, 4, 16, 10);
                g.DrawLine(p, 10, 14, 10, 17); g.DrawLine(p, 6, 17, 14, 17);
                break;
            case Kind.Image:
                g.DrawRectangle(p, 2, 3, 16, 14); g.DrawEllipse(p, 5, 6, 3, 3);
                Line(g, p, P(3, 16), P(9, 10), P(12, 13), P(14, 11), P(17, 14));
                break;
            case Kind.Pdf:
            case Kind.Document:
                Line(g, p, P(4, 17), P(4, 2), P(11, 2), P(16, 7), P(16, 17), P(4, 17));
                Line(g, p, P(11, 2), P(11, 7), P(16, 7));
                if (kind == Kind.Pdf) Line(g, p, P(7, 14), P(10, 9), P(13, 14), P(9, 13), P(7, 14));
                else { g.DrawLine(p, 7, 10, 13, 10); g.DrawLine(p, 7, 13, 13, 13); }
                break;
        }
    }
}
