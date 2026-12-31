# 1.2.0 候选版真窗口测试（三个系统同一份）。用法：t.py <桌面端程序> <ffmpeg 所在文件夹或 -> <输出目录> [old|new]（old：只在旧版里下一条；new：接着旧版的数据测）
# Windows 用安装包装好的正式版，经 WebView2 调试端口；macOS、Linux 用调试版，经 <CAPTAE_HOME>/data/eval.js
import json, os, re, shutil, subprocess, sys, threading, time, traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
for s in (sys.stdout, sys.stderr): s.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
EXE, FFD, OUT = sys.argv[1], sys.argv[2], Path(sys.argv[3]).resolve(); OUT.mkdir(parents=True, exist_ok=True)
WIN, MAC = os.name == "nt", sys.platform == "darwin"; x = ".exe" if WIN else ""
FF, FP = [(str(Path(FFD) / (n + x)) if FFD != "-" else n) for n in ("ffmpeg", "ffprobe")]
HOME = Path("C:/tt" if WIN else "/tmp/tt"); MODE = (sys.argv[4:] or [""])[0]
if MODE != "new": shutil.rmtree(HOME, ignore_errors=True)
DATA = HOME / "data"; DATA.mkdir(parents=True, exist_ok=True)
M = HOME / "media"; M.mkdir(exist_ok=True); SAVE = HOME / "save"; SAVE.mkdir(exist_ok=True); PICK = HOME / "picked"; PICK.mkdir(exist_ok=True)
PORT = 18780; U = f"http://127.0.0.1:{PORT}/"
RES = []; n = 0
def ok(name, good, info=""):
    RES.append(good); print("✓" if good else "✗✗", name, "|", (info if isinstance(info, str) else json.dumps(info, ensure_ascii=False, default=str))[:600])
def run(*a, **k): return subprocess.run([str(i) for i in a], capture_output=True, timeout=90, **k)
def ps(c): r = run("powershell", "-NoProfile", "-Command", c, env={a: b for a, b in os.environ.items() if a.upper() != "PSMODULEPATH"}); return (r.stdout + r.stderr).decode("utf-8", "replace").strip()
def osa(c): r = run("osascript", "-e", c); return (r.stdout + r.stderr).decode().strip()
def shot(name):
    global n; n += 1; f = OUT / f"{n:02d}-{name}.png"
    if WIN: from PIL import ImageGrab; ImageGrab.grab().save(f)
    elif MAC: run("screencapture", "-x", f)
    else: run("import", "-window", "root", f)

# ---- 本机网站
class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def do_HEAD(self): self.go(False)
    def do_GET(self): self.go(True)
    def go(self, body):
        p = self.path.split("?")[0].lstrip("/"); f = M / p
        if not f.is_file(): self.send_response(404); self.send_header("Content-Length", "0"); self.end_headers(); return
        size = f.stat().st_size; a, b = 0, size - 1; m = re.match(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
        if m: a = int(m[1]); b = min(int(m[2] or b), b)
        t = {".mp4": "video/mp4", ".m3u8": "application/vnd.apple.mpegurl", ".ts": "video/mp2t", ".xml": "application/rss+xml", ".html": "text/html; charset=utf-8"}.get(f.suffix, "application/octet-stream")
        self.send_response(206 if m else 200); self.send_header("Content-Type", t); self.send_header("Accept-Ranges", "bytes")
        if m: self.send_header("Content-Range", f"bytes {a}-{b}/{size}")
        self.send_header("Content-Length", str(b - a + 1)); self.end_headers()
        if body:
            with open(f, "rb") as h:
                h.seek(a); left = b - a + 1
                try:
                    while left > 0:
                        d = h.read(min(32768, left)); left -= len(d); self.wfile.write(d)
                        if "slow" in p: time.sleep(0.06)
                except OSError: pass
def media():
    def mk(name, sec, size="640x360", *more): r = run(FF, "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=size={size}:rate=15", "-f", "lavfi", "-i", "sine=frequency=500", "-t", sec, "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", *more, M / name); assert r.returncode == 0, r.stderr[-400:]
    for i in "abcde": mk(f"clip-{i}.mp4", 4, "640x360", "-movflags", "+faststart")
    mk("slow.mp4", 8, "1280x720", "-b:v", "9M", "-minrate", "9M", "-maxrate", "9M", "-bufsize", "9M", "-movflags", "+faststart", "-x264-params", "nal-hrd=cbr")
    for q, s in (("360", "640x360"), ("720", "1280x720")): mk(f"v{q}.m3u8", 6, s, "-hls_time", "2", "-hls_playlist_type", "vod", "-hls_segment_filename", str(M / f"v{q}-%d.ts"))
    (M / "master.m3u8").write_text("#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=800000,RESOLUTION=640x360,CODECS=\"avc1.42c01e,mp4a.40.2\"\nv360.m3u8\n#EXT-X-STREAM-INF:BANDWIDTH=2500000,RESOLUTION=1280x720,CODECS=\"avc1.42c01f,mp4a.40.2\"\nv720.m3u8\n")
    (M / "page.html").write_text(f'<html><head><title>有几档的视频</title></head><body><video><source src="{U}master.m3u8" type="application/x-mpegURL"></video></body></html>', encoding="utf-8")
    it = "".join(f"<item><title>第 {i} 课</title><link>{U}clip-{c}.mp4</link><enclosure url=\"{U}clip-{c}.mp4\" type=\"video/mp4\" length=\"1\"/><guid>{c}</guid></item>" for i, c in ((1, "c"), (2, "d"), (3, "e")))
    (M / "course.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>一套课</title>{it}</channel></rss>', encoding="utf-8")
    threading.Thread(target=ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever, daemon=True).start()

# ---- Captae
class App:
    k = 0; p = None; ws = None
    def start(self, *args):
        self.k += 1; self.log = OUT / f"app-{self.k}.log"; e = dict(os.environ, CAPTAE_HOME=str(HOME), CAPTAE_LOG="info", CAPTAE_TEST_NO_CLIPBOARD="1", CAPTAE_TEST_PLAYER_AO="null", WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS="--remote-debugging-port=9333 --remote-allow-origins=*")
        self.p = subprocess.Popen([EXE, *args], env=e, stdout=open(self.log, "ab"), stderr=subprocess.STDOUT)
        if WIN:
            import urllib.request, websocket
            for _ in range(60):
                time.sleep(1)
                try: url = [t for t in json.load(urllib.request.urlopen("http://127.0.0.1:9333/json", timeout=2)) if t["type"] == "page"][0]["webSocketDebuggerUrl"]; break
                except Exception: url = None
            if not url: print(ps("(Get-CimInstance Win32_Process -Filter \"Name='msedgewebview2.exe'\" | select -First 1).CommandLine; netstat -ano | findstr 9333"))
            assert url, "窗口没有起来"; self.ws = websocket.create_connection(url, timeout=60)
        else: time.sleep(4)
        for _ in range(20):
            try:
                if self.ev("return !!document.querySelector('.cp-nav')", 6): break
            except Exception: time.sleep(1)
        time.sleep(1.5)
    def ev(self, js, sec=20):
        self.k2 = getattr(self, "k2", 0) + 1; tag = f"E2E{self.k2}"
        body = "(async()=>{const invoke=window.__TAURI_INTERNALS__.invoke,sleep=t=>new Promise(r=>setTimeout(r,t)),vis=e=>e.getClientRects().length>0,btn=(re,root)=>[...(root||document).querySelectorAll('button,[role=menuitem],[role=menuitemradio],[role=option],[role=radio],label')].filter(vis).find(b=>re.test((b.innerText||'').trim())||re.test(b.getAttribute('aria-label')||''));" + js + "})()"
        if WIN:
            self.ws.send(json.dumps({"id": self.k2, "method": "Runtime.evaluate", "params": {"expression": body, "returnByValue": True, "awaitPromise": True}}))
            while True:
                m = json.loads(self.ws.recv())
                if m.get("id") == self.k2:
                    r = m.get("result", {})
                    if "exceptionDetails" in r: raise RuntimeError(json.dumps(r["exceptionDetails"], ensure_ascii=False)[:500])
                    return r.get("result", {}).get("value")
        f = DATA / "eval.tmp"; f.write_text("(async()=>{let r;try{r=await " + body + "}catch(e){r={__err:String(e&&e.message||e)}}window.__TAURI_INTERNALS__.invoke('js_log',{level:'info',msg:'" + tag + "<<'+JSON.stringify(r===undefined?null:r)+'>>'})})()", encoding="utf-8"); f.replace(DATA / "eval.js")
        t = time.time()
        while time.time() - t < sec:
            time.sleep(.2); m = re.search(tag + r"<<(.*?)>>", self.log.read_text(encoding="utf-8", errors="replace"), re.S)
            if m:
                r = json.loads(m[1])
                if isinstance(r, dict) and "__err" in r: raise RuntimeError(r["__err"])
                return r
        raise TimeoutError("页面没有回话：" + js[:90])
    def set(self, **p): self.ev(f"await invoke('set_settings',{{patch:{json.dumps(p)}}})")
    def jobs(self): return self.ev("return (await invoke('boot')).jobs.map(j=>({id:j.id,state:j.state,title:j.title,path:j.path,ask:j.askDir||j.ask_dir,fail:j.fail,entries:(j.entries||[]).map(e=>e.id),w:j.width,h:j.height,phase:j.phase}))")
    def add(self, url, **k):
        return self.ev(f"const j=await invoke('add_job',{{req:{json.dumps(dict(url=url, origin='ui', **k), ensure_ascii=False)}}});return j.id")
    def job(self, i): return next((j for j in self.jobs() if j["id"] == i), None)
    def until(self, i, f, sec=60):
        t = time.time(); j = None
        while time.time() - t < sec:
            j = self.job(i)
            if f(j): return j
            time.sleep(.7)
        return j
    def alive(self): return self.p.poll() is None
def done(j): return j is None or j["state"] in ("done", "error", "failed", "cancelled")
def key(*seq):
    """往前台窗口打字。每一项：文字，或者 ('组合键',)"""
    for s in seq:
        combo = isinstance(s, tuple); s = s[0] if combo else s
        if WIN:
            import pyautogui
            if combo: pyautogui.hotkey(*s.split("+"))
            else: pyautogui.typewrite(s, interval=.02)
        elif MAC:
            if combo:
                *mod, k = s.split("+"); c = {"enter": 36, "esc": 53, "g": 5, "w": 13}[k]; u = " using {" + ", ".join({"cmd": "command down", "shift": "shift down"}[m] for m in mod) + "}" if mod else ""
                r = osa(f'tell application "System Events" to key code {c}{u}')
            else: r = osa(f'tell application "System Events" to keystroke "{s}"')
            if r: print("按键", r[:200])
        else:
            if combo: run("xdotool", "key", "--clearmodifiers", s.replace("enter", "Return").replace("esc", "Escape"))
            else: run("xdotool", "type", "--clearmodifiers", "--delay", "15", s)
        time.sleep(.6)
LAST = [None]
def choose(path):
    time.sleep(3.5); shot("folder-dialog"); p = str(path)
    if WIN and LAST[0] == p: key(("enter",))
    elif WIN: LAST[0] = p; key(p.replace("/", "\\"), ("enter",)); time.sleep(1.5); key(("enter",))
    elif MAC: key(("cmd+shift+g",)); time.sleep(1); key(p, ("enter",)); time.sleep(1); key(("enter",))
    else: key(("ctrl+l",), p, ("enter",))
    time.sleep(1.5); shot("folder-chosen")
def cancel(): time.sleep(3); key(("esc",)); time.sleep(1.5)
def files(d): return sorted(str(p.relative_to(d)).replace("\\", "/") for p in Path(d).rglob("*") if p.is_file())
def tags(p):
    v = json.loads(run(FP, "-v", "error", "-show_format", "-show_streams", "-of", "json", p).stdout); return v["format"].get("tags", {}), [s.get("width") for s in v["streams"] if s["codec_type"] == "video"]

A = App()
def s1():
    if MODE != "new": (DATA / "settings.json").write_text(json.dumps({"autoUpdate": False, "appAutoUpdate": False, "language": "zh-CN", "clipboard": False, "saveDir": str(SAVE)}), encoding="utf-8")
    A.start(); A.ev("localStorage.setItem('captae3:onboarded','true');setTimeout(()=>location.reload(),100)"); time.sleep(4)
    if MODE == "new": d = A.ev("return [document.body.innerText.includes('1.2.0'),(document.querySelector('dialog[open]')||{}).innerText||'',(await invoke('boot')).libraryCount]"); shot("updated"); ok("覆盖装以后：旧素材还在，弹更新说明", d[0] and d[2] == 1, d)
    A.ev("const b=btn(/^(知道了|好的?)$/,document.querySelector('dialog[open]')||document);b&&b.click();return !!b")
    b = A.ev("const s=(await invoke('boot')).settings;return {save:s.saveDir,ask:s.askDir,name:s.nameTemplate,embed:s.embedInfo,sponsor:s.skipSponsors,close:s.onClose}"); ok("全新打开，默认值", not b["ask"] and not b["sponsor"] and b["embed"] and not b["name"], b); shot("first")
def s2():
    A.ev("await invoke('set_settings',{patch:{saveDir:%s}})" % json.dumps(str(SAVE))) if MODE == "new" else None; i = A.add(U + "clip-a.mp4"); j = A.until(i, done); ok("直链下完，存在保存位置", j["state"] == "done" and Path(j["path"]).is_file(), j)
    A.a = j; A.set(nameTemplate="{site}/{title}"); i = A.add(U + "master.m3u8", quality="360p", page_title="网页标题"); j = A.until(i, done, 90); p = Path(j["path"] or "x"); t, w = tags(p) if p.is_file() else ({}, [])
    ok("M3U8 选 360p + 文件名带文件夹 + 写标题", p.is_file() and w[:1] == [640] and p.parent.name not in ("save", "Captae") and bool(t.get("title")), [j["path"], w, t])
def s3():
    A.set(askDir=True, nameTemplate="{title}"); i = A.add(U + "clip-b.mp4"); time.sleep(1); j = A.job(i); print("等着选", j); choose(PICK); j = A.until(i, done); ok("每次问存到哪：选好以后下到那里", j["state"] == "done" and str(PICK.name) in (j["path"] or ""), j)
    i = A.add(U + "clip-c.mp4"); cancel(); time.sleep(1); j = A.job(i); ok("点取消就不下", j is None or j["state"] not in ("done", "run"), j)
def s4():
    i = A.add(U + "course.xml"); time.sleep(2); choose(PICK); j = A.until(i, lambda j: j and (len(j["entries"]) or done(j)), 60); shot("entries"); print(j)
    e = j["entries"][:2]; A.ev(f"await invoke('choose_entries',{{id:{i},ids:{json.dumps(e)}}})"); t = time.time()
    while time.time() - t < 60 and len([f for f in files(PICK) if "/" in f]) < 2: time.sleep(1)
    time.sleep(2); f = files(PICK); ok("合集挑两个：放进选的文件夹里、合集名字的文件夹", len([x for x in f if x.startswith("一套课/")]) == 2, f); A.set(askDir=False, nameTemplate="")
def s5():
    A.ev("const b=btn(/^知道了$/,document.querySelector('dialog[open]')||document);b&&b.click();return 1"); time.sleep(1)
    r = A.ev("const go=btn(/^下载(\\s*\\d+)?$/,document.querySelector('.cp-nav'));go&&go.click();await sleep(700);const i=document.querySelector('.cp-composer input');i.focus();Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(i,%s);i.dispatchEvent(new Event('input',{bubbles:true}));await sleep(900);const c=document.querySelector('.cp-composer');return [...c.querySelectorAll('button')].map(b=>(b.innerText||b.ariaLabel||'').trim())" % json.dumps(U + "page.html")); print("输入框的按钮", r); shot("composer")
    r = A.ev("const c=document.querySelector('.cp-composer');const b=[...c.querySelectorAll('button')].find(b=>b.getAttribute('aria-haspopup')&&/MP4/.test(b.innerText));if(!b)return 'no';b.click();await sleep(800);return [...document.querySelectorAll('[role^=menuitem],[role=option],[popover] button')].filter(vis).map(e=>e.innerText.trim()).slice(0,40)"); print("菜单", r); shot("saveas-menu")
    r = A.ev("const m=btn(/选清晰度和格式/);if(!m)return 'no';m.click();await sleep(6000);const p=document.querySelector('.cp-streams');const q=p&&p.getBoundingClientRect();return p?[p.innerText.slice(0,500),q.x,q.y,q.width,q.height]:'没有弹层'", 30); shot("streams"); ok("「选清晰度和格式」列出每一档，位置对", isinstance(r, list) and "720" in r[0] and r[1] > 60, r)
    key(("esc",)); key(("esc",))
def s6():
    p = Path(A.a["path"]); p.unlink(); A.ev("const go=btn(/^素材库(\\s*\\d+)?$/,document.querySelector('.cp-nav'));go.click();await sleep(1500);return 1"); shot("library")
    q = A.ev("const c=await invoke('library_query',{q:{}});return c.items.map(i=>[i.id,i.title,!!i.missing])"); print("素材", q)
    r = A.ev("const b=[...document.querySelectorAll('.lib-tile')];dispatchEvent(new KeyboardEvent('keydown',{key:'a',code:'KeyA',ctrlKey:!%s,metaKey:%s,bubbles:true}));document.body.dispatchEvent(new KeyboardEvent('keydown',{key:'a',code:'KeyA',ctrlKey:!%s,metaKey:%s,bubbles:true}));await sleep(700);return [b.length,document.querySelectorAll('.lib-tile[aria-selected=true],.lib-tile[data-sel],.lib-tile[data-on],.lib-tile[data-picked]').length,document.querySelector('main').innerText.slice(0,300)]" % ((str(MAC).lower(),) * 4)); shot("select-all"); print("全选", r)
    r = A.ev("const c=await invoke('library_query',{q:{}});const ids=c.items.map(i=>i.id);return await invoke('library_remove_missing',{ids})"); q2 = A.ev("return (await invoke('library_query',{q:{}})).items.length"); ok("清掉失效的：只去掉文件没了的那一条", q2 == len(q) - 1, [r, len(q), q2])
def visible():
    if WIN: return ps("Add-Type 'using System;using System.Runtime.InteropServices;public class V{[DllImport(\"user32.dll\")]public static extern bool IsWindowVisible(IntPtr h);[DllImport(\"user32.dll\",CharSet=CharSet.Unicode)]public static extern IntPtr FindWindow(string c,string t);}'; [V]::IsWindowVisible([V]::FindWindow($null,'Captae'))") == "True"
    if MAC: return osa('tell application "System Events" to count windows of process "captae-desktop"') not in ("0", "")
    return bool(run("xdotool", "search", "--onlyvisible", "--name", "^Captae$").stdout.strip())
def s7():
    i = A.add(U + "slow.mp4"); A.until(i, lambda j: j["state"] == "run", 20)
    A.ev("setTimeout(()=>invoke('window_ctl',{action:'close'}),50);await sleep(1500);return 1"); d = A.ev("const d=document.querySelector('dialog[open]');return d&&d.innerText"); shot("close-ask"); ok("第一次关，先问", bool(d) and "留在后台" in d, d or "")
    A.ev("setTimeout(()=>btn(/^留在后台$/,document.querySelector('dialog[open]')).click(),50);return 1"); time.sleep(2); v = visible(); shot("hidden"); ok("留在后台：窗口收起来，程序还在", not v and A.alive(), [v])
    j = A.until(i, done, 60); ok("藏着时下载接着下完", j["state"] == "done", j)
    # 藏着的时候从插件来一个，又开着「每次都问」：主窗口要出来，选好了接着下
    A.set(askDir=True); i = A.add(U + "clip-d.mp4", pageTitle="x") if 0 else A.ev(f"return (await invoke('add_job',{{req:{{url:'{U}clip-d.mp4',origin:'clipboard'}}}})).id"); choose(PICK); v = visible(); j = A.until(i, done, 30); ok("藏着时来了要问的下载：窗口自己出来，选完下好", v and j["state"] == "done" and PICK.name in (j["path"] or ""), [v, j]); A.set(askDir=False)
    A.ev("setTimeout(()=>invoke('window_ctl',{action:'close'}),50);return 1"); time.sleep(2); ok("再关一次不再问，直接收起来", not visible() and A.alive())
def s8():
    A.ev("setTimeout(()=>invoke('set_settings',{patch:{onClose:'quit'}}).then(()=>invoke('window_ctl',{action:'close'})),50);return 1"); t = time.time()
    while A.alive() and time.time() - t < 15: time.sleep(.5)
    left = ps("(Get-Process | ? Name -match '^(captae|aria2c|yt-dlp|ffmpeg)').Name -join ','") if WIN else run("sh", "-c", "ps ax -o comm= | grep -E 'aria2c|captae-desktop|yt-dlp|ffmpeg' | grep -v grep").stdout.decode().strip()
    ok("选了「退出」：关掉就退出，没有残留进程", not A.alive() and not left, left)
    A.start(); q = A.ev("const b=await invoke('boot');return [b.libraryCount,b.settings.onClose,document.body.innerText.slice(0,150)]"); shot("again"); ok("重开：素材都在", q[0] >= 4, q); A.p.kill()
def step(f):
    print("=====", f.__name__, time.strftime("%H:%M:%S"))
    try: f()
    except Exception as e: traceback.print_exc(limit=3); shot("fail-" + f.__name__); ok(f.__name__ + " 走到一半出错", False, repr(e))
media()
def old():
    s = {"autoUpdate": False, "appAutoUpdate": False, "language": "zh-CN", "clipboard": False, "saveDir": str(SAVE)}; (DATA / "settings.json").write_text(json.dumps(s), encoding="utf-8")
    A.start(); A.ev("localStorage.setItem('captae3:onboarded','true');return 1"); i = A.add(U + "clip-e.mp4"); j = A.until(i, done); ok("旧版里先下一条", j["state"] == "done", j); shot("old"); A.p.terminate() if not WIN else ps("Get-Process captae-desktop | % { $_.CloseMainWindow() }"); time.sleep(5); ok("旧版退出", not A.alive()); A.alive() and A.p.kill()
for f in ((old,) if MODE == "old" else (s1, s2, s3, s4, s5, s6, s7, s8)): step(f)
for l in OUT.glob("app-*.log"):
    for s in l.read_text(encoding="utf-8", errors="replace").splitlines():
        if re.search(r"panic|ERROR|WARN", s) and "E2E" not in s: print(l.name, s[:300])
print(f"一共 {len(RES)}，没过 {RES.count(False)}"); sys.exit(RES.count(False) > 0)
