// Listing watch (P-my-listings). Prints the text of every item you copy in the game, for the My listings page to read.
//
// It reads the clipboard only when it changes while the game's window is in front, and passes the text on only when it
// starts with "Item Class:", which is what the game copies. It never presses a key, never sends anything and never opens
// the game process (decision 0011). It ends when the page that started it closes.
//
// The page builds it with the C# 5 compiler that ships in Windows, so keep this file to C# 5.
// Output, one line each: READY, or ITEM <base64 of the UTF-8 text>. High beep: a price was in the text. Low beep: none was.
using System;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Windows.Forms;

class Watch : NativeWindow {
  [DllImport("user32.dll")] static extern bool AddClipboardFormatListener(IntPtr h);
  [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetWindowText(IntPtr h, StringBuilder s, int max);

  static readonly TextWriter Out = new StreamWriter(Console.OpenStandardOutput(), new UTF8Encoding(false)) { AutoFlush = true, NewLine = "\n" };
  static readonly Regex Price = new Regex(@"^(Note|[\w ]*Price)\s*:\s*\S", RegexOptions.Multiline | RegexOptions.IgnoreCase);

  static bool GameInFront() {
    StringBuilder s = new StringBuilder(256);
    GetWindowText(GetForegroundWindow(), s, 256);
    return s.ToString().Trim() == "Path of Exile 2";
  }

  static string Read() {
    for (int i = 0; i < 5; i++) {               // the game may still be holding the clipboard
      try { return Clipboard.ContainsText() ? Clipboard.GetText() : ""; } catch (ExternalException) { Thread.Sleep(30); }
    }
    return "";
  }

  protected override void WndProc(ref Message m) {
    if (m.Msg == 0x031D && GameInFront()) {     // WM_CLIPBOARDUPDATE
      string text = Read();
      if (text.StartsWith("Item Class:")) {
        Out.WriteLine("ITEM " + Convert.ToBase64String(Encoding.UTF8.GetBytes(text)));
        bool priced = Price.IsMatch(text);
        ThreadPool.QueueUserWorkItem(delegate { try { Console.Beep(priced ? 1050 : 330, priced ? 70 : 220); } catch { } });
      }
    }
    base.WndProc(ref m);
  }

  [STAThread]
  static int Main() {
    Watch w = new Watch();
    w.CreateHandle(new CreateParams());
    if (!AddClipboardFormatListener(w.Handle)) { Out.WriteLine("ERROR Windows refused the clipboard listener"); return 1; }
    Thread end = new Thread(delegate() { try { while (Console.In.Read() >= 0) { } } catch { } Environment.Exit(0); });
    end.IsBackground = true; end.Start();       // the page closes our input when it stops us or closes
    Out.WriteLine("READY");
    Application.Run();
    return 0;
  }
}
