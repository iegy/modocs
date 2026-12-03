using System;
using System.Drawing;
using System.IO;
using System.Windows.Forms;
using System.Windows.Media.Imaging;

// Windows Imaging Component reads metadata before allocating the decoded frame.
internal sealed class ImageViewer : Panel
{
    readonly Bitmap bitmap;
    readonly PictureBox picture;
    int zoom = 100;

    internal static Bitmap LoadBitmap(string path)
    {
        string full = Path.GetFullPath(path);
        var drive = new DriveInfo(Path.GetPathRoot(full));
        if (drive.DriveType != DriveType.Fixed && drive.DriveType != DriveType.Removable)
            throw new IOException("LocalImageRequired");
        if (full.Substring(2).Contains(":")) throw new IOException("UnsupportedImagePath");
        for (FileSystemInfo item = new FileInfo(full); item != null; ) {
            if ((item.Attributes & FileAttributes.ReparsePoint) != 0) throw new IOException("RedirectedImage");
            item = item is FileInfo ? ((FileInfo)item).Directory : ((DirectoryInfo)item).Parent;
        }
        using (var input = File.Open(full, FileMode.Open, FileAccess.Read, FileShare.Read)) {
            if (input.Length > 100L * 1024 * 1024) throw new IOException("ImageTooLarge");
            var frame = BitmapDecoder.Create(input, BitmapCreateOptions.DelayCreation, BitmapCacheOption.OnDemand);
            if (!(frame is JpegBitmapDecoder || frame is PngBitmapDecoder) || frame.Frames.Count != 1)
                throw new IOException("UnsupportedImage");
            var first = frame.Frames[0];
            if ((long)first.PixelWidth * first.PixelHeight > 24000000) throw new IOException("ImageTooLarge");
            var pixels = new System.Windows.Media.Imaging.FormatConvertedBitmap(first, System.Windows.Media.PixelFormats.Bgra32, null, 0);
            var bitmap = new Bitmap(first.PixelWidth, first.PixelHeight, System.Drawing.Imaging.PixelFormat.Format32bppArgb);
            try {
                var bounds = new Rectangle(Point.Empty, bitmap.Size);
                var data = bitmap.LockBits(bounds, System.Drawing.Imaging.ImageLockMode.WriteOnly, bitmap.PixelFormat);
                try { pixels.CopyPixels(System.Windows.Int32Rect.Empty, data.Scan0, checked(data.Stride * bitmap.Height), data.Stride); }
                finally { bitmap.UnlockBits(data); }
                return bitmap;
            } catch { bitmap.Dispose(); throw; }
        }
    }

    internal ImageViewer(Bitmap image, bool arabic)
    {
        bitmap = image;
        Dock = DockStyle.Fill;
        var scroll = new Panel { Dock = DockStyle.Fill, AutoScroll = true };
        picture = new PictureBox { SizeMode = PictureBoxSizeMode.StretchImage, Image = image, Size = image.Size };
        scroll.Controls.Add(picture);
        var bar = new ToolStrip { Dock = DockStyle.Top, TabStop = true };
        var minus = bar.Items.Add(arabic ? "تصغير" : "Zoom out");
        var plus = bar.Items.Add(arabic ? "تكبير" : "Zoom in");
        var size = bar.Items.Add("100%");
        minus.Click += delegate { SetZoom(Math.Max(25, zoom / 2), size); };
        plus.Click += delegate { SetZoom(Math.Min(400, zoom * 2), size); };
        size.Click += delegate { SetZoom(100, size); };
        Controls.Add(scroll);
        Controls.Add(bar);
    }

    void SetZoom(int value, ToolStripItem indicator) {
        zoom = value;
        picture.Size = new Size(Math.Max(1, bitmap.Width * zoom / 100), Math.Max(1, bitmap.Height * zoom / 100));
        indicator.Text = zoom + "%";
    }

    protected override void Dispose(bool disposing) {
        if (disposing) { picture.Image = null; bitmap.Dispose(); }
        base.Dispose(disposing);
    }
}
