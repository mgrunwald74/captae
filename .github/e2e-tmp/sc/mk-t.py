import sys; sys.dont_write_bytecode=True
sys.path.insert(0,'apps/shortcuts'); import build
from build import text, one
def cfg(tok):
    def f(s):
        s.set("服务器", s.text("http://127.0.0.1:8799" if tok else "")); s.set("令牌", s.match("cpd_[a-z0-9]+", s.text(tok or "none")))
        return build.var("服务器"), build.var("令牌")
    return f
def diag():
    s = build.Shortcut("Test-diag", 255, 59511, share=False)
    n = s.do("number.random", "随机数", WFRandomNumberMinimum="100000000", WFRandomNumberMaximum="999999999")
    t = s.text("abc")
    v = {"n": n, "a": s.do("hash", "哈希值", WFHashType="SHA256", WFInput=one(t)), "b": s.do("hash", "哈希值", WFHashType="SHA256", WFInput=text("abc")), "c": s.do("hash", "哈希值", WFHashType="SHA256", WFInput=text("{{t}}", t=t)),
         "d": s.do("text.changecase", "小写", WFCaseType="lowercase", text=text("ABC")), "e": s.do("text.changecase", "小写", WFCaseType="lowercase", text=one(t)), "f": s.do("hash", "哈希值", WFHashType="SHA256", WFInput=one(s.text("{{n}}{{n}}", n=n)))}
    s.do("showresult", Text=text(" ".join(f"{k}=[{{{{{k}}}}}]" for k in v), **v)); s.do("output", WFOutput=text(" ".join(f"{k}=[{{{{{k}}}}}]" for k in v), **v)); return s
for slug,make,tok in [("Test-pair",build.to_server,None),("Test-send",build.to_server,"cpd_test123"),("Test-revoked",build.to_server,"cpd_old"),("Test-jobs",build.server_jobs,"cpd_test123"),("Test-diag",diag,None)]:
    build.read_config=cfg(tok); s=make(); s.name=slug
    s.actions=[a for a in s.actions if 'documentpicker' not in a['WFWorkflowActionIdentifier']]
    open(f'.github/e2e-tmp/sc/t/{slug}.plist','wb').write(s.plist())
