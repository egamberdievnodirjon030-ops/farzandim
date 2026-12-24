"""Tizim serveri: sahifa + nutqni matnga aylantirish + javobni tahlil qilish. Hammasi shu kompyuterda, kalitsiz.

    python server.py            keyin http://localhost:8080

Birinchi ishga tushganda modellar yuklanadi (jildi: modellar/). Keyin internet kerak emas.
"""
import http.server, json, os, shutil, subprocess, sys, threading, time, urllib.error, urllib.request
from pathlib import Path

JOY = Path(__file__).resolve().parent
MODEL = JOY / "modellar"
PORT = int(os.environ.get("PORT", 8080))
LLM = PORT + 1
HF = "https://huggingface.co/"
NUTQ = ("gigaam-uz.gguf", HF + "handy-computer/gigaam-multilingual-v2-e2e-rnnt-gguf/resolve/main/gigaam-multilingual-v2-e2e-rnnt-Q8_0.gguf")
TIL = {
    "katta": ("gemma-4-12b.gguf", HF + "unsloth/gemma-4-12b-it-GGUF/resolve/main/gemma-4-12b-it-Q4_K_M.gguf",
              "gemma-4-12b-rasm.gguf", HF + "unsloth/gemma-4-12b-it-GGUF/resolve/main/mmproj-F16.gguf"),
    "kichik": ("gemma-4-e4b.gguf", HF + "unsloth/gemma-4-E4B-it-GGUF/resolve/main/gemma-4-E4B-it-Q4_K_M.gguf",
               "gemma-4-e4b-rasm.gguf", HF + "unsloth/gemma-4-E4B-it-GGUF/resolve/main/mmproj-F16.gguf"),
}[os.environ.get("TAHLIL_MODEL", "katta")]
SAHIFA = {"index.html", "video-gate.js", "himoya.js", "kod-himoya.js", "ekran-kuzat.js", "moslik.js", "namuna.mp4"}
HOLAT = {"nutq": "tayyorlanmoqda", "til": "tayyorlanmoqda"}
nutq = None
band = threading.Lock()


def yukla(nom, url):
    """Yarim qolgan yuklash davom etadi; tugamaguncha asl nom berilmaydi."""
    f, q = MODEL / nom, MODEL / (nom + ".qism")
    if f.exists():
        return f
    MODEL.mkdir(exist_ok=True)
    bor = q.stat().st_size if q.exists() else 0
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, headers={"Range": f"bytes={bor}-"} if bor else {}), timeout=60)
    except urllib.error.HTTPError as e:
        if e.code != 416:
            raise
        q.unlink()
        return yukla(nom, url)
    if bor and r.status != 206:
        bor = 0
    jami, t = bor + int(r.headers.get("Content-Length", 0)), 0
    with open(q, "ab" if bor else "wb") as o:
        while b := r.read(1 << 20):
            o.write(b)
            bor += len(b)
            if time.time() - t > 5:
                t = time.time()
                print(f"{nom}: {bor / 1e9:.1f} / {jami / 1e9:.1f} GB", flush=True)
    if jami and bor != jami:
        raise OSError(f"{nom} to'liq yuklanmadi")
    q.rename(f)
    return f


def tayyorla_nutq():
    global nutq
    try:
        import av, numpy, transcribe_cpp  # noqa: F401
        nutq = transcribe_cpp.Model(str(yukla(*NUTQ)))
        HOLAT["nutq"] = "tayyor"
    except Exception as e:
        HOLAT["nutq"] = f"ishlamadi: {e}"
    print("Nutqni tanish:", HOLAT["nutq"], flush=True)


def tayyorla_til():
    try:
        dastur = os.environ.get("LLAMA_SERVER") or shutil.which("llama-server")
        if not dastur:
            raise RuntimeError("llama-server topilmadi (README'dagi o'rnatish bo'limiga qarang)")
        m, r = yukla(*TIL[:2]), yukla(*TIL[2:])
        p = subprocess.Popen([dastur, "-m", str(m), "--mmproj", str(r), "--host", "127.0.0.1", "--port", str(LLM),
                              "-c", "16384", "-np", "1", "--reasoning-budget", "0"],
                             stdout=open(MODEL / "llama.log", "wb"), stderr=subprocess.STDOUT)
        import atexit
        atexit.register(p.terminate)
        while p.poll() is None:
            try:
                if urllib.request.urlopen(f"http://127.0.0.1:{LLM}/health", timeout=3).status == 200:
                    HOLAT["til"] = "tayyor"
                    break
            except OSError:
                time.sleep(1)
        else:
            raise RuntimeError("model ishga tushmadi, modellar/llama.log faylini ko'ring")
    except Exception as e:
        HOLAT["til"] = f"ishlamadi: {e}"
    print("Tahlil modeli:", HOLAT["til"], flush=True)


SR = 16000


def ovoz(fayl):
    """Videodagi ovoz: 16 kHz, bir kanal. Ovozsiz bo'lsa None."""
    import av, numpy as np
    with av.open(str(fayl)) as c:
        if not c.streams.audio:
            return None
        rs, L = av.AudioResampler(format="flt", layout="mono", rate=SR), []
        for f in c.decode(c.streams.audio[0]):
            L += [x.to_ndarray().reshape(-1) for x in rs.resample(f)]
        L += [x.to_ndarray().reshape(-1) for x in rs.resample(None)]
    return np.concatenate(L).astype("float32") if L else None


def bolaklar(a, eng=22, kam=8):
    """Uzun nutq eng jim joylaridan 8–22 soniyalik bo'laklarga kesiladi, so'z o'rtasidan emas."""
    import numpy as np
    k = SR // 20
    e = np.sqrt((a[: len(a) // k * k].reshape(-1, k) ** 2).mean(1)) if len(a) >= k else np.zeros(1)
    jim, i = max(0.002, float(np.percentile(e, 95)) * 0.05), 0
    e2 = np.convolve(e, np.ones(5) / 5, "same")
    while i < len(e):
        j = len(e) if len(e) - i <= eng * 20 else i + kam * 20 + int(e2[i + kam * 20: i + eng * 20].argmin())
        if (e[i:j] > jim).sum() >= 6:          # jim bo'lak modelga berilmaydi: jimlikdan so'z "eshitmasin"
            yield i / 20, a[i * k: j * k]
        i = j


class H(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def ruxsat(self):
        """Faqat shu kompyuterdagi sahifa: boshqa sayt brauzer orqali modelga murojaat qila olmaydi."""
        uy = {f"localhost:{PORT}", f"127.0.0.1:{PORT}"}
        o = self.headers.get("Origin")
        return self.headers.get("Host") in uy and (o is None or o.removeprefix("http://") in uy)

    def yubor(self, kod, tana, tur="application/json; charset=utf-8", bosh=()):
        if not isinstance(tana, bytes):
            tana = json.dumps(tana, ensure_ascii=False).encode()
        self.send_response(kod)
        for k, v in (("Content-Type", tur), ("Content-Length", str(len(tana))), *bosh):
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(tana)

    def do_GET(self):
        if not self.ruxsat():
            return self.yubor(403, {"xato": "ruxsat yo'q"})
        yol = self.path.split("?")[0].lstrip("/") or "index.html"
        if yol == "ai/holat":
            return self.yubor(200, HOLAT, bosh=[("Cache-Control", "no-store")])
        if yol not in SAHIFA:
            return self.yubor(404, {"xato": "topilmadi"})
        b = (JOY / yol).read_bytes()
        tur = {"html": "text/html; charset=utf-8", "js": "text/javascript; charset=utf-8", "mp4": "video/mp4"}[yol.rsplit(".")[-1]]
        r = self.headers.get("Range", "")
        if r.startswith("bytes=") and "," not in r:      # videoni o'tkazish uchun
            x, _, y = r[6:].partition("-")
            try:
                x, y = (int(x), min(int(y or len(b) - 1), len(b) - 1)) if x else (max(0, len(b) - int(y)), len(b) - 1)
            except ValueError:
                x, y = 1, 0
            if x > y:
                return self.yubor(416, b"", tur, [("Content-Range", f"bytes */{len(b)}")])
            return self.yubor(206, b[x:y + 1], tur, [("Content-Range", f"bytes {x}-{y}/{len(b)}"), ("Accept-Ranges", "bytes")])
        self.yubor(200, b, tur, [("Accept-Ranges", "bytes"), ("Cache-Control", "no-cache")])

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        if not self.ruxsat() or n <= 0:
            self.close_connection = True
            return self.yubor(403, {"xato": "ruxsat yo'q"})
        if self.path == "/ai/savol" and n < 40e6:
            return self.savol(self.rfile.read(n))
        if self.path == "/ai/ovoz" and n < 4e9:
            return self.nutq_matn(n)
        self.close_connection = True
        self.yubor(404, {"xato": "topilmadi"})

    def savol(self, b):
        if HOLAT["til"] != "tayyor":
            return self.yubor(503, {"xato": HOLAT["til"]})
        try:
            with urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{LLM}/v1/chat/completions", b,
                                                               {"Content-Type": "application/json"}), timeout=1800) as r:
                self.yubor(200, r.read())
        except urllib.error.HTTPError as e:
            self.yubor(502, {"xato": e.read().decode("utf-8", "replace")[:500]})
        except OSError as e:
            self.yubor(502, {"xato": str(e)})

    def nutq_matn(self, n):
        """Javob qatorma-qator keladi: {"t": soniya, "m": matn, "foiz": 40} ... {"tamom": true}"""
        import tempfile
        f = tempfile.NamedTemporaryFile(delete=False, suffix=".video")
        try:
            while n and (b := self.rfile.read(min(n, 1 << 20))):
                f.write(b)
                n -= len(b)
            f.close()
            if nutq is None:
                return self.yubor(503, {"xato": HOLAT["nutq"]})
            self.close_connection = True
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
            self.send_header("Connection", "close")
            self.end_headers()
            yoz = lambda x: (self.wfile.write((json.dumps(x, ensure_ascii=False) + "\n").encode()), self.wfile.flush())
            try:
                a = ovoz(f.name)
                with band:                     # model bir vaqtda bitta videoni o'qiydi
                    for t, x in bolaklar(a) if a is not None else ():
                        with nutq.session() as s:
                            m = s.run(x, language="uz").text.strip()
                        yoz({"t": round(t, 1), "m": m, "foiz": min(100, round((t + len(x) / SR) / (len(a) / SR) * 100))})
                yoz({"tamom": True, "ovoz": a is not None})
            except (BrokenPipeError, ConnectionResetError):
                pass
            except Exception as e:
                yoz({"xato": str(e)[:300]})
        finally:
            f.close()
            os.unlink(f.name)


if __name__ == "__main__":
    s = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), H)
    for f in (tayyorla_nutq, tayyorla_til):
        threading.Thread(target=f, daemon=True).start()
    print(f"Tizim ochildi: http://localhost:{PORT}  (to'xtatish: Ctrl+C)", flush=True)
    try:
        s.serve_forever()
    except KeyboardInterrupt:
        sys.exit()
