// PoE2 Test Pool (P-test-lab). One small window that runs the in-game tests in pool\*.txt.
//
// It shows and speaks each step, does the timing, and saves what Claude reads afterwards.
// It reads only what the game already shows or writes: item text the game puts on the
// clipboard, the game's own Client.txt, F8 screenshots, and pictures of the screen.
// It never presses keys for you and never opens the game process (decision 0011).
//
// Built on first start by "PoE2 Test Pool.cmd" with the C# 5 compiler that ships in Windows,
// so keep this file to C# 5. Test file format: README.md in this folder.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.Globalization;
using System.IO;
using System.Media;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Windows.Forms;

[assembly: AssemblyTitle("PoE2 Test Pool")]

// ---------------------------------------------------------------- Windows calls

static class Native {
  [DllImport("user32.dll", SetLastError = true)] static extern bool RegisterHotKey(IntPtr h, int id, uint mod, uint vk);
  [DllImport("user32.dll")] static extern bool UnregisterHotKey(IntPtr h, int id);
  [DllImport("user32.dll")] static extern bool AddClipboardFormatListener(IntPtr h);
  [DllImport("user32.dll")] static extern bool SetWindowDisplayAffinity(IntPtr h, uint affinity);
  [DllImport("user32.dll")] static extern bool SetProcessDPIAware();
  [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetWindowText(IntPtr h, StringBuilder s, int max);
  [DllImport("user32.dll")] static extern IntPtr GetDC(IntPtr h);
  [DllImport("user32.dll")] static extern int ReleaseDC(IntPtr h, IntPtr dc);
  [DllImport("gdi32.dll")] static extern int SetStretchBltMode(IntPtr dc, int mode);
  [DllImport("gdi32.dll")] static extern bool StretchBlt(IntPtr to, int x, int y, int w, int h, IntPtr from, int fx, int fy, int fw, int fh, int op);
  [DllImport("winmm.dll")] static extern uint timeBeginPeriod(uint ms);
  [DllImport("winmm.dll")] static extern uint timeEndPeriod(uint ms);

  public static bool HotKey(IntPtr h, int id, Keys k) { try { return RegisterHotKey(h, id, 0x4000, (uint)k); } catch { return false; } }
  public static void DropHotKey(IntPtr h, int id) { try { UnregisterHotKey(h, id); } catch { } }
  public static bool ListenClipboard(IntPtr h) { try { return AddClipboardFormatListener(h); } catch { return false; } }
  public static bool HideFromCapture(IntPtr h) { try { return SetWindowDisplayAffinity(h, 0x11); } catch { return false; } }
  public static void DpiAware() { try { SetProcessDPIAware(); } catch { } }
  public static void FineTimer(bool on) { try { if (on) timeBeginPeriod(1); else timeEndPeriod(1); } catch { } }

  // Half-size picture of the screen straight from Windows, several times cheaper than copying it whole and shrinking it.
  public static bool GrabSmall(Bitmap to, Rectangle from) {
    try {
      IntPtr screen = GetDC(IntPtr.Zero);
      try {
        using (Graphics g = Graphics.FromImage(to)) {
          IntPtr dc = g.GetHdc();
          try { SetStretchBltMode(dc, 3); return StretchBlt(dc, 0, 0, to.Width, to.Height, screen, from.X, from.Y, from.Width, from.Height, 0x00CC0020); }
          finally { g.ReleaseHdc(dc); }
        }
      } finally { ReleaseDC(IntPtr.Zero, screen); }
    } catch { return false; }
  }

  // The title of the window in front is all it looks at; nothing is recorded unless that is the game.
  public static bool GameInFront() {
    if (Program.AnyWindow) return true;
    try {
      StringBuilder s = new StringBuilder(256);
      GetWindowText(GetForegroundWindow(), s, 256);
      return s.ToString().Trim() == "Path of Exile 2";
    } catch { return true; }
  }
  // Same millisecond clock as the second column of Client.txt.
  public static long Tick() { return ((long)Environment.TickCount + 4294967296L) % 4294967296L; }
}

// ---------------------------------------------------------------- test files

class Step {
  public string Verb, Label = "", Match = "", Text = "";
  public double Seconds;            // 0 on a rec step: until F9
  public string[] Caps = new string[0];
  public double Fps = 20;
  public bool Chained;              // rec+: carries straight on from the step before
}

class Test {
  public string File, Id = "", Title = "", Minutes = "?", Build = "", Why = "", Do = "", Error = ""; public int Order = 99;
  public List<string> Needs = new List<string>(), Means = new List<string>();
  public List<Step> Steps = new List<Step>();
  public static readonly string[] Areas = { "life", "mana", "boss", "buffs", "screen" };

  public static Test Load(string path) {
    Test t = new Test(); t.File = path; t.Id = Path.GetFileNameWithoutExtension(path);
    try { t.Parse(System.IO.File.ReadAllLines(path, Encoding.UTF8)); }
    catch (Exception e) { t.Error = e.Message; }
    return t;
  }

  void Parse(string[] lines) {
    int times = 0; List<Step> block = null;
    for (int i = 0; i < lines.Length; i++) {
      string line = lines[i].Trim();
      if (line == "" || line[0] == '#') continue;
      string where = "line " + (i + 1) + ": ";
      Match h = Regex.Match(line, @"^(id|order|title|minutes|build|why|need|do|means):\s*(.+)$");
      if (h.Success) {
        string v = h.Groups[2].Value;
        switch (h.Groups[1].Value) {
          case "id": Id = v; break;
          case "title": Title = v; break;
          case "minutes": Minutes = v; break;
          case "order": Order = int.Parse(v); break;
          case "build": Build = v; break;
          case "why": Why = v; break;
          case "do": Do = v; break;
          case "means": Means.Add(v); break;
          case "need": Needs.Add(v); break;
        }
        continue;
      }
      Match r = Regex.Match(line, @"^repeat\s+(\d+)$");
      if (r.Success) {
        if (block != null) throw new Exception(where + "repeat inside repeat");
        times = int.Parse(r.Groups[1].Value); block = new List<Step>(); continue;
      }
      if (line == "end") {
        if (block == null) throw new Exception(where + "end without repeat");
        for (int n = 1; n <= times; n++) foreach (Step s in block) {
          Step c = (Step)Copy(s);
          c.Label = s.Label.Replace("{n}", n.ToString());
          c.Text = s.Text.Replace("{n}", n.ToString()).Replace("{of}", times.ToString());
          Steps.Add(c);
        }
        block = null; continue;
      }
      int bar = line.IndexOf('|');
      if (bar < 0) throw new Exception(where + "no '|' before the text");
      Step st = ParseStep(line.Substring(0, bar).Trim(), where);
      st.Text = line.Substring(bar + 1).Trim();
      if (st.Text == "") throw new Exception(where + "no text");
      (block ?? Steps).Add(st);
    }
    if (block != null) throw new Exception("repeat without end");
    if (Title == "" || Steps.Count == 0) throw new Exception("needs a title and at least one step");
    if (Steps[0].Chained) throw new Exception("the first step can't be rec+");
    for (int i = 1; i < Steps.Count; i++)
      if (Steps[i].Chained && Steps[i - 1].Verb != "rec") throw new Exception("rec+ must follow a rec step");
  }

  static Step Copy(Step s) {
    Step c = new Step();
    c.Verb = s.Verb; c.Label = s.Label; c.Match = s.Match; c.Text = s.Text;
    c.Seconds = s.Seconds; c.Caps = s.Caps; c.Fps = s.Fps; c.Chained = s.Chained;
    return c;
  }

  static double Num(string s) { return double.Parse(s, CultureInfo.InvariantCulture); }

  static Step ParseStep(string head, string where) {
    Step s = new Step();
    Match m;
    if (head == "do") { s.Verb = "do"; return s; }
    if ((m = Regex.Match(head, @"^copy\s+(\S+)\s+/(.+)/$")).Success) {
      s.Verb = "copy"; s.Label = m.Groups[1].Value; s.Match = m.Groups[2].Value; new Regex(s.Match); return s;
    }
    if ((m = Regex.Match(head, @"^shot\s+(\S+)$")).Success) { s.Verb = "shot"; s.Label = m.Groups[1].Value; return s; }
    if ((m = Regex.Match(head, @"^wait\s+([\d.]+)$")).Success) { s.Verb = "wait"; s.Seconds = Num(m.Groups[1].Value); return s; }
    if ((m = Regex.Match(head, @"^rec(\+?)\s+(\*|[\d.]+)\s+(\S+)\s+([a-z,]+)(?:@(\d+))?$")).Success) {
      s.Verb = "rec"; s.Chained = m.Groups[1].Value == "+";
      s.Seconds = m.Groups[2].Value == "*" ? 0 : Num(m.Groups[2].Value);
      s.Label = m.Groups[3].Value; s.Caps = m.Groups[4].Value.Split(',');
      if (m.Groups[5].Success) s.Fps = Num(m.Groups[5].Value);
      foreach (string c in s.Caps) if (Array.IndexOf(Areas, c) < 0) throw new Exception(where + "unknown screen area '" + c + "'");
      return s;
    }
    throw new Exception(where + "can't read '" + head + "'");
  }
}

// ---------------------------------------------------------------- voice and beeps

static class Sound {
  static object voice;
  static readonly Dictionary<int, SoundPlayer> beeps = new Dictionary<int, SoundPlayer>();
  public static bool Mute;
  static DateTime until;

  public static bool Init() {
    try {
      Type t = Type.GetTypeFromProgID("SAPI.SpVoice");
      if (t != null) { voice = Activator.CreateInstance(t); Call("Rate", BindingFlags.SetProperty, 1); }
    } catch { voice = null; }
    return voice != null;
  }
  static object Call(string name, BindingFlags how, params object[] args) { return voice.GetType().InvokeMember(name, how, null, voice, args); }

  public static void Say(string text) {
    until = DateTime.Now.AddSeconds(Mute || voice == null ? 1 + text.Length * 0.045 : 0);
    if (Mute || voice == null) return;
    try { Call("Speak", BindingFlags.InvokeMethod, text, 3); } catch { }   // 3 = async, drop what is being said
  }
  public static void Quiet() { if (!Mute && voice != null) try { Call("Speak", BindingFlags.InvokeMethod, "", 3); } catch { } }
  public static bool Talking() {
    if (DateTime.Now < until) return true;
    if (Mute || voice == null) return false;
    try { return !(bool)Call("WaitUntilDone", BindingFlags.InvokeMethod, 0); } catch { return false; }
  }
  public static void Beep(int hz, int ms) {
    try {
      int key = hz * 10000 + ms; SoundPlayer p;
      if (!beeps.TryGetValue(key, out p)) { p = new SoundPlayer(Wave(hz, ms)); p.Load(); beeps[key] = p; }
      p.Play();
    } catch { }
  }
  static Stream Wave(int hz, int ms) {
    int rate = 22050, n = rate * ms / 1000;
    MemoryStream m = new MemoryStream(); BinaryWriter w = new BinaryWriter(m);
    w.Write(Encoding.ASCII.GetBytes("RIFF")); w.Write(36 + n * 2); w.Write(Encoding.ASCII.GetBytes("WAVEfmt "));
    w.Write(16); w.Write((short)1); w.Write((short)1); w.Write(rate); w.Write(rate * 2); w.Write((short)2); w.Write((short)16);
    w.Write(Encoding.ASCII.GetBytes("data")); w.Write(n * 2);
    for (int i = 0; i < n; i++) {
      double fade = Math.Min(1, Math.Min(i, n - i) / 200.0);
      w.Write((short)(9000 * fade * Math.Sin(2 * Math.PI * hz * i / rate)));
    }
    w.Flush(); m.Position = 0; return m;
  }
}

// ---------------------------------------------------------------- screen recorder

class Recorder {
  public volatile string Phase = "";
  public volatile bool Paused;                 // true while the game is not in front
  public volatile int Frames, SlowFrames;
  public volatile bool SawPicture;
  public volatile string Error = "";
  public readonly List<string> Rows = new List<string>();   // area,file,ms,phase,take
  public volatile int Take;
  public double GrabMs;                        // average time one round of pictures takes
  readonly string dir; volatile bool stop; Thread th;
  static readonly ImageCodecInfo Jpg = FindJpg();

  public Recorder(string dir) { this.dir = dir; }
  static ImageCodecInfo FindJpg() {
    foreach (ImageCodecInfo c in ImageCodecInfo.GetImageEncoders()) if (c.MimeType == "image/jpeg") return c;
    return null;
  }
  static EncoderParameters Quality(long q) {
    EncoderParameters e = new EncoderParameters(1);
    e.Param[0] = new EncoderParameter(System.Drawing.Imaging.Encoder.Quality, q); return e;
  }

  // Boxes are for a 1080-high screen and scale with height, like the game's interface.
  public static Rectangle Area(string name) {
    Rectangle b = Screen.PrimaryScreen.Bounds; double k = b.Height / 1080.0;
    int w, h;
    switch (name) {
      case "life": w = (int)(560 * k); h = (int)(380 * k); return new Rectangle(b.Left, b.Bottom - h, w, h);
      case "mana": w = (int)(560 * k); h = (int)(380 * k); return new Rectangle(b.Right - w, b.Bottom - h, w, h);
      case "boss": w = (int)(960 * k); h = (int)(170 * k); return new Rectangle(b.Left + (b.Width - w) / 2, b.Top, w, h);
      case "buffs": w = (int)(1000 * k); h = (int)(200 * k); return new Rectangle(b.Left, b.Top, w, h);
      default: return b;
    }
  }

  public void Start(string[] caps, double fps) {
    stop = false;
    th = new Thread(delegate() { Run(caps, fps); });
    th.IsBackground = true; th.Priority = ThreadPriority.BelowNormal; th.Start();
  }
  public void End() { stop = true; if (th != null) th.Join(5000); th = null; }

  void Run(string[] caps, double fps) {
    Bitmap[] raw = new Bitmap[caps.Length]; Rectangle[] box = new Rectangle[caps.Length];
    Bitmap half = null; double spent = 0; int rounds = 0;
    Native.FineTimer(true);
    try {
      for (int i = 0; i < caps.Length; i++) {
        box[i] = Area(caps[i]);
        raw[i] = new Bitmap(box[i].Width, box[i].Height, PixelFormat.Format24bppRgb);
        Directory.CreateDirectory(Path.Combine(dir, caps[i]));
        if (caps[i] == "screen") half = new Bitmap(box[i].Width / 2, box[i].Height / 2, PixelFormat.Format24bppRgb);
      }
      EncoderParameters fine = Quality(92), coarse = Quality(60);
      Stopwatch clock = Stopwatch.StartNew(); long t0 = Native.Tick();
      double step = 1000 / fps, next = 0;
      while (!stop) {
        double now = clock.Elapsed.TotalMilliseconds;
        if (now < next) { Thread.Sleep((int)Math.Max(1, next - now)); continue; }
        if (now - next > step) { SlowFrames++; next = now; }
        next += step;
        Paused = !Native.GameInFront();
        if (Paused) continue;
        string phase = Phase; int take = Take;
        for (int i = 0; i < caps.Length; i++) {
          double t = clock.Elapsed.TotalMilliseconds;
          string name = (t0 + (long)t).ToString("D10") + ".jpg";
          bool small = caps[i] == "screen", quick = small && Native.GrabSmall(half, box[i]);
          if (!quick) using (Graphics g = Graphics.FromImage(raw[i])) g.CopyFromScreen(box[i].Location, Point.Empty, box[i].Size);
          Bitmap save = small ? half : raw[i];
          if (small && !quick) {
            using (Graphics g = Graphics.FromImage(half)) {
              g.InterpolationMode = InterpolationMode.Bilinear;
              g.DrawImage(raw[i], new Rectangle(0, 0, half.Width, half.Height));
            }
          }
          if (!SawPicture) SawPicture = !Black(save);
          save.Save(Path.Combine(Path.Combine(dir, caps[i]), name), Jpg, caps[i] == "screen" ? coarse : fine);
          lock (Rows) Rows.Add(caps[i] + "," + name + "," + (t0 + t).ToString("F1", CultureInfo.InvariantCulture) + "," + phase + "," + take);
        }
        Frames++; rounds++; spent += clock.Elapsed.TotalMilliseconds - now; GrabMs = spent / rounds;
      }
    } catch (Exception e) { Error = e.Message; }
    finally {
      Native.FineTimer(false);
      foreach (Bitmap b in raw) if (b != null) b.Dispose();
      if (half != null) half.Dispose();
    }
  }

  static bool Black(Bitmap b) {
    for (int y = 1; y < 12; y++) for (int x = 1; x < 12; x++) {
      Color c = b.GetPixel(b.Width * x / 12, b.Height * y / 12);
      if (c.R + c.G + c.B > 30) return false;
    }
    return true;
  }

  public static bool Shot(string path) {
    Rectangle b = Screen.PrimaryScreen.Bounds;
    using (Bitmap bmp = new Bitmap(b.Width, b.Height, PixelFormat.Format24bppRgb)) {
      using (Graphics g = Graphics.FromImage(bmp)) g.CopyFromScreen(b.Location, Point.Empty, b.Size);
      bmp.Save(path, ImageFormat.Png);
      return !Black(bmp);
    }
  }
}

// ---------------------------------------------------------------- small json writer

static class Json {
  public static string Str(string s) {
    StringBuilder b = new StringBuilder("\"");
    foreach (char c in s) {
      if (c == '"' || c == '\\') b.Append('\\').Append(c);
      else if (c < 32) b.Append("\\u").Append(((int)c).ToString("x4"));
      else b.Append(c);
    }
    return b.Append('"').ToString();
  }
  public static string Val(object o) {
    if (o == null) return "null";
    if (o is bool) return (bool)o ? "true" : "false";
    if (o is string) return Str((string)o);
    if (o is System.Collections.IEnumerable) {
      List<string> p = new List<string>();
      foreach (object x in (System.Collections.IEnumerable)o) p.Add(Val(x));
      return "[" + string.Join(", ", p.ToArray()) + "]";
    }
    if (o is Raw) return ((Raw)o).Text;
    return Convert.ToString(o, CultureInfo.InvariantCulture);
  }
  public class Raw { public string Text; public Raw(string t) { Text = t; } }
  public static string Obj(params object[] kv) {
    List<string> p = new List<string>();
    for (int i = 0; i < kv.Length; i += 2) p.Add(Str((string)kv[i]) + ": " + Val(kv[i + 1]));
    return "{" + string.Join(", ", p.ToArray()) + "}";
  }
}

// ---------------------------------------------------------------- one run of one test

class Record { public int Step, Take; public string Kind, Label, File = ""; public long Go, End; public bool Void; }

class Runner {
  enum At { Prompt, Baseline, Recording, Counting, Shooting, Over }
  const double BaselineS = 2, MaxOpenS = 300;
  readonly Test test; readonly Overlay ui; readonly string dir; readonly Recorder rec;
  readonly List<Record> records = new List<Record>();
  readonly DateTime started = DateTime.Now; readonly long startTick = Native.Tick();
  readonly string log; readonly long logFrom;
  static readonly UTF8Encoding Utf8 = new UTF8Encoding(false);
  int idx = -1, take; bool counting; At at = At.Over; DateTime since; Record open; string warn = ""; string lastClip = ""; DateTime lastClipAt;
  public bool Active { get { return at != At.Over; } }
  public string Folder { get { return dir; } }
  public bool Complete;
  public event Action Finished;

  public Runner(Test t, Overlay o, string results) {
    test = t; ui = o;
    dir = Path.Combine(results, t.Id.Replace("-", "") + "_" + started.ToString("yyyyMMdd-HHmmss"));
    Directory.CreateDirectory(dir);
    rec = new Recorder(Path.Combine(dir, "frames"));
    log = Program.ClientLog();
    logFrom = log == null ? 0 : new FileInfo(log).Length;
  }

  Step Now { get { return test.Steps[idx]; } }
  static string At3(DateTime d) { return d.ToString("yyyy/MM/dd HH:mm:ss.fff"); }
  void Append(string file, string line) { File.AppendAllText(Path.Combine(dir, file), line + "\n", Utf8); }
  void Event(string what) {
    Append("timeline.jsonl", Json.Obj("tick_ms", Native.Tick(), "time", At3(DateTime.Now), "event", what,
      "step", idx + 1, "label", idx >= 0 && idx < test.Steps.Count ? Now.Label : ""));
  }
  double Secs { get { return (DateTime.Now - since).TotalSeconds; } }

  public void Begin() { Enter(0); }

  void Enter(int i) {
    idx = i; warn = ""; counting = false;
    if (idx >= test.Steps.Count) { Finish(true); return; }
    Step s = Now; Event("step");
    since = DateTime.Now;
    if (s.Verb == "rec" && s.Chained) { StartTake(true); Sound.Say(s.Text); }
    else { at = s.Verb == "wait" ? At.Counting : At.Prompt; Sound.Say(s.Text); }
    Draw();
  }

  void StartTake(bool chained) {
    Step s = Now; take++;
    open = new Record { Step = idx, Take = take, Kind = "rec", Label = s.Label, Go = Native.Tick() };
    records.Add(open);
    rec.Take = take; rec.Phase = chained ? s.Label : s.Label + ".pre";
    if (!chained) { rec.Start(s.Caps, s.Fps); at = At.Baseline; }
    else { at = At.Recording; Event("go"); }
    since = DateTime.Now;
  }

  public void Next() {
    if (at == At.Recording && Now.Seconds == 0) { EndTake(); return; }
    if (at != At.Prompt) return;
    Step s = Now;
    if (s.Verb == "copy") { Warn("Hover it in the game and press Control C."); return; }
    if ((s.Verb == "rec" || s.Verb == "shot") && !Native.GameInFront()) { Warn("Click into the game first, then press F9."); return; }
    Sound.Quiet();
    if (s.Verb == "rec") { StartTake(false); Draw(); return; }
    if (s.Verb == "shot") { at = At.Shooting; Shoot(); return; }
    Sound.Beep(1200, 100); Event("done"); Enter(idx + 1);
  }

  void Shoot() {
    Directory.CreateDirectory(Path.Combine(dir, "screenshots"));
    Record r = new Record { Step = idx, Kind = "shot", Label = Now.Label, Go = Native.Tick(), Take = ++take };
    r.File = "screenshots/" + Safe(Now.Label) + "_" + r.Go + ".png"; r.End = r.Go;
    bool ok = false;
    try { ok = Recorder.Shot(Path.Combine(dir, r.File)); } catch (Exception e) { warn = e.Message; }
    if (!ok) { at = At.Prompt; Warn("That picture came out black. Set the game to borderless window, then press F9 again."); return; }
    records.Add(r); Sound.Beep(1200, 100); Event("shot"); Enter(idx + 1);
  }
  static string Safe(string s) { return Regex.Replace(s, "[^A-Za-z0-9_.-]", "-"); }

  void EndTake() {
    open.End = Native.Tick(); Event("stop");
    bool more = idx + 1 < test.Steps.Count && test.Steps[idx + 1].Chained;
    if (!more) {
      rec.End(); Sound.Beep(660, 250);
      if (rec.Error != "" || (rec.Frames > 0 && !rec.SawPicture)) {
        open.Void = true; at = At.Prompt; ToHead();
        Warn(rec.Error != "" ? "Recording failed: " + rec.Error : "The recording came out black. Set the game to borderless window, then press F9 to try again.");
        rec.Error = ""; return;
      }
    }
    Enter(idx + 1);
  }
  void ToHead() { while (idx > 0 && Now.Chained) idx--; }

  // F10: throw away the step being recorded, or go back one step. Older takes stay on disk, marked void.
  public void Back() {
    if (!Active || at == At.Shooting) return;
    Sound.Beep(440, 150);
    bool recording = at == At.Baseline || at == At.Recording;
    if (recording) { open.End = Native.Tick(); rec.End(); } else if (idx > 0) idx--;
    ToHead();
    foreach (Record r in records) if (r.Step >= idx) r.Void = true;
    Event("back"); Enter(idx);
  }

  public void Clip(string text) {
    if (!Active || !text.StartsWith("Item Class:")) return;       // only text the game copied is ever read or saved
    if (text == lastClip && (DateTime.Now - lastClipAt).TotalMilliseconds < 400) return;
    lastClip = text; lastClipAt = DateTime.Now;
    bool wanted = at == At.Prompt && Now.Verb == "copy";
    bool right = wanted && Regex.IsMatch(text, Now.Match, RegexOptions.IgnoreCase);
    string label = right ? Now.Label : "extra";
    Append("clipboard.jsonl", Json.Obj("time", At3(DateTime.Now), "tick_ms", Native.Tick(), "label", label, "step", idx + 1, "text", text));
    if (right) {
      records.Add(new Record { Step = idx, Kind = "copy", Label = label, Go = Native.Tick(), End = Native.Tick() });
      Sound.Beep(1200, 100); Enter(idx + 1);
    } else if (wanted) Warn("That was a different item. " + Now.Text);
  }

  void Warn(string w) { warn = w; Sound.Say(w); Draw(); }

  // Called about 10 times a second while a test runs.
  public void Poll() {
    if (!Active) return;
    if (at == At.Baseline) {
      if (rec.Paused) { since = DateTime.Now; warn = "Click back into the game"; }
      else {
        warn = "";
        if (Secs >= BaselineS) {
          rec.Phase = Now.Label; at = At.Recording; since = DateTime.Now; open.Go = Native.Tick(); Event("go");
          Sound.Beep(1500, 200);
        }
      }
    } else if (at == At.Recording) {
      warn = rec.Paused ? "Click back into the game" : "";
      double limit = Now.Seconds == 0 ? MaxOpenS : Now.Seconds;
      if (Secs >= limit || rec.Error != "") { EndTake(); return; }
    } else if (at == At.Counting) {
      if (!counting && !Sound.Talking()) { counting = true; since = DateTime.Now; }   // the wait starts once the voice has finished
      if (counting && Secs >= Now.Seconds) { Sound.Beep(660, 250); Enter(idx + 1); return; }
    }
    Draw();
  }

  void Draw() {
    if (!Active) return;
    Step s = Now; string hint; bool live = false;
    switch (at) {
      case At.Baseline: hint = "Get ready, wait for the beep"; break;
      case At.Recording: live = true;
        hint = s.Seconds == 0 ? "GO.  F9 when finished" : "GO.  " + Math.Max(0, Math.Ceiling(s.Seconds - Secs)) + " s left"; break;
      case At.Counting: hint = "Wait " + Math.Max(0, Math.Ceiling(s.Seconds - (counting ? Secs : 0))) + " s"; break;
      default:
        hint = s.Verb == "copy" ? "Ctrl+C on it to carry on" : s.Verb == "shot" ? "F9 takes the picture" : s.Verb == "rec" ? "F9 when ready" : "F9 when done"; break;
    }
    ui.Set("Step " + (idx + 1) + " of " + test.Steps.Count, warn != "" ? warn : s.Text, hint + "     F10 back", live, warn != "");
  }

  public void Stop() { if (Active) { Event("stopped"); Finish(false); } }

  void Finish(bool complete) {
    at = At.Over; Complete = complete;
    if (open != null && open.End == 0) { open.End = Native.Tick(); open.Void = true; }
    rec.End(); Sound.Quiet();
    string trouble = "";
    try { SaveLog(); } catch (Exception e) { trouble += "log: " + e.Message + " "; }
    int shots = 0;
    try { shots = CopyGameShots(); } catch (Exception e) { trouble += "screenshots: " + e.Message + " "; }
    WriteFrameLists();
    List<object> recs = new List<object>();
    foreach (Record r in records)
      recs.Add(new Json.Raw("\n    " + Json.Obj("step", r.Step + 1, "take", r.Take, "kind", r.Kind, "label", r.Label, "go_tick_ms", r.Go, "end_tick_ms", r.End, "file", r.File, "void", r.Void)));
    List<object> areas = new List<object>();
    foreach (string a in Test.Areas) { Rectangle b = Recorder.Area(a); areas.Add(new Json.Raw("\n    " + Json.Obj("name", a, "box", new int[] { b.X, b.Y, b.Width, b.Height }, "scale", a == "screen" ? 0.5 : 1.0))); }
    Rectangle scr = Screen.PrimaryScreen.Bounds;
    File.WriteAllText(Path.Combine(dir, "manifest.json"), Json.Obj("test", test.Id, "title", test.Title, "complete", complete,
      "start_local", At3(started), "stop_local", At3(DateTime.Now), "start_tick_ms", startTick, "screen", scr.Width + "x" + scr.Height,
      "frames", rec.Frames, "slow_frames", rec.SlowFrames, "grab_ms", Math.Round(rec.GrabMs, 1), "game_screenshots", shots,
      "client_txt", log, "trouble", trouble, "areas", areas, "records", recs) + "\n", Utf8);
    if (complete) Sound.Say("All done. Tell Claude."); else Sound.Say("Test stopped.");
    if (Finished != null) Finished();
  }

  // One frames.csv per screen area, without the takes that were redone.
  void WriteFrameLists() {
    HashSet<int> bad = new HashSet<int>();
    foreach (Record r in records) if (r.Void) bad.Add(r.Take);
    Dictionary<string, StringBuilder> all = new Dictionary<string, StringBuilder>();
    lock (rec.Rows) foreach (string row in rec.Rows) {
      string[] p = row.Split(new char[] { ',' }, 2);
      if (bad.Contains(int.Parse(row.Substring(row.LastIndexOf(',') + 1)))) continue;
      StringBuilder b;
      if (!all.TryGetValue(p[0], out b)) all[p[0]] = b = new StringBuilder("frame,ms,phase,take\n");
      b.Append(p[1]).Append('\n');
    }
    foreach (KeyValuePair<string, StringBuilder> k in all)
      File.WriteAllText(Path.Combine(Path.Combine(Path.Combine(dir, "frames"), k.Key), "frames.csv"), k.Value.ToString(), Utf8);
  }

  void SaveLog() {
    if (log == null) return;
    using (FileStream f = new FileStream(log, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete)) {
      if (f.Length <= logFrom) return;
      f.Seek(logFrom, SeekOrigin.Begin);
      using (FileStream o = File.Create(Path.Combine(dir, "client.txt"))) f.CopyTo(o);
    }
  }
  int CopyGameShots() {
    string d = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments), "My Games");
    d = Path.Combine(Path.Combine(d, "Path of Exile 2"), "Screenshots");
    if (!Directory.Exists(d)) return 0;
    int n = 0;
    foreach (string f in Directory.GetFiles(d, "*.png")) if (File.GetLastWriteTime(f) >= started) {
      Directory.CreateDirectory(Path.Combine(dir, "screenshots"));
      File.Copy(f, Path.Combine(Path.Combine(dir, "screenshots"), "f8_" + Path.GetFileName(f)), true); n++;
    }
    return n;
  }
}

// ---------------------------------------------------------------- the box over the game

class Overlay : Form {
  string head = "", body = "", hint = ""; bool live, warn;
  readonly Font small = new Font("Segoe UI", 10f), big = new Font("Segoe UI", 14f, FontStyle.Bold);
  public bool Hidden;

  public Overlay() {
    FormBorderStyle = FormBorderStyle.None; ShowInTaskbar = false; TopMost = true; StartPosition = FormStartPosition.Manual;
    BackColor = Color.FromArgb(18, 18, 22); Opacity = 0.88; DoubleBuffered = true;
    Rectangle b = Screen.PrimaryScreen.Bounds;
    SetBounds(b.Left + 24, b.Top + b.Height * 28 / 100, Math.Min(440, b.Width / 3), 120);
  }
  protected override bool ShowWithoutActivation { get { return true; } }
  // Clicks go through to the game, it never takes focus, and it stays off the taskbar.
  protected override CreateParams CreateParams {
    get { CreateParams p = base.CreateParams; p.ExStyle |= 0x80000 | 0x20 | 0x08000000 | 0x80; return p; }
  }
  protected override void OnHandleCreated(EventArgs e) { base.OnHandleCreated(e); Hidden = Native.HideFromCapture(Handle); }

  public void Set(string h, string b, string t, bool isLive, bool isWarn) {
    if (h == head && b == body && t == hint && isLive == live && isWarn == warn) return;   // redraw only on a change
    head = h; body = b; hint = t; live = isLive; warn = isWarn;
    int tall = TextRenderer.MeasureText(body, big, new Size(Width - 32, 0), TextFormatFlags.WordBreak).Height + 78;
    if (Height != tall) Height = tall;
    Invalidate();
  }
  protected override void OnPaint(PaintEventArgs e) {
    Color accent = live ? Color.FromArgb(90, 220, 120) : warn ? Color.FromArgb(255, 140, 90) : Color.FromArgb(230, 190, 100);
    using (SolidBrush b = new SolidBrush(accent)) e.Graphics.FillRectangle(b, 0, 0, 5, Height);
    TextRenderer.DrawText(e.Graphics, head, small, new Point(16, 10), Color.Gainsboro);
    TextRenderer.DrawText(e.Graphics, body, big, new Rectangle(16, 32, Width - 32, Height - 70), Color.White, TextFormatFlags.WordBreak);
    TextRenderer.DrawText(e.Graphics, hint, small, new Point(16, Height - 30), accent);
  }
}

// ---------------------------------------------------------------- the window with the pool

class MainForm : Form {
  readonly ListView list = new ListView(); readonly TextBox info = new TextBox(); readonly CheckBox voice = new CheckBox();
  readonly Button start = new Button(), next = new Button(), back = new Button(), stop = new Button();
  readonly System.Windows.Forms.Timer timer = new System.Windows.Forms.Timer();
  Overlay overlay; Runner run; bool keys, listening; string seen = "";

  public MainForm() {
    Text = "PoE2 Test Pool"; Font = new Font("Segoe UI", 10f); ClientSize = new Size(900, 740); MinimumSize = new Size(640, 520);
    StartPosition = FormStartPosition.CenterScreen;
    list.View = View.Details; list.FullRowSelect = true; list.MultiSelect = false; list.HideSelection = false; list.Dock = DockStyle.Fill;
    list.Columns.Add("Question", 540); list.Columns.Add("Time", 70); list.Columns.Add("", 150); list.Columns.Add("Id", 80);
    list.SelectedIndexChanged += delegate { ShowInfo(); };
    list.DoubleClick += delegate { StartTest(); };
    list.Resize += delegate { FitColumns(); };
    Panel page = new Panel(); page.Dock = DockStyle.Bottom; page.Height = 430; page.Padding = new Padding(14, 12, 4, 4); page.BackColor = SystemColors.Window; page.Controls.Add(info);
    info.Dock = DockStyle.Fill; info.Multiline = true; info.ReadOnly = true; info.TabStop = false;
    info.ScrollBars = ScrollBars.Vertical; info.BorderStyle = BorderStyle.None; info.BackColor = SystemColors.Window; info.Font = new Font("Segoe UI", 10.5f);
    FlowLayoutPanel bar = new FlowLayoutPanel(); bar.Dock = DockStyle.Bottom; bar.Height = 48; bar.Padding = new Padding(8, 6, 8, 6);
    Add(bar, start, "Start test", delegate { StartTest(); }); Add(bar, next, "Next (F9)", delegate { if (run != null) run.Next(); });
    Add(bar, back, "Back (F10)", delegate { if (run != null) run.Back(); }); Add(bar, stop, "Stop test", delegate { if (run != null) run.Stop(); });
    voice.Text = "Speak the steps"; voice.Checked = true; voice.AutoSize = true; voice.Margin = new Padding(16, 7, 0, 0);
    voice.CheckedChanged += delegate { Sound.Quiet(); Sound.Mute = !voice.Checked; };
    bar.Controls.Add(voice);
    Controls.Add(list); Controls.Add(page); Controls.Add(bar);
    timer.Interval = 100; timer.Tick += delegate { Tick(); };
    Activated += delegate { if (run == null) Fill(); };
    Fill(); Buttons();
    if (Program.RunId != null) Shown += delegate { RunOne(); };
  }
  // --run T-0038: start that test at once and close when it ends (the artifact page starts tests this way).
  void RunOne() {
    foreach (ListViewItem i in list.Items) if (((Test)i.Tag).Id == Program.RunId) { i.Selected = true; StartTest(); }
    if (run == null) { Program.Exit = 4; Close(); }
  }
  static void Add(Control bar, Button b, string text, EventHandler click) {
    b.Text = text; b.AutoSize = true; b.Height = 32; b.Click += click; bar.Controls.Add(b);
  }

  void Fill() {
    string keep = Picked != null ? Picked.Id : null;
    list.BeginUpdate(); list.Items.Clear();
    foreach (Test t in Program.Pool()) {
      ListViewItem i = new ListViewItem(new string[] { t.Error != "" ? "Can't read this test: " + t.Error : t.Title, t.Minutes + " min", State(t), t.Id });
      i.Tag = t; list.Items.Add(i);
      if (t.Id == keep) i.Selected = true;
    }
    list.EndUpdate(); FitColumns();
    if (list.SelectedItems.Count == 0 && list.Items.Count > 0) list.Items[0].Selected = true;
    ShowInfo();
  }
  void FitColumns() { list.Columns[0].Width = Math.Max(200, list.ClientSize.Width - 304); }
  static string State(Test t) {
    if (!Directory.Exists(Program.Results)) return "";
    string best = "";
    foreach (string d in Directory.GetDirectories(Program.Results, t.Id.Replace("-", "") + "_*")) {
      string m = Path.Combine(d, "manifest.json");
      if (File.Exists(m) && File.ReadAllText(m).Contains("\"complete\": true")) return "Done, tell Claude";
      best = "Started";
    }
    return best;
  }
  Test Picked { get { return list.SelectedItems.Count == 0 ? null : (Test)list.SelectedItems[0].Tag; } }

  void ShowInfo() {
    Test t = Picked;
    start.Enabled = run == null && t != null;
    if (t == null) { info.Text = "Nothing to run right now. Claude adds a test here when a build you have picked needs one."; return; }
    string gap = "\r\n\r\n", dot = "\r\n  \u2022 ";
    info.Text = t.Title + gap + "For: " + t.Build + gap + "Why it matters: " + t.Why + gap + "What you do: " + t.Do + " About " + t.Minutes + " min." +
      gap + "You need:" + dot + string.Join(dot, t.Needs.ToArray()) + gap + "What the result means:" + dot + string.Join(dot, t.Means.ToArray()) +
      gap + "Press Start, then go to the game. A box there shows each step. F9 = next, F10 = back or redo.";
  }
  void Buttons() {
    bool on = run != null; list.Enabled = !on; start.Enabled = !on && Picked != null; next.Enabled = back.Enabled = stop.Enabled = on;
  }

  void StartTest() {
    Test t = Picked;
    if (t == null || run != null || t.Error != "") return;
    keys = Native.HotKey(Handle, 1, Keys.F9) & Native.HotKey(Handle, 2, Keys.F10);
    if (!keys && !Program.AnyWindow) {
      Native.DropHotKey(Handle, 1); Native.DropHotKey(Handle, 2);
      MessageBox.Show(this, "Another program is already using F9 or F10. Close it and start again.", Text); return;
    }
    if (!listening) listening = Native.ListenClipboard(Handle);
    seen = Read() ?? "";
    overlay = new Overlay();
    try { run = new Runner(t, overlay, Program.Results); }
    catch (Exception e) { overlay.Dispose(); FreeKeys(); MessageBox.Show(this, "Can't start: " + e.Message, Text); return; }
    run.Finished += delegate { BeginInvoke(new MethodInvoker(Ended)); };
    Buttons(); overlay.Show(); run.Begin(); timer.Start();
    if (keys) WindowState = FormWindowState.Minimized;
  }
  void FreeKeys() { Native.DropHotKey(Handle, 1); Native.DropHotKey(Handle, 2); keys = false; }
  void Ended() {
    timer.Stop(); FreeKeys();
    if (overlay != null) { overlay.Close(); overlay.Dispose(); overlay = null; }
    bool complete = run.Complete; run = null;
    if (Program.RunId != null) {
      Program.Exit = complete ? 0 : 3;
      DateTime wait = DateTime.Now.AddSeconds(6); while (Sound.Talking() && DateTime.Now < wait) Thread.Sleep(50);
      Close(); return;
    }
    Buttons(); Fill();
    GC.Collect();
  }

  int retry;
  void Tick() {
    if (run == null) return;
    if (!listening) { string c = Read(); if (c != null && c != seen) { seen = c; run.Clip(c); } }
    else if (retry > 0) TakeClip();
    if (run != null) run.Poll();
  }
  static string Read() { try { return Clipboard.ContainsText() ? Clipboard.GetText() : ""; } catch { return null; } }
  void TakeClip() {
    string c = Read();
    if (c == null) { retry--; return; }          // the game still holds it, try again on the next tick
    retry = 0; if (run != null) run.Clip(c);
  }

  protected override void WndProc(ref Message m) {
    if (run != null) {
      if (m.Msg == 0x0312) { if (m.WParam.ToInt32() == 1) run.Next(); else run.Back(); }
      else if (m.Msg == 0x031D) { retry = 5; TakeClip(); }
    }
    base.WndProc(ref m);
  }
  protected override void OnFormClosing(FormClosingEventArgs e) { if (run != null) run.Stop(); FreeKeys(); base.OnFormClosing(e); }
}

// ---------------------------------------------------------------- the item recorder

// One list of copied items as a text file: "# title ...", "# saved <time>" once Save was pressed, then every
// item after a line "=== <time>". The page and Claude read the same file.
class ItemList {
  public class Item { public string At, Text; }
  public readonly string File, Title; public readonly List<Item> Items = new List<Item>(); public string Saved = "";
  public ItemList(string file, string title) {
    File = file; Title = title.Replace("\r", " ").Replace("\n", " ").Trim();
    if (!System.IO.File.Exists(file)) return;
    Item now = null; StringBuilder b = new StringBuilder();
    foreach (string line in System.IO.File.ReadAllLines(file, Encoding.UTF8)) {
      if (line.StartsWith("=== ")) { if (now != null) now.Text = b.ToString().Trim(); b.Length = 0; now = new Item { At = line.Substring(4) }; Items.Add(now); }
      else if (now != null) b.Append(line).Append('\n');
      else if (line.StartsWith("# saved ")) Saved = line.Substring(8);
    }
    if (now != null) now.Text = b.ToString().Trim();
  }
  static string Stamp() { return DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ", CultureInfo.InvariantCulture); }
  // Written after every change, so nothing is lost when the PC or the app stops.
  void Write() {
    StringBuilder b = new StringBuilder("# title " + Title + "\n"); if (Saved != "") b.Append("# saved " + Saved + "\n");
    foreach (Item i in Items) b.Append("=== " + i.At + "\n" + i.Text + "\n");
    Directory.CreateDirectory(Path.GetDirectoryName(File));
    string part = File + ".part"; System.IO.File.WriteAllText(part, b.ToString(), new UTF8Encoding(false));
    if (System.IO.File.Exists(File)) System.IO.File.Replace(part, File, null); else System.IO.File.Move(part, File);
  }
  // Where the item is in the list; added says whether it is new.
  public int Add(string text, out bool added) {
    text = text.Replace("\r\n", "\n").Trim(); added = false;
    for (int i = 0; i < Items.Count; i++) if (Items[i].Text == text) return i;
    Items.Add(new Item { At = Stamp(), Text = text }); Saved = ""; added = true; Write(); return Items.Count - 1;
  }
  public void Remove(int i) { Items.RemoveAt(i); Saved = ""; Write(); }
  public void Save() { Saved = Stamp(); Write(); }
  // "Item Class: Boots / Rarity: Unique / Name / Base" as "Name, Base".
  public static string Name(string text) {
    List<string> n = new List<string>();
    foreach (string l in text.Split('\n')) {
      string t = l.Trim(); if (t.StartsWith("----")) break;
      if (t != "" && !t.StartsWith("Item Class:") && !t.StartsWith("Rarity:")) n.Add(t);
    }
    return n.Count == 0 ? "Unnamed item" : string.Join(", ", n.ToArray());
  }
}

// --items <id> --title "Twink gear": a small window on top of the game. Ctrl+C on an item adds it, Save finishes.
class ItemsForm : Form {
  readonly ItemList items; readonly ListBox box = new ListBox(); readonly Label top = new Label();
  readonly Button save = new Button(), drop = new Button(); readonly System.Windows.Forms.Timer timer = new System.Windows.Forms.Timer();
  bool listening; int retry; string seen = "", last = ""; DateTime lastAt;

  public ItemsForm(string id, string title) {
    items = new ItemList(Path.Combine(Path.Combine(Program.Home, "lists"), id + ".txt"), title);
    Text = items.Title; Font = new Font("Segoe UI", 10f); TopMost = true; MaximizeBox = false; StartPosition = FormStartPosition.Manual;
    Rectangle a = Screen.PrimaryScreen.WorkingArea; ClientSize = new Size(360, 380); MinimumSize = new Size(300, 240);
    Location = new Point(a.Left + 24, a.Top + a.Height * 22 / 100);
    top.Dock = DockStyle.Top; top.Height = 76; top.Padding = new Padding(10, 8, 10, 4);
    box.Dock = DockStyle.Fill; box.IntegralHeight = false; box.BorderStyle = BorderStyle.None; box.HorizontalScrollbar = true;
    Panel bar = new Panel(); bar.Dock = DockStyle.Bottom; bar.Height = 52; bar.Padding = new Padding(8);
    save.Text = "Save"; save.Dock = DockStyle.Right; save.Width = 150; save.Font = new Font(Font, FontStyle.Bold); save.Click += delegate { Done(); };
    drop.Text = "Remove"; drop.Dock = DockStyle.Left; drop.Width = 110; drop.Click += delegate { Drop(); };
    bar.Controls.Add(save); bar.Controls.Add(drop); Controls.Add(box); Controls.Add(top); Controls.Add(bar);
    box.SelectedIndexChanged += delegate { drop.Enabled = box.SelectedIndex >= 0; };
    foreach (ItemList.Item i in items.Items) box.Items.Add(ItemList.Name(i.Text));
    Say("Hover an item in the game and press Ctrl+C.");
    timer.Interval = 100; timer.Tick += delegate { Tick(); };
    Shown += delegate { seen = Read() ?? ""; listening = Native.ListenClipboard(Handle); timer.Start(); };
  }
  void Say(string t) {
    int n = box.Items.Count; top.Text = (n == 1 ? "1 item" : n + " items") + "\n" + t; save.Enabled = n > 0; drop.Enabled = box.SelectedIndex >= 0;
  }
  static string Read() { try { return Clipboard.ContainsText() ? Clipboard.GetText() : ""; } catch { return null; } }
  void Tick() {
    if (!listening) { string c = Read(); if (c != null && c != seen) { seen = c; Take(c); } }
    else if (retry > 0) TakeClip();
  }
  void TakeClip() { string c = Read(); if (c == null) { retry--; return; } retry = 0; Take(c); }
  void Take(string text) {
    if (!text.StartsWith("Item Class:")) return;                  // only text the game copied is ever read or saved
    if (text == last && (DateTime.Now - lastAt).TotalMilliseconds < 400) return;
    last = text; lastAt = DateTime.Now;
    bool added; int at;
    try { at = items.Add(text, out added); } catch (Exception e) { Sound.Beep(440, 250); Say("That could not be saved: " + e.Message); return; }
    if (added) box.Items.Add(ItemList.Name(items.Items[at].Text));
    box.SelectedIndex = at; Sound.Beep(added ? 1200 : 440, added ? 100 : 200);
    Say((added ? "Added " : "Already on the list: ") + box.Items[at] + ".");
  }
  void Drop() {
    int i = box.SelectedIndex; if (i < 0) return;
    string name = (string)box.Items[i];
    try { items.Remove(i); } catch (Exception e) { Say("That could not be removed: " + e.Message); return; }
    box.Items.RemoveAt(i); Say("Removed " + name + ".");
  }
  void Done() {
    try { items.Save(); } catch (Exception e) { Say("That could not be saved: " + e.Message); return; }
    Program.Exit = 0; Close();
  }
  protected override void WndProc(ref Message m) {
    if (m.Msg == 0x031D && listening) { retry = 5; TakeClip(); }
    base.WndProc(ref m);
  }
}

// ---------------------------------------------------------------- start

static class Program {
  public static bool AnyWindow;            // --any-window: also record when the game is not in front (for trying it out)
  public static string RunId; public static int Exit;   // 0 finished, 2 already open, 3 stopped early, 4 could not start
  public static readonly string Home = AppDomain.CurrentDomain.BaseDirectory;
  public static readonly string Results = Path.Combine(Home, "results");

  public static List<Test> Pool() {
    List<Test> all = new List<Test>(); string d = Path.Combine(Home, "pool");
    if (Directory.Exists(d)) { string[] f = Directory.GetFiles(d, "*.txt"); Array.Sort(f, StringComparer.OrdinalIgnoreCase); foreach (string p in f) all.Add(Test.Load(p)); }
    all.Sort(delegate(Test a, Test b) { return a.Order != b.Order ? a.Order.CompareTo(b.Order) : string.CompareOrdinal(a.Id, b.Id); });
    return all;
  }
  // client-path.txt next to the app can name another place for the log.
  public static string ClientLog() {
    List<string> c = new List<string>(); string own = Path.Combine(Home, "client-path.txt");
    if (File.Exists(own)) c.Add(File.ReadAllText(own).Trim());
    c.Add(@"C:\Program Files (x86)\Steam\steamapps\common\Path of Exile 2\logs\Client.txt");
    c.Add(@"C:\Program Files (x86)\Grinding Gear Games\Path of Exile 2\logs\Client.txt");
    foreach (string p in c) if (p != "" && File.Exists(p)) return p;
    return null;
  }

  static string Arg(string[] args, string name) { int at = Array.IndexOf(args, name); return at >= 0 && at + 1 < args.Length ? args[at + 1] : null; }

  [STAThread]
  static int Main(string[] args) {
    AnyWindow = Array.IndexOf(args, "--any-window") >= 0;
    RunId = Arg(args, "--run"); string list = Arg(args, "--items");
    if (list != null && !Regex.IsMatch(list, "^[a-z0-9-]{1,60}$")) return 4;
    Native.DpiAware(); Application.EnableVisualStyles();
    if (Array.IndexOf(args, "--check") >= 0) return Check(false);
    if (Array.IndexOf(args, "--selftest") >= 0) { AnyWindow = true; return Check(true); }
    bool first;
    using (Mutex one = new Mutex(true, "PoE2TestPool", out first)) {
      if (!first) return RunId == null && list == null ? 0 : 2;
      Sound.Init();
      if (list != null) { Exit = 3; Application.Run(new ItemsForm(list, Arg(args, "--title") ?? list)); }   // 3 until Save is pressed
      else Application.Run(new MainForm());
    }
    return Exit;
  }

  // --check reads every test file; --selftest also tries each Windows feature and times the
  // recorder, then deletes the pictures it took. Both write their findings to selftest.json.
  static int Check(bool full) {
    List<object> bad = new List<object>(); int n = 0, steps = 0;
    foreach (Test t in Pool()) { n++; steps += t.Steps.Count; if (t.Error != "") bad.Add(Path.GetFileName(t.File) + ": " + t.Error); }
    string more = "";
    if (full) {
      using (Form f = new Form()) {
        IntPtr h = f.Handle;
        bool k9 = Native.HotKey(h, 1, Keys.F9), k10 = Native.HotKey(h, 2, Keys.F10);
        Native.DropHotKey(h, 1); Native.DropHotKey(h, 2);
        Overlay o = new Overlay(); o.Set("Self test", "This box closes by itself.", "", false, false); o.Show(); Application.DoEvents();
        string tmp = Path.Combine(Path.GetTempPath(), "poe2-test-pool-selftest");
        List<object> speed = new List<object>(); bool picture = false;
        foreach (string set in new string[] { "mana@20", "life,mana,boss,buffs@20", "screen@30" }) {
          string[] p = set.Split('@'); Recorder r = new Recorder(tmp);
          TimeSpan cpu = Process.GetCurrentProcess().TotalProcessorTime;
          r.Start(p[0].Split(','), double.Parse(p[1])); Thread.Sleep(3000); r.End(); picture |= r.SawPicture;
          speed.Add(new Json.Raw(Json.Obj("areas", set, "frames_in_3s", r.Frames, "slow", r.SlowFrames, "grab_ms", Math.Round(r.GrabMs, 1),
            "one_core_percent", Math.Round((Process.GetCurrentProcess().TotalProcessorTime - cpu).TotalMilliseconds / 30, 1), "error", r.Error)));
        }
        if (Directory.Exists(tmp)) Directory.Delete(tmp, true);
        bool hidden = o.Hidden; o.Close();
        more = ", " + Json.Obj("f9_free", k9, "f10_free", k10, "clipboard_listener", Native.ListenClipboard(h), "box_hidden_from_recording", hidden,
          "voice", Sound.Init(), "client_txt", ClientLog(), "screen", Screen.PrimaryScreen.Bounds.Width + "x" + Screen.PrimaryScreen.Bounds.Height,
          "picture_not_black", picture, "memory_mb", Process.GetCurrentProcess().WorkingSet64 / 1048576, "speed", speed).TrimStart('{').TrimEnd('}');
      }
    }
    File.WriteAllText(Path.Combine(Home, "selftest.json"), "{" + Json.Obj("tests", n, "steps", steps, "bad", bad).TrimStart('{').TrimEnd('}') + more + "}\n");
    return bad.Count == 0 && n > 0 ? 0 : 1;
  }
}
