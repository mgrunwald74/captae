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
for i, f in enumerate(sorted(DIST.glob("*.shortcut"))):
    print("\n#### 导入", f.name, sh(["open", str(f)])); time.sleep(9 if i == 0 else 5)
    if i == 0: print(press("^(Continue|Get Started|OK)$")); time.sleep(1)
    shot(f"导入{i}"); print(dump()[-1500:])
    for _ in range(4):
        r = press("^(Add Shortcut|Set Up Shortcut|Continue|Next|Done|Add|Replace)$"); print("  ", r); time.sleep(2)
        if not r: break
    shot(f"导入{i}后")
print("\n#### 列表", sh(["shortcuts", "list"]))
stop = [False]; said = []
def allow():
    while not stop[0]:
        r = press("^(Always Allow|Allow Full Access|Allow Access to All Photos|Allow|OK|Done)$")
        if r: said.append(r); print("   [点]", r)
        time.sleep(1.2)
threading.Thread(target=allow, daemon=True).start()
def photos(): return sorted(p for p in (Path.home() / "Pictures").glob("*.photoslibrary/originals/**/*") if p.is_file())
CASES = [("抖音视频", "7.43 复制打开抖音，看看【作品】 https://v.douyin.com/L5pbfdP/ 05/23 aNW:/"), ("抖音图文", "https://www.douyin.com/note/7657170973843024753"), ("B 站", "【标题-哔哩哔哩】 https://b23.tv/BV1GJ411x7h7"), ("别的网站", "https://example.com/a"), ("没有链接", "你好")]
CASES += [("小红书", u) for u in json.loads((Path(__file__).parent / "xhs.json").read_text())]
for n, t in CASES:
    before = set(photos()); clip(t); t0 = time.time(); print("\n####", n)
    p = subprocess.Popen(["shortcuts", "run", "Captae 存到相册"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    for i in range(45):
        time.sleep(1)
        if i in (6, 20): shot(f"{n}-{i}s")
        if p.poll() is not None: break
    else: print(dump()[-1500:]); p.kill()
    print("退出", p.returncode, p.stdout.read().decode("utf-8", "replace")[:500], f"{time.time() - t0:.0f} 秒"); time.sleep(2); shot(n)
    for x in sorted(set(photos()) - before): print("  照片里多了", x.name[-12:], x.stat().st_size, sh(["file", "-b", str(x)])[1][:120])
stop[0] = True; print("点过", said)
