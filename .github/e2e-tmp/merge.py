# 临时：在 Windows 上测「ffmpeg 用不了时合并」，合并前删掉
import http.server, json, os, shutil, subprocess, sys, threading, time
W = r"C:\e2e"; APP = os.path.join(os.environ["LOCALAPPDATA"], "Captae"); WWW = W + r"\www"; OUT = "G:\\"
os.makedirs(WWW, exist_ok=True)
FF = os.path.join(APP, "ffmpeg.exe"); KEEP = W + r"\ffmpeg.exe"; shutil.copy(FF, KEEP); shutil.copy(os.path.join(APP, "ffprobe.exe"), W)
frag = ["-movflags", "+frag_keyframe+empty_moov+default_base_moof+dash"]
ff = lambda *a: subprocess.run([KEEP, "-v", "error", "-y", *a], check=True)
ff("-f", "lavfi", "-i", "testsrc2=size=1920x1080:rate=24:duration=20", "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-g", "48", *frag, WWW + r"\v.mp4")
ff("-f", "lavfi", "-i", "sine=frequency=440:duration=20", "-c:a", "aac", "-frag_duration", "5000000", *frag, WWW + r"\a.m4a")
open(WWW + r"\clip.mpd", "w").write('''<?xml version="1.0"?><MPD xmlns="urn:mpeg:dash:schema:mpd:2011" type="static" mediaPresentationDuration="PT20S" profiles="urn:mpeg:dash:profile:isoff-on-demand:2011"><Period>
<AdaptationSet mimeType="video/mp4"><Representation id="137" codecs="avc1.640028" width="1920" height="1080" bandwidth="5000000"><BaseURL>v.mp4</BaseURL></Representation></AdaptationSet>
<AdaptationSet mimeType="audio/mp4"><Representation id="140" codecs="mp4a.40.2" audioSamplingRate="44100" bandwidth="128000"><BaseURL>a.m4a</BaseURL></Representation></AdaptationSet></Period></MPD>''')
hits = []
class H(http.server.SimpleHTTPRequestHandler):
    def __init__(s, *a): super().__init__(*a, directory=WWW)
    def log_message(s, *a): pass
    def do_GET(s): hits.append(s.path); super().do_GET()
threading.Thread(target=http.server.ThreadingHTTPServer(("127.0.0.1", 8765), H).serve_forever, daemon=True).start()
bad = []
def listing():
    r = []
    for d, _, fs in os.walk(OUT):
        if "System Volume" in d or "RECYCLE" in d: continue
        r += [os.path.join(d, f) for f in fs]
    return sorted(r)
def run(label, exe, page, want, extra=(), settings=None):
    open(WWW + f"\\{page}.html", "w", encoding="utf-8").write(f'<html><head><meta charset="utf-8"><title>实物讲解电机星三角降压启动电路，清晰易懂 {page}</title></head><body><video><source src="clip.mpd" type="application/dash+xml"></video></body></html>')
    home = f"{W}\\home-{time.time_ns()}"; os.makedirs(home + r"\data")
    json.dump({"language": "zh-CN", "autoUpdate": False, "pickSeconds": 1, **(settings or {})}, open(home + r"\data\settings.json", "w"))
    env = {k: v for k, v in os.environ.items() if k.upper() != "PATH"}
    env.update(PATH=r"C:\Windows\System32;C:\Windows", CAPTAE_HOME=home)
    hits.clear()
    p = subprocess.run([exe, "download", f"http://127.0.0.1:8765/{page}.html", "--out", OUT, "--json", *extra], env=env, capture_output=True, timeout=240)
    out = p.stdout.decode("utf-8", "replace") + p.stderr.decode("utf-8", "replace")
    try: v = json.loads(p.stdout)
    except Exception: v = {}
    ok = p.returncode == 0; note = ""
    if ok:
        q = subprocess.run([W + r"\ffprobe.exe", "-v", "error", "-show_entries", "stream=codec_type:format=duration", "-of", "csv=p=0", v.get("path", "")], capture_output=True, text=True, encoding="utf-8")
        d = subprocess.run([KEEP, "-v", "error", "-i", v.get("path", ""), "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8")
        note = f"{q.stdout.split()} decode={d.returncode} {d.stderr[:200]}"
        if "video" not in q.stdout or "audio" not in q.stdout or d.returncode or d.stderr: ok = False; note += " 文件不对"
    good = (ok == (want is True)) and (want is True or want in out)
    if not good: bad.append(label)
    print(f"\n==== {'过' if good else '没过'} {label}\nexit={p.returncode} {note}\n{out[-1800:]}\n下了：{[h for h in hits if h[1:] in ('v.mp4', 'a.m4a')]}\nG 盘：{listing()}", flush=True)
OLD = os.path.join(APP, "captae.exe"); NEW = os.path.join(APP, "captae-new.exe"); shutil.copy(sys.argv[1], NEW)
def gone():
    if os.path.exists(FF): os.remove(FF)
def junk(): gone(); open(FF, "wb").write(b"MZ broken")
def fine(): gone(); shutil.copy(KEEP, FF)
run("1.1.0，ffmpeg 正常，存到 G 盘根目录", OLD, "a", True)
gone(); run("1.1.0，ffmpeg 没了", OLD, "b", "os error 2")
run("新的，接着 1.1.0 剩下的（ffmpeg 还是没有）：不重下", NEW, "b", True)
junk(); run("1.1.0，ffmpeg 坏了", OLD, "c", "os error 2")
run("新的，ffmpeg 坏了", NEW, "d", True)
run("新的，ffmpeg 坏了、要 MKV", NEW, "e", "ffmpeg 用不了", ["--format", "MKV"])
fine(); run("新的，ffmpeg 好了，MKV 重试", NEW, "e", True, ["--format", "MKV"])
run("新的，设置里的 ffmpeg 路径没了、附带的是好的", NEW, "f", True, settings={"ffmpegPath": r"C:\no\ffmpeg.exe"})
run("新的，一切正常", NEW, "g", True)
left = [p for p in listing() if ".captae-tmp" in p]
print("\n中间目录里剩的：", left)
print("没过：", bad); sys.exit(1 if bad else 0)
