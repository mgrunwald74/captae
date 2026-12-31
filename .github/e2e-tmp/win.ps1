[Console]::OutputEncoding = [Text.Encoding]::UTF8
$ErrorActionPreference = 'Continue'
Add-Type -AssemblyName System.Windows.Forms,System.Drawing,UIAutomationClient,UIAutomationTypes
Add-Type @'
using System; using System.Text; using System.Runtime.InteropServices;
public static class W {
  public delegate bool P(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] public static extern bool EnumWindows(P p, IntPtr l);
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr h);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetClassName(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint x, uint y, uint d, IntPtr e);
  public static string All(uint pid) { var o = new StringBuilder(); EnumWindows((h,l)=>{ uint p; GetWindowThreadProcessId(h, out p); if (p==pid) { var c=new StringBuilder(200); GetClassName(h,c,200); var t=new StringBuilder(200); GetWindowText(h,t,200); o.AppendLine(h+"|"+c+"|"+t+"|"+(IsWindowVisible(h)?"看得见":"藏着")+(IsIconic(h)?"|最小化":"")); } return true; }, IntPtr.Zero); return o.ToString(); }
}
'@
$S = "$pwd\shots"; $env:CAPTAE_HOME = 'C:\tt'; $env:CAPTAE_LOG = 'info'; $env:CAPTAE_TEST_NO_CLIPBOARD = '1'
New-Item -Force -ItemType Directory C:\tt\data | Out-Null
'{"autoUpdate":false,"appAutoUpdate":false,"language":"zh-CN","clipboard":false}' | Set-Content -Encoding ascii C:\tt\data\settings.json
$exe = "$pwd\target\debug\captae-desktop.exe"; $script:n = 0
function Shot($t) { $script:n++; $b=[Windows.Forms.SystemInformation]::VirtualScreen; $m=New-Object Drawing.Bitmap $b.Width,$b.Height; $g=[Drawing.Graphics]::FromImage($m); $g.CopyFromScreen(0,0,0,0,$m.Size); $m.Save("$S\$('{0:d2}' -f $script:n)-$t.png") }
function Js($c, $w = 1500) { [IO.File]::WriteAllText('C:\tt\data\eval.js', $c); Start-Sleep -Milliseconds $w }
function Start-App($a) { $q = @{FilePath=$exe; PassThru=$true; RedirectStandardError="$S\app$($script:n).log"}; if ($a) { $q.ArgumentList = $a }; $script:p = Start-Process @q; Start-Sleep 10 }
function Main { ([W]::All($p.Id) -split "`r?`n" | ? { $_ -match '\|Captae\|' }) -join ' ; ' }
function Alive { -not (Get-Process -Id $p.Id -EA SilentlyContinue).HasExited -and (Get-Process -Id $p.Id -EA SilentlyContinue) -ne $null }
function Say($t) { "== $t`: 主窗口 [$(Main)] 进程在=$(Alive) control=$(Test-Path C:\tt\data\control.json)" }
function Click($el) { $r=$el.Current.BoundingRectangle; [W]::SetCursorPos([int]($r.X+$r.Width/2),[int]($r.Y+$r.Height/2)) | Out-Null; Start-Sleep -Milliseconds 300 }
function Mouse($down,$up) { [W]::mouse_event($down,0,0,0,[IntPtr]::Zero); [W]::mouse_event($up,0,0,0,[IntPtr]::Zero); Start-Sleep -Milliseconds 1500 }
# 从任务栏、溢出的小窗口里按名字找
function Find($re) { $root=[Windows.Automation.AutomationElement]::RootElement; foreach($w in $root.FindAll('Children',[Windows.Automation.Condition]::TrueCondition)) { if ($w.Current.ClassName -notmatch 'Shell_TrayWnd|Overflow|#32768') { continue }; foreach($e in $w.FindAll('Descendants',[Windows.Automation.Condition]::TrueCondition)) { if ($e.Current.Name -match $re) { return $e } } } }
function Tray { $e = Find '^Captae'; if (-not $e -or $e.Current.BoundingRectangle.Width -lt 1) { $c = Find 'hidden icons|Show Hidden|隐藏的图标'; if ($c) { Click $c; Mouse 2 4; $e = Find '^Captae' } }; $e }
$clickClose = "document.querySelector('.cp-wc-btn[data-kind=close]').click()"
function Pick($t) { Js "[...document.querySelectorAll('dialog[open] button')].find(b=>b.textContent.trim()===decodeURIComponent('$([uri]::EscapeDataString($t))')).click()" 2000 }

Start-App; Js "localStorage.setItem('captae3:onboarded','true'); location.reload()" 5000
Say '打开'
Js $clickClose; Shot 'ask'; Say '点了关闭，在问'
Pick '留在后台'; Shot 'hidden'; Say '留在后台'
"设置：" + (Select-String -Path C:\tt\data\settings.json -Pattern 'onClose').Line
$e = Tray; Shot 'tray'; if ($e) { "托盘图标：$($e.Current.Name) $($e.Current.BoundingRectangle)"; Click $e; Mouse 2 4; Shot 'after-left'; Say '左键点图标' } else { '没找到托盘图标' }
"前台是 Captae 吗：" + ([W]::All($p.Id) -match "^$([W]::GetForegroundWindow())\|" -or (Main) -match [W]::GetForegroundWindow())
# Alt+F4、任务栏里的关闭都是 WM_CLOSE
$p.Refresh(); "WM_CLOSE：" + $p.CloseMainWindow(); Start-Sleep 2; Say '系统的关闭（不再问）'
$e = Tray; if ($e) { Click $e; Mouse 8 16; Shot 'menu'; $m = Find '退出 Captae'; if ($m) { Click $m; Mouse 2 4; Start-Sleep 3 } else { '菜单里没找到退出' } }; Say '右键菜单退出'
if (Alive) { $p.Kill(); Start-Sleep 1 }

(Get-Content C:\tt\data\settings.json -Raw -Encoding UTF8) -replace '"onClose": "background"','"onClose": ""' | Set-Content -Encoding UTF8 C:\tt\s.json; [IO.File]::WriteAllText('C:\tt\data\settings.json', (Get-Content C:\tt\s.json -Raw -Encoding UTF8))
Start-App '--background'; Say '带 --background 启动'; $e = Tray; "托盘图标：" + [bool]$e; Shot 'background'
if ($e) { Click $e; Mouse 2 4 }; Say '点图标打开'; Start-Sleep 1; "打开以后图标还在吗：" + [bool](Find '^Captae$')
$p.Refresh(); $null = $p.CloseMainWindow(); Start-Sleep 2; Shot 'ask-sys'; Say '系统的关闭（先问）'
$null = $p.CloseMainWindow(); Start-Sleep 4; Say '问着时又关一次'
Get-Content "$S\app*.log" -Encoding UTF8 | Select-String 'panic|tray|WARN'
