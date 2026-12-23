<#
  PoE2 test capture (P-test-lab). Runs on Windows PowerShell 5.1, nothing to install.

  It only reads things the game already writes or shows, the same channels
  Exiled Exchange 2 and Exile UI use:
    - Client.txt (the game's own log): the lines written during the run
    - the clipboard: item/gem text the game copies when you press Ctrl+C
      (or Ctrl+Alt+C) over it; this script never presses keys
    - F8 screenshots the game saves, and Game Bar recordings made during the run
    - optional: small screen regions (mana number, boss bar) grabbed like a
      screen recorder does
  It never opens the game process or reads its memory (decision 0011).

  Usage (start-test.cmd does this for you):
    capture.ps1 -Name lich-01-C1 [-Seconds 120] [-Fps 0]
  Stop: press Enter in this window (or wait -Seconds).
  Output: %USERPROFILE%\Videos\poe2-tests\<Name>_<yyyyMMdd-HHmmss>\
#>
param(
  [string]$Name = "",
  [int]$Seconds = 0,
  [double]$Fps = 0,
  [string]$ClientTxt = "C:\Program Files (x86)\Steam\steamapps\common\Path of Exile 2\logs\Client.txt",
  [string]$GameDocs = "$env:USERPROFILE\OneDrive\Documents\My Games\Path of Exile 2",
  [string]$Regions = (Join-Path $PSScriptRoot "regions.json"),
  [string]$OutRoot = "$env:USERPROFILE\Videos\poe2-tests"
)
$ErrorActionPreference = "Stop"
# Same millisecond clock as the 2nd column of Client.txt (GetTickCount, unsigned)
function Get-Tick { return ([int64][Environment]::TickCount + 4294967296) % 4294967296 }
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

if (-not $Name) { $Name = Read-Host "Test and run label (e.g. lich-01-C1)" }
$Name = ($Name -replace '[^A-Za-z0-9_.-]', '-')
if (-not (Test-Path $GameDocs)) { $GameDocs = "$env:USERPROFILE\Documents\My Games\Path of Exile 2" }
if (-not (Test-Path $ClientTxt)) {
  $alt = "C:\Program Files (x86)\Grinding Gear Games\Path of Exile 2\logs\Client.txt"
  if (Test-Path $alt) { $ClientTxt = $alt } else { Write-Warning "Client.txt not found: log lines will not be saved." }
}

$start = Get-Date
$dir = Join-Path $OutRoot ("{0}_{1}" -f $Name, $start.ToString("yyyyMMdd-HHmmss"))
New-Item -ItemType Directory -Force -Path $dir | Out-Null
$utf8 = New-Object System.Text.UTF8Encoding($false)

$logStart = 0
if (Test-Path $ClientTxt) { $logStart = (Get-Item $ClientTxt).Length }
$tick0 = (Get-Tick)

# Optional region capture
$regionList = @()
if ($Fps -gt 0 -and (Test-Path $Regions)) {
  $rj = Get-Content $Regions -Raw | ConvertFrom-Json
  foreach ($p in $rj.regions.PSObject.Properties) {
    $r = $p.Value
    if ($r.capture -eq $true -and ($r.x -is [int] -or $r.x -is [long])) {
      $sub = Join-Path $dir ("frames\" + $p.Name)
      New-Item -ItemType Directory -Force -Path $sub | Out-Null
      $regionList += [pscustomobject]@{ name = $p.Name; x = [int]$r.x; y = [int]$r.y; w = [int]$r.w; h = [int]$r.h; dir = $sub }
    }
  }
  if ($regionList.Count -eq 0) { Write-Warning "No calibrated regions with capture=true in $Regions; region capture off." }
}

$screen = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
Write-Host ""
Write-Host "Capturing '$Name' to $dir" -ForegroundColor Green
Write-Host "  Client.txt lines, clipboard copies (Ctrl+C on an item or gem), F8 screenshots, Game Bar clips."
if ($regionList.Count) { Write-Host ("  Regions at {0} fps: {1}" -f $Fps, (($regionList | ForEach-Object { $_.name }) -join ", ")) }
Write-Host "  Press F8 in game at each step the protocol marks. Press Enter HERE to stop." -ForegroundColor Yellow

$clipFile = Join-Path $dir "clipboard.jsonl"
$lastClip = ""
try { $lastClip = [System.Windows.Forms.Clipboard]::GetText() } catch { }
$interval = 150
if ($Fps -gt 0) { $interval = [int][Math]::Max(15, 1000 / $Fps) }
$frames = 0
$lastClipCheck = [DateTime]::MinValue

while ($true) {
  if ([Console]::KeyAvailable) {
    $k = [Console]::ReadKey($true)
    if ($k.Key -eq "Enter") { break }
  }
  if ($Seconds -gt 0 -and ((Get-Date) - $start).TotalSeconds -ge $Seconds) { break }

  $now = Get-Date
  if (($now - $lastClipCheck).TotalMilliseconds -ge 150) {
    $lastClipCheck = $now
    try {
      $c = [System.Windows.Forms.Clipboard]::GetText()
      if ($c -and $c -ne $lastClip) {
        $lastClip = $c
        $rec = [ordered]@{ time = $now.ToString("yyyy/MM/dd HH:mm:ss.fff"); tick_ms = (Get-Tick); text = $c }
        [System.IO.File]::AppendAllText($clipFile, (ConvertTo-Json $rec -Compress) + "`n", $utf8)
        Write-Host ("  clipboard: " + ((($c -split "`n") | Select-Object -First 2) -join " | "))
      }
    } catch { }
  }

  foreach ($r in $regionList) {
    $bmp = New-Object System.Drawing.Bitmap($r.w, $r.h)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.CopyFromScreen($r.x, $r.y, 0, 0, $bmp.Size)
    $t = (Get-Tick)
    $bmp.Save((Join-Path $r.dir ("{0}.png" -f $t)), [System.Drawing.Imaging.ImageFormat]::Png)
    $g.Dispose(); $bmp.Dispose()
    $frames++
  }
  Start-Sleep -Milliseconds $interval
}

$stop = Get-Date
Write-Host "Stopping, collecting files..."

# Client.txt lines written during the run
if (Test-Path $ClientTxt) {
  $fs = [System.IO.File]::Open($ClientTxt, "Open", "Read", "ReadWrite")
  $len = $fs.Length - $logStart
  if ($len -gt 0) {
    $fs.Seek($logStart, "Begin") | Out-Null
    $buf = New-Object byte[] $len
    $read = $fs.Read($buf, 0, $len)
    if ($read -lt $len) { [Array]::Resize([ref]$buf, $read) }
    [System.IO.File]::WriteAllBytes((Join-Path $dir "client.txt"), $buf)
  }
  $fs.Close()
}

# F8 screenshots taken during the run
$shotDir = Join-Path $GameDocs "Screenshots"
$shots = @()
if (Test-Path $shotDir) {
  $shots = Get-ChildItem $shotDir -Filter *.png | Where-Object { $_.LastWriteTime -ge $start.AddSeconds(-1) }
  if ($shots) {
    New-Item -ItemType Directory -Force -Path (Join-Path $dir "screenshots") | Out-Null
    foreach ($s in $shots) { Copy-Item $s.FullName (Join-Path $dir "screenshots") }
  }
}

# Game Bar recordings that finished during the run (moved into the session)
$capDir = "$env:USERPROFILE\Videos\Captures"
$videos = @()
if (Test-Path $capDir) {
  $videos = Get-ChildItem $capDir -Filter *.mp4 | Where-Object { $_.LastWriteTime -ge $start }
  foreach ($v in $videos) { Move-Item $v.FullName $dir }
}

$cfg = @{}
$ini = Join-Path $GameDocs "poe2_production_Config.ini"
if (Test-Path $ini) {
  foreach ($line in Get-Content $ini) {
    if ($line -match '^(resolution_width|resolution_height|fullscreen|borderless_windowed_fullscreen|show_life_levels|language)=(.*)$') { $cfg[$matches[1]] = $matches[2] }
  }
}

$manifest = [ordered]@{
  name = $Name
  start_local = $start.ToString("yyyy/MM/dd HH:mm:ss.fff")
  stop_local = $stop.ToString("yyyy/MM/dd HH:mm:ss.fff")
  start_tick_ms = $tick0
  seconds = [Math]::Round(($stop - $start).TotalSeconds, 1)
  screen = "{0}x{1}" -f $screen.Width, $screen.Height
  game_config = $cfg
  client_txt = $ClientTxt
  region_fps = $Fps
  regions = @($regionList | ForEach-Object { $_.name })
  region_frames = $frames
  screenshots = @($shots | ForEach-Object { $_.Name })
  videos = @($videos | ForEach-Object { $_.Name })
}
[System.IO.File]::WriteAllText((Join-Path $dir "manifest.json"), (ConvertTo-Json $manifest -Depth 4), $utf8)

Write-Host ""
Write-Host ("Done: {0} s, {1} screenshots, {2} videos, {3} region frames." -f $manifest.seconds, $shots.Count, $videos.Count, $frames) -ForegroundColor Green
Write-Host "Folder: $dir"
Write-Host "Tell Claude the run is done; it reads this folder itself."
Read-Host "Press Enter to close"
