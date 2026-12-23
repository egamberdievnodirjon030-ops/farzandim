"""Safe Exam Browser (SEB) bilan sinov serveri. Faqat standart Python, o'rnatiladigan narsa yo'q.

    python server.py                       http://localhost:8000
    python server.py --yumshoq             SEB kaliti mos kelmasa ham, brauzer o'zini SEB desa yozishga ruxsat (faqat sinash uchun)
    python server.py --host 0.0.0.0 --manzil http://192.168.1.10:8000     tarmoqdagi boshqa kompyuterlar uchun

Javob matni faqat SEB'dan, video to'liq ko'rilgan va muddat o'tmagan bo'lsa qabul qilinadi.
"""
import argparse, hashlib, json, os, plistlib, re, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

BU = os.path.dirname(os.path.abspath(__file__))
FAYL = {"/": ("index.html", "text/html; charset=utf-8"), "/video-gate.js": ("video-gate.js", "text/javascript; charset=utf-8"),
        "/typing-guard.js": ("typing-guard.js", "text/javascript; charset=utf-8"), "/namuna.mp4": ("namuna.mp4", "video/mp4")}
QULF = threading.Lock()
A = None


def sozlama(manzil, t):
    """SEB sozlamasi. SEB xavfsizligining qolgan qismi o'z standart qiymatlarida qoladi."""
    return {
        "originatorVersion": "VideoTopshiriq_1",
        "sebConfigPurpose": 0,              # imtihonni boshlash (kompyuter sozlamasini o'zgartirmaydi)
        "startURL": f"{manzil}/?t={t}",
        "quitURL": f"{manzil}/chiqish",
        "quitURLConfirm": False,
        "allowQuit": True,                  # talaba charchasa chiqa oladi, parol so'ralmaydi
        "sendBrowserExamKey": True,
        "browserWindowAllowReload": True,
        "allowSwitchToApplications": False,
        "allowVirtualMachine": False,
        "allowSpellCheck": False,
        "enablePrivateClipboard": True,
    }


def kalit(s):
    """Config Key: originatorVersion siz, kalitlari alifbo tartibidagi bo'shliqsiz JSON ning SHA256 si."""
    s = {k: s[k] for k in sorted(s, key=str.lower) if k != "originatorVersion"}
    return hashlib.sha256(json.dumps(s, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def xesh(url, k):
    return hashlib.sha256((url + k).encode()).hexdigest()


def yol(t):
    return os.path.join(A.data, t + ".json")


def oqi(t):
    try:
        with open(yol(t), encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {"boshlandi": int(time.time() * 1000)}


def yoz(t, S):
    os.makedirs(A.data, exist_ok=True)
    with open(yol(t) + ".tmp", "w", encoding="utf-8") as f:
        json.dump(S, f, ensure_ascii=False)
    os.replace(yol(t) + ".tmp", yol(t))


def muddat(S):
    return S["boshlandi"] + float((S.get("soz") or {}).get("kun", 3)) * 864e5


def birlashtir(eski, yangi, seb):
    """Brauzerdan kelgan holatdan faqat ruxsat etilganini oladi."""
    S, hozir = dict(eski), time.time() * 1000
    ochiq = seb and not S.get("topshirildi") and hozir <= muddat(S) and (S.get("video") or {}).get("done")
    if not seb and isinstance(yangi.get("soz"), dict):
        S["soz"] = yangi["soz"]
    if isinstance(yangi.get("video"), dict) and not ((S.get("video") or {}).get("done") and not yangi["video"].get("done")):
        S["video"], S["pos"] = yangi["video"], yangi.get("pos", 0)
    if seb and isinstance(yangi.get("qulf"), dict):
        S["qulf"] = yangi["qulf"]
    if ochiq and isinstance(yangi.get("yozuv"), dict):
        S["yozuv"] = yangi["yozuv"]
        if yangi.get("topshirildi"):
            S["topshirildi"] = int(hozir)
    return S


class H(BaseHTTPRequestHandler):
    def manzil(self):
        return A.manzil or "http://" + self.headers.get("Host", "localhost")

    def seb(self, t, ck="", url=""):
        """(ruxsat, sabab)"""
        m, k = self.manzil(), kalit(sozlama(self.manzil(), t))
        if self.headers.get("X-SafeExamBrowser-ConfigKeyHash", "").lower() == xesh(m + self.path, k):
            return True, "mos"
        if ck and url.startswith(m + "/") and ck.lower() == xesh(url, k):
            return True, "mos"
        if "SEB" in self.headers.get("User-Agent", "") or ck:
            return A.yumshoq, "mos emas"
        return False, "yo'q"

    def chiqar(self, kod, tur, tana, **h):
        self.send_response(kod)
        self.send_header("Content-Type", tur)
        self.send_header("Content-Length", str(len(tana)))
        self.send_header("Cache-Control", "no-store")
        for k, v in h.items():
            self.send_header(k.replace("_", "-"), v)
        self.end_headers()
        self.wfile.write(tana)

    def do_GET(self):
        u = urlsplit(self.path)
        t = parse_qs(u.query).get("t", [""])[0]
        if u.path in FAYL:
            f, tur = FAYL[u.path]
            with open(os.path.join(BU, f), "rb") as x:
                return self.chiqar(200, tur, x.read())
        if u.path == "/topshiriq.seb" and re.fullmatch(r"[a-z0-9]{16,40}", t):
            return self.chiqar(200, "application/seb", plistlib.dumps(sozlama(self.manzil(), t)),
                               Content_Disposition='attachment; filename="topshiriq.seb"')
        if u.path == "/chiqish":
            return self.chiqar(200, "text/html; charset=utf-8", "<!DOCTYPE html><meta charset=utf-8><title>Chiqish</title><h1>Qoralama saqlandi</h1><p>Oynani yopishingiz mumkin.</p>".encode())
        self.chiqar(404, "text/plain", b"404")

    def do_POST(self):
        try:
            n = int(self.headers.get("Content-Length", 0))
            if n > 2_000_000:
                return self.chiqar(413, "text/plain", b"413")
            b = json.loads(self.rfile.read(n))
            t = b["t"]
            assert re.fullmatch(r"[a-z0-9]{16,40}", t)
        except (ValueError, KeyError, TypeError, AssertionError):
            return self.chiqar(400, "text/plain", b"400")
        ok, sabab = self.seb(t, str(b.get("ck") or ""), str(b.get("url") or ""))
        with QULF:
            S = oqi(t)
            if self.path == "/api/saqla" and isinstance(b.get("S"), dict):
                S = birlashtir(S, b["S"], ok)
                yoz(t, S)
            elif self.path == "/api/yangi" and not ok:      # faqat sinov uchun: boshidan boshlash
                S = {"boshlandi": int(time.time() * 1000), "soz": S.get("soz") or {}}
                yoz(t, S)
            elif self.path == "/api/ol":
                yoz(t, S)
                if sabab != "yo'q":
                    print("SEB ulandi, kalit:", sabab, flush=True)
            else:
                return self.chiqar(404, "text/plain", b"404")
        self.chiqar(200, "application/json", json.dumps({"S": S, "seb": ok, "sabab": sabab, "hozir": int(time.time() * 1000)}).encode())

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--manzil", default="", help="talaba ochadigan to'liq manzil, oxirida / siz")
    p.add_argument("--data", default=os.path.join(BU, "data"))
    p.add_argument("--yumshoq", action="store_true")
    A = p.parse_args()
    A.manzil = A.manzil.rstrip("/")
    print("Brauzerda oching:", A.manzil or f"http://localhost:{A.port}", "| rejim:", "yumshoq" if A.yumshoq else "qat'iy", flush=True)
    ThreadingHTTPServer((A.host, A.port), H).serve_forever()
