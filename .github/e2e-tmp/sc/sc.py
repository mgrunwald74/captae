# 在真的 macOS 上导入、执行签好名的快捷指令。临时用，测完删掉
import base64, hashlib, json, os, subprocess, sys, threading, time, http.server, urllib.parse
from pathlib import Path
ROOT = Path(os.environ["GITHUB_WORKSPACE"]); OUT = ROOT / "out"; OUT.mkdir(exist_ok=True); AX = str(ROOT / "ax"); DIST = ROOT / "apps/shortcuts/dist"
sys.stdout.reconfigure(line_buffering=True)
def sh(c, timeout=60, **k):
    try: r = subprocess.run(c, shell=isinstance(c, str), capture_output=True, timeout=timeout, **k); return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace").strip()
    except subprocess.TimeoutExpired as e: return -9, "超时 " + ((e.stdout or b"") + (e.stderr or b"")).decode("utf-8", "replace")
N = [0]
def shot(n): N[0] += 1; sh(["screencapture", "-x", str(OUT / f"{N[0]:02d}-{n}.png")])
def pids(pat): return sh(["pgrep", "-if", pat])[1].split()
WHO = "Shortcuts|siriactionsd|UserNotificationCenter|CoreServicesUIAgent|universalAccessAuthWarn"
def dump(): return "\n".join(f"== {p} {sh(['ps', '-o', 'comm=', '-p', p])[1][-60:]}\n{d}" for p in pids(WHO) if (d := sh([AX, p, "dump"], 20)[1]))
def press(rx):
    for p in pids(WHO):
        c, o = sh([AX, p, "press", rx], 20)
        if c == 0: return o
def clip(t): subprocess.run(["pbcopy"], input=t.encode(), env={**os.environ, "LANG": "en_US.UTF-8"})
print(sh("sw_vers")[1])
shot("开始")
USER, PW = "captest", "Pw-" + os.urandom(6).hex()
def keys(t): return sh(["osascript", "-e", f'tell application "System Events" to keystroke "{t}"'])
for i, f in enumerate(sorted(DIST.glob("*.shortcut"), key=lambda f: "Mac" in f.name)):
    print("\n#### 导入", f.name, sh(["open", str(f)])); time.sleep(8 if i == 0 else 4)
    if "Mac" not in f.name: print("  ", press("^Add Shortcut$")); time.sleep(2); continue
    print("  ", press("^Add Shortcut…?$")); time.sleep(2)
    for ans in ("localhost", USER, PW):
        shot("SSH-问题"); print(dump()[:700]); keys(ans); time.sleep(1); shot("SSH-填好"); print("  ", press("^(Next|Continue|Done|Add Shortcut)$")); time.sleep(1.5)
    shot("SSH-导入后")
print("\n#### 列表", sh(["shortcuts", "list"]))
stop = [False]; said = []
def allow():
    while not stop[0]:
        r = press("^(Always Allow|Allow Full Access|Allow Access to All Photos|Allow|OK|Done)$")
        if r: said.append(r); print("   [点]", r)
        time.sleep(1.2)
threading.Thread(target=allow, daemon=True).start()
def photos(): return sorted(p for p in (Path.home() / "Pictures").glob("*.photoslibrary/originals/**/*") if p.is_file())
def go(name, clipboard, tag, sec=60, during=None):
    clip(clipboard); t0 = time.time(); print("\n####", tag)
    p = subprocess.Popen(["shortcuts", "run", name], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    for i in range(sec):
        time.sleep(1)
        if during: during(i)
        if i in (5, 20): shot(f"{tag}-{i}s")
        if p.poll() is not None: break
    else: print(dump()[-1500:]); p.kill()
    print("退出", p.returncode, p.stdout.read().decode("utf-8", "replace")[:500], f"{time.time() - t0:.0f} 秒"); time.sleep(1.5); shot(tag)
MODE = sys.argv[1]
if MODE == "photos":
    for n, t in [("抖音视频", "7.43 复制打开抖音，看看【作品】 https://v.douyin.com/L5pbfdP/ 05/23 aNW:/"), ("抖音图文", "https://www.douyin.com/note/7657170973843024753"), ("B 站", "【标题-哔哩哔哩】 https://b23.tv/BV1GJ411x7h7"), ("删了的", "https://www.douyin.com/video/7442153377129139491")]:
        before = set(photos()); go("Captae 存到相册", t, n)
        for x in sorted(set(photos()) - before): print("  照片里多了", x.name[-12:], x.stat().st_size, sh(["file", "-b", str(x)])[1][:120])
if MODE == "server":
    got = {"approved": None, "jobs": []}
    class H(http.server.BaseHTTPRequestHandler):  # 假服务器：规矩照 ext.rs，打开批准页就算点了「允许」
        def log_message(self, *a): pass
        def out(self, code, v): d = json.dumps(v, ensure_ascii=False).encode(); self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(d))); self.end_headers(); self.wfile.write(d)
        def do_GET(self):
            u = urllib.parse.urlparse(self.path); q = dict(urllib.parse.parse_qsl(u.query))
            if u.path == "/auth/state": return self.out(200, {"owned": True})
            if u.path == "/connect": got["approved"] = q.get("challenge"); print("   [服务器] 批准页", q); return self.out(200, "ok")
            if u.path == "/ext/v1/me": return self.out(200, {"scope": "extension"}) if self.headers.get("Authorization") == "Bearer cpd_test123" else self.out(401, "revoked")
            self.out(404, "")
        def do_POST(self):
            b = json.loads(self.rfile.read(int(self.headers["Content-Length"])) or b"{}"); print("   [服务器]", self.path, self.headers.get("Authorization"), b)
            if self.path == "/ext/v1/token":
                c = base64.urlsafe_b64encode(hashlib.sha256(b["verifier"].encode()).digest()).decode().rstrip("="); print("   [服务器] 挑战值对得上：", c == got["approved"]); return self.out(200, {"token": "cpd_test123", "id": "x"}) if c == got["approved"] else self.out(401, "PENDING")
            if self.headers.get("Authorization") != "Bearer cpd_test123": return self.out(401, "revoked")
            if self.path == "/ext/v1/add": got["jobs"].append({"id": len(got["jobs"]) + 1, "title": "标题 \"引号\" " + b["url"], "state": "run"}); return self.out(200, got["jobs"][-1])
            self.out(200, got["jobs"] + [{"id": 9, "title": "另一个", "state": "failed", "err": "要登录"}])
    threading.Thread(target=http.server.ThreadingHTTPServer(("127.0.0.1", 8799), H).serve_forever, daemon=True).start()
    done = [0]
    def typing(i):
        if i == 4: print("  ", keys("http://127.0.0.1:8799") if False else sh(["osascript", "-e", 'tell application "System Events" to keystroke "a" using command down', "-e", 'tell application "System Events" to keystroke "http://127.0.0.1:8799"'])); shot("填地址"); print(dump()[:800]); print("  ", press("^(Done|OK|Continue)$"))
    stop[0] = True; time.sleep(3); stop[0] = False
    def later(i):
        typing(i)
        if i == 6: threading.Thread(target=allow, daemon=True).start()
    go("发到 Captae 服务器", "http://xhslink.com/a/AbCdEf，复制本条信息", "第一次连服务器", 75, later)
    for f in list(Path.home().glob("Library/Mobile Documents/**/server.json")) + list(Path.home().glob("Library/**/server.json")): print("  存在", f, f.read_text())
    go("发到 Captae 服务器", "https://example.com/second", "第二次")
    go("Captae 服务器进度", "", "进度", 30)
if MODE == "ssh":
    print(sh(["sudo", "sysadminctl", "-addUser", USER, "-password", PW])[1][-300:]); print(sh("sudo systemsetup -setremotelogin on; sudo launchctl enable system/com.openssh.sshd; sudo launchctl bootstrap system /System/Library/LaunchDaemons/ssh.plist; nc -z localhost 22 && echo 通了")[1])
    go("发到 Mac 上的 Captae", "https://b23.tv/BV1GJ411x7h7", "没装 Captae", 40)
    print(sh("hdiutil attach -nobrowse -mountpoint /tmp/dmg pkg/*.dmg >/dev/null && cp -R /tmp/dmg/Captae.app /Applications/ && ls -d /Applications/Captae.app")[1])
    go("发到 Mac 上的 Captae", "【标题】 https://b23.tv/BV1GJ411x7h7", "真的 Captae", 60); time.sleep(15); print(sh(f"sudo find /Users/{USER}/Movies /Users/{USER}/Library/Application* -newer {OUT}/01-开始.png -size +1000k")[1][:800])
    go("发到 Mac 上的 Captae", "https://example.com/nothing", "下不了的", 60)
stop[0] = True; print("点过", said)
