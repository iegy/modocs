using System;
using System.Drawing;
using System.Windows.Forms;

internal sealed class DocumentCanvas : Panel {
    readonly PictureBox surface;
    internal enum Fit { Zoom, Width, Page }
    internal Fit Mode { get; private set; }
    internal int Percent { get; private set; }
    internal event Action Scaled;
    float zoom = 1;
    bool arranging;
    internal DocumentCanvas(PictureBox picture) {
        Dock = DockStyle.Fill; AutoScroll = true; TabStop = true;
        SetStyle(ControlStyles.Selectable | ControlStyles.OptimizedDoubleBuffer, true);
        surface = picture; surface.SizeMode = PictureBoxSizeMode.StretchImage;
        Controls.Add(surface);
        ClientSizeChanged += delegate { Arrange(); };
        surface.MouseEnter += delegate { if (ContainsFocus) Focus(); };
    }
    internal void SetView(Fit mode, float scale) {
        Mode = mode; zoom = scale;
        AutoScrollPosition = Point.Empty;
        Arrange();
    }
    internal void Arrange() {
        if (arranging || surface.Image == null || ClientSize.Width < 1 || ClientSize.Height < 1) return;
        arranging = true;
        try {
            var image = surface.Image;
            float scale = zoom;
            if (Mode != Fit.Zoom) {
                int width = ClientSize.Width + (VerticalScroll.Visible ? SystemInformation.VerticalScrollBarWidth : 0);
                int height = ClientSize.Height + (HorizontalScroll.Visible ? SystemInformation.HorizontalScrollBarHeight : 0);
                scale = (float)width / image.Width;
                if (Mode == Fit.Page) scale = Math.Min(scale, (float)height / image.Height);
                else if (image.Height * scale > height) scale = (float)Math.Max(1,width-SystemInformation.VerticalScrollBarWidth)/image.Width;
            }
            var size = new Size(Math.Max(1,(int)Math.Floor(image.Width*scale)),Math.Max(1,(int)Math.Floor(image.Height*scale)));
            AutoScrollMinSize = size;
            surface.Bounds = new Rectangle(Math.Max(0,(ClientSize.Width-size.Width)/2)+AutoScrollPosition.X,
                Math.Max(0,(ClientSize.Height-size.Height)/2)+AutoScrollPosition.Y,size.Width,size.Height);
            Percent = (int)Math.Round(scale * 100);
            if (Scaled != null) Scaled();
        } finally { arranging = false; }
    }
}
