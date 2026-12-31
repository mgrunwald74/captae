S=$PWD/shots; export H=/tmp/tt; mkdir -p $H/data; n=0
echo '{"autoUpdate":false,"appAutoUpdate":false,"language":"zh-CN","clipboard":false}' > $H/data/settings.json
A=/tmp/CaptaeTray.app; mkdir -p $A/Contents/MacOS; cp target/debug/captae-desktop $A/Contents/MacOS/captae-desktop
cat > $A/Contents/Info.plist <<P
<?xml version="1.0" encoding="UTF-8"?><!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict><key>CFBundleIdentifier</key><string>app.captae.traytest</string><key>CFBundleName</key><string>CaptaeTray</string><key>CFBundleExecutable</key><string>captae-desktop</string><key>CFBundlePackageType</key><string>APPL</string><key>NSHighResolutionCapable</key><true/></dict></plist>
P
codesign -s - -f $A 2>&1 | tail -1
cat > /tmp/wins.swift <<'W'
import CoreGraphics
let l = CGWindowListCopyWindowInfo([.optionAll], kCGNullWindowID) as! [[String: Any]]
for w in l where (w["kCGWindowOwnerName"] as? String ?? "").hasPrefix("Captae") { let b = w["kCGWindowBounds"] as! [String: Any]; if (b["Height"] as! Double) > 300 { print("onscreen=\(w["kCGWindowIsOnscreen"] ?? 0)", b["Width"]!, b["Height"]!, terminator: "; ") } }
W
swiftc -O /tmp/wins.swift -o /tmp/wins
shot(){ n=$((n+1)); screencapture -x "$S/$(printf %02d $n)-$1.png"; }
js(){ printf '%s' "$1" > $H/data/eval.js; sleep ${2:-1.5}; }
say(){ echo "== $1: 窗口 [$(/tmp/wins)] 进程=$(pgrep -x captae-desktop | wc -l | tr -d ' ') control=$(ls $H/data/control.json 2>/dev/null)"; }
up(){ open -n --env CAPTAE_HOME=$H --env CAPTAE_LOG=info --env CAPTAE_TEST_NO_CLIPBOARD=1 --stderr $S/app$n.log $A "$@"; sleep 9; }
pick(){ js "[...document.querySelectorAll('dialog[open] button')].find(b=>b.textContent.trim()==='$1').click()" 2; }
close(){ osascript -e 'tell application "System Events" to tell process "captae-desktop" to click (first button of window 1 whose subrole is "AXCloseButton")' 2>&1 | tail -1; sleep 1.5; }
up; js "localStorage.setItem('captae3:onboarded','true'); location.reload()" 5; say 打开
echo "点红灯：$(close)"; shot ask; say 在问
pick 留在后台; shot hidden; say 留在后台; grep onClose $H/data/settings.json
open -a $A; sleep 2; shot reopen; say 点程序坞图标（reopen 事件）
osascript -e 'tell application "System Events" to keystroke "w" using command down'; sleep 2; say '⌘W（不再问）'
open -a $A; sleep 2; say 再打开
osascript -e 'tell application "System Events" to tell process "captae-desktop" to set value of attribute "AXFullScreen" of window 1 to true'; sleep 3; shot fullscreen; say 全屏
js "window.__TAURI_INTERNALS__.invoke('window_ctl',{action:'close'})" 4; shot fullscreen-closed; say 全屏时关
open -a $A; sleep 2; shot fullscreen-reopen; say 再打开
js "window.__TAURI_INTERNALS__.invoke('window_ctl',{action:'close'})" 2; osascript -e 'tell application id "app.captae.traytest" to quit'; sleep 3; say 藏着时正常退出
sed -i '' 's/"onClose": "background"/"onClose": ""/' $H/data/settings.json
up --args --background; say 带--background启动; open -a $A; sleep 2; say 点程序坞图标
js "window.__TAURI_INTERNALS__.invoke('window_ctl',{action:'close'})" 2; pick '退出 Captae'; sleep 2; say 选退出; grep onClose $H/data/settings.json
grep -hi "panic\|tray" $S/app*.log
