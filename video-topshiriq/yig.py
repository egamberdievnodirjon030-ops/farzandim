"""index.html, skriptlar va namuna videoni bitta faylga yig'adi: python yig.py"""
import base64, re
from pathlib import Path

D = Path(__file__).parent
s = (D / "index.html").read_text(encoding="utf-8")


def skript(m):
    js = (D / m[1]).read_text(encoding="utf-8")
    assert "</script" not in js.lower() and "<!--" not in js, m[1]
    return f"<script>\n/* {m[1]} */\n{js}</script>"


s, n = re.subn(r'<script src="([\w-]+\.js)"></script>', skript, s)
assert n == 5, n
b = base64.b64encode((D / "namuna.mp4").read_bytes()).decode()
s = s.replace("<main>", f'<script type="text/plain" id="namuna-b64">{b}</script>\n<main>', 1)
s = re.sub(r"Yonida [^\n]*turishi kerak\.", "Hammasi shu faylning ichida.", s, count=1)
(D / "video-topshiriq.html").write_text(s, encoding="utf-8")
print("video-topshiriq.html", round(len(s) / 1e6, 1), "MB")
