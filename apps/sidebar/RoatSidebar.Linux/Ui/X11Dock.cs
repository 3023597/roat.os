using System.Runtime.InteropServices;

namespace RoatSidebar.Ui;

/// <summary>
/// Reserviert unter X11/XWayland einen Randstreifen für die Sidebar (wie die AppBar unter Windows):
/// Fenstertyp „Dock“ und _NET_WM_STRUT_PARTIAL. Maximierte Fenster enden dann neben der Sidebar.
/// Schlägt etwas fehl, bleibt die Sidebar einfach ein randloses Fenster unter den anderen.
/// </summary>
internal static class X11Dock
{
    private const string Lib = "libX11.so.6";
    [DllImport(Lib)] private static extern IntPtr XOpenDisplay(IntPtr name);
    [DllImport(Lib)] private static extern IntPtr XInternAtom(IntPtr display, string name, bool onlyIfExists);
    [DllImport(Lib)] private static extern int XChangeProperty(IntPtr display, IntPtr window, IntPtr property, IntPtr type, int format, int mode, IntPtr[] data, int count);
    [DllImport(Lib)] private static extern int XDeleteProperty(IntPtr display, IntPtr window, IntPtr property);
    [DllImport(Lib)] private static extern int XFlush(IntPtr display);

    private static IntPtr _display;
    private const int PropModeReplace = 0;
    private static readonly IntPtr XA_ATOM = 4, XA_CARDINAL = 6;

    private static bool Open()
    {
        if (_display != IntPtr.Zero) return true;
        try { _display = XOpenDisplay(IntPtr.Zero); }
        catch (Exception) { _display = IntPtr.Zero; }
        return _display != IntPtr.Zero;
    }

    /// <summary>Als Dock-Fenster markieren (muss vor dem Anzeigen bzw. vor erneutem Anzeigen passieren).</summary>
    public static bool MarkAsDock(IntPtr window)
    {
        if (window == IntPtr.Zero || !Open()) return false;
        try
        {
            var type = XInternAtom(_display, "_NET_WM_WINDOW_TYPE", false);
            var dock = XInternAtom(_display, "_NET_WM_WINDOW_TYPE_DOCK", false);
            XChangeProperty(_display, window, type, XA_ATOM, 32, PropModeReplace, new[] { dock }, 1);
            XFlush(_display);
            return true;
        }
        catch (Exception) { return false; }
    }

    /// <summary>Platz am rechten oder linken Bildschirmrand reservieren (Werte in physischen Pixeln des X-Bildschirms).</summary>
    public static bool Reserve(IntPtr window, bool right, int width, int top, int bottom)
    {
        if (window == IntPtr.Zero || !Open()) return false;
        try
        {
            var partial = XInternAtom(_display, "_NET_WM_STRUT_PARTIAL", false);
            var strut = XInternAtom(_display, "_NET_WM_STRUT", false);
            // left, right, top, bottom, left_start_y, left_end_y, right_start_y, right_end_y, top_start_x, top_end_x, bottom_start_x, bottom_end_x
            var p = new IntPtr[12];
            if (right) { p[1] = width; p[6] = top; p[7] = bottom; }
            else { p[0] = width; p[4] = top; p[5] = bottom; }
            XChangeProperty(_display, window, partial, XA_CARDINAL, 32, PropModeReplace, p, 12);
            XChangeProperty(_display, window, strut, XA_CARDINAL, 32, PropModeReplace, p[..4], 4);
            XFlush(_display);
            return true;
        }
        catch (Exception) { return false; }
    }

    public static void Release(IntPtr window)
    {
        if (window == IntPtr.Zero || !Open()) return;
        try
        {
            XDeleteProperty(_display, window, XInternAtom(_display, "_NET_WM_STRUT_PARTIAL", false));
            XDeleteProperty(_display, window, XInternAtom(_display, "_NET_WM_STRUT", false));
            XFlush(_display);
        }
        catch (Exception) { }
    }
}
