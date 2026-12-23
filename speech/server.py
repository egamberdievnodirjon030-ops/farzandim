"""O'zimizdagi nutq xizmati: qo'ng'iroq yozuvi → matn, ikki so'zlovchi, ovoz o'lchovlari. Kalit ham, pul ham kerak emas.

Alohida konteynerda, past ustuvorlik bilan ishlaydi (docker-compose.yml → speech): yozuv serverdan tashqariga chiqmaydi.
Modellar birinchi ishga tushishda bir marta yuklanadi va MODELS_DIR da qoladi.

GET  /health      → {"ready", "state": download | load | ready | error, "pct", "error", "model", "speed"}
POST /transcribe  (tanasi — audio fayl) → {"words": [{type, text, start, end, speaker_id}], "audio_duration_secs",
                  "language_code", "speakers": {id: {"emb": ovoz izi, "lively": ohang o'zgarishi, "cuts": gap bo'lishlar}}}
POST /voice?spans=0.3-4.5,7-9  → {"emb"}: yozuvning faqat shu joylaridagi ovoz izi (menejerni odam ko'rsatganda)
"""
from __future__ import annotations

import asyncio
import hashlib
import io
import logging
import math
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

log = logging.getLogger("speech")
RATE = 16000
MODELS_DIR = Path(os.environ.get("MODELS_DIR", "/models"))
THREADS = max(1, int(os.environ.get("SPEECH_THREADS", "2")))
MAX_BYTES = 200 * 1024 * 1024
SAME = 0.86  # shundan o'xshash ikki «so'zlovchi» — aslida bitta odam (o'lchovda ikki xil odam ko'pi bilan 0.81)


# ================================================================ hisob (modelsiz, testda tekshiriladi)
def speaker_at(segs: list[tuple[float, float, str]], a: float, b: float) -> str | None:
    """So'z vaqti qaysi so'zlovchining bo'lagiga ko'proq to'g'ri keladi; hech biriga tushmasa — eng yaqini."""
    best, over = None, 0.0
    for s, e, who in segs:
        o = min(b, e) - max(a, s)
        if o > over:
            best, over = who, o
    if best is None and segs:
        mid = (a + b) / 2
        best = min(segs, key=lambda x: max(x[0] - mid, mid - x[1], 0))[2]
    return best


def assign(words: list[dict], segs: list[tuple[float, float, str]]) -> list[dict]:
    """So'zlarga so'zlovchi qo'yadi. Gap o'rtasida adashib «sakragan» bitta so'z qo'shnilariga qaytariladi."""
    who = [speaker_at(segs, w["start"], w["end"]) or "speaker_0" for w in words]
    for i in range(1, len(who) - 1):
        near = words[i]["start"] - words[i - 1]["end"] < 0.25 and words[i + 1]["start"] - words[i]["end"] < 0.25
        if near and who[i] != who[i - 1] == who[i + 1]:
            who[i] = who[i - 1]
    return spaced([{"type": "word", "speaker_id": s, **w} for w, s in zip(words, who, strict=True)])


def spaced(words: list[dict]) -> list[dict]:
    out: list[dict] = []
    for w in words:
        if out:
            out.append({"type": "spacing", "text": " ", "start": w["start"], "end": w["start"], "speaker_id": w["speaker_id"]})
        out.append(w)
    return out


def alike(a: list[float], b: list[float]) -> float:
    n = math.sqrt(sum(x * x for x in a) * sum(x * x for x in b))
    return sum(x * y for x, y in zip(a, b, strict=False)) / n if n else 0.0


def cuts(segs: list[tuple[float, float, str]], who: str) -> int:
    """Necha marta boshqa odam gapirayotganda gapga kirib, so'zni olib qo'ygan («ha-ha» deb qo'yish hisoblanmaydi)."""
    n = 0
    for s, e, w in segs:
        if w == who and any(o != who and a + 0.8 < s < b - 0.3 and e > b + 0.8 for a, b, o in segs):
            n += 1
    return n


def liveliness(x, rate: int = RATE) -> float | None:
    """Ovoz balandligi qanchalik o'zgarib turadi (yarim ton). 1.5 atrofida — bir xil, monoton; 3 dan yuqori — jonli."""
    import numpy as np

    size, hop, lo, hi = int(rate * 0.04), int(rate * 0.02), int(rate / 400), int(rate / 70)
    if len(x) < rate * 5:
        return None
    n = min((len(x) - size) // hop, 4500)
    fr = np.lib.stride_tricks.as_strided(x, (n, size), (x.strides[0] * hop, x.strides[0])).astype("float32")
    fr = fr - fr.mean(1, keepdims=True)
    loud = np.sqrt((fr ** 2).mean(1))
    fr = fr[loud > np.percentile(loud, 90) * 0.15]
    if len(fr) < 100:
        return None
    sp = np.fft.rfft(fr * np.hanning(size), 2 * size)
    ac = np.fft.irfft((sp * sp.conj()).real)[:, :hi + 1]
    win = np.fft.irfft(np.abs(np.fft.rfft(np.hanning(size), 2 * size)) ** 2)[:hi + 1]
    ac = ac / np.maximum(ac[:, :1], 1e-9) / (win / win[0])
    lag = ac[:, lo:].argmax(1) + lo
    ok = ac[np.arange(len(ac)), lag] > 0.55
    if ok.sum() < 80:
        return None
    st = 12 * np.log2(rate / lag[ok] / 100)
    st = st[np.abs(st - np.median(st)) < 9]  # oktava xatolari
    return round(float(np.percentile(st, 90) - np.percentile(st, 10)) / 2.56, 2)


def pieces(segs: list[tuple[float, float, str]], dur: float, limit: float = 24.0, pad: float = 0.25) -> list[tuple[float, float]]:
    """Gap bor joylar → modelga beriladigan bo'laklar (``limit`` soniyadan oshmaydi). Gap iloji boricha pauzada bo'linadi."""
    speech: list[list[float]] = []
    for a, b, _ in sorted(segs):
        if speech and a - speech[-1][1] < 0.6:
            speech[-1][1] = max(speech[-1][1], b)
        else:
            speech.append([a, b])
    out: list[tuple[float, float]] = []
    edges = sorted({x for a, b, _ in segs for x in (a, b)})
    for a, b in speech:
        while b - a > limit:  # uzoq to'xtovsiz gap: so'zlovchi almashgan joydan, bo'lmasa shunchaki limitdan
            cut = max((x for x in edges if a + limit / 2 < x < a + limit), default=a + limit)
            out.append((a, cut))
            a = cut
        out.append((a, b))
    joined: list[tuple[float, float]] = []
    for a, b in out:  # kalta bo'laklar birga beriladi: model atrofdagi gapdan ham foydalanadi
        if joined and b - joined[-1][0] <= limit and a - joined[-1][1] < 1.5:
            joined[-1] = (joined[-1][0], b)
        else:
            joined.append((a, b))
    return [(max(0.0, a - pad), min(dur, b + pad)) for a, b in joined]


def to_words(tokens: list[str], times: list[float], shift: float) -> list[dict]:
    """Model harfma-harf yozadi: harflar va ularning vaqti → so'zlar."""
    out: list[dict] = []
    cur: list[tuple[str, float]] = []
    for t, at in [*zip(tokens, times, strict=False), (" ", 0.0)]:
        if t.strip():
            cur.append((t, at))
        elif cur:
            out.append({"text": "".join(x for x, _ in cur), "start": round(shift + cur[0][1], 2), "end": round(shift + cur[-1][1] + 0.06, 2)})
            cur = []
    return out


def sentences(words: list[dict]) -> list[dict]:
    """Gap boshini katta harf qiladi (model hammasini kichik harfda yozadi)."""
    start = True
    for w in words:
        if start:
            w["text"] = w["text"][:1].upper() + w["text"][1:]
        start = w["text"][-1:] in ".?!"
    return words


def even(x):
    """Past yoki baland yozilgan ovozni bir xil darajaga keltiradi: model ovoz balandligiga sezgir."""
    import numpy as np

    n = len(x) // 1600 * 1600
    if not n:
        return x
    loud = float(np.percentile(np.sqrt((x[:n].reshape(-1, 1600) ** 2).mean(1)), 90))
    return x if loud < 1e-4 else x * min(0.12 / loud, 0.97 / max(1e-4, float(np.abs(x).max())))


def decode(data: bytes) -> list:
    """Audio fayl → 16 kHz kanallar. Ikki kanal (Twilio: menejer va mijoz alohida) faqat chindan har xil bo'lsa qaytadi."""
    import av
    import numpy as np

    out = []
    with av.open(io.BytesIO(data)) as c:
        two = c.streams.audio[0].codec_context.channels >= 2
        rs = av.AudioResampler(format="s16", layout="stereo" if two else "mono", rate=RATE)
        for f in [*c.decode(audio=0), None]:
            out += [y.to_ndarray().ravel() for y in rs.resample(f)]
    x = (np.concatenate(out) if out else np.zeros(0, "int16")).astype("float32") / 32768
    if not two:
        return [x]
    a, b = np.ascontiguousarray(x[0::2]), np.ascontiguousarray(x[1::2])
    ea, eb, both = float((a * a).sum()), float((b * b).sum()), float((a * b).sum())
    if min(ea, eb) < 0.01 * max(ea, eb) or both / math.sqrt(ea * eb + 1e-12) > 0.7:
        return [(a + b) / 2]
    return [a, b]


# ================================================================ ikki so'zlovchini ajratish
# Tayyor diarizatsiya bir jinsdagi ikki odamni tez-tez aralashtiradi. Telefon suhbatida ko'proq narsa ma'lum: odam ikkita,
# va 10 soniyalik oynada ketma-ket gapirgan ikki xil ovoz — albatta boshqa-boshqa odam. Guruhlash shu shart bilan qilinadi.
WIN, HOP, FRAMES = 10 * RATE, 5 * RATE, 589  # pyannote-segmentation-3: 10 soniya → 589 kadr
POWERSET = ((), (0,), (1,), (2,), (0, 1), (0, 2), (1, 2))


def split_two(vecs, weight, window, tries: int = 12):
    """Ovoz izlarini ikki odamga bo'ladi: ``window`` i bir xil izlar ikki xil odamniki. → har bir izga 0 yoki 1."""
    import numpy as np

    v = vecs / np.maximum(np.linalg.norm(vecs, axis=1, keepdims=True), 1e-9)
    groups = [np.flatnonzero(window == w) for w in np.unique(window)]
    order = np.argsort(-weight)
    pairs = sorted((g for g in groups if len(g) >= 2), key=lambda g: -float(np.sort(weight[g])[-2]))
    starts = [(v[g[np.argsort(-weight[g])[0]]], v[g[np.argsort(-weight[g])[1]]]) for g in pairs[:tries]]
    first = v[order[0]]
    starts.append((first, v[np.argmin(v @ first - 0.02 * np.minimum(weight, 5))]))
    best = None
    for c in starts:
        c, lab = np.stack(c), None
        for _ in range(25):
            sim = v @ c.T
            new = sim.argmax(1)
            for g in groups:  # bir oynadagi ikki kishi — har xil odam: eng yaxshi juftlik tanlanadi
                if len(g) >= 2:
                    x, y = g[np.argsort(-weight[g])[:2]]
                    new[x], new[y] = (0, 1) if weight[x] * (sim[x, 0] - sim[x, 1]) >= weight[y] * (sim[y, 0] - sim[y, 1]) else (1, 0)
            if lab is not None and (new == lab).all():
                break
            lab = new
            for k2 in (0, 1):
                if (m := lab == k2).any():
                    s = (v[m] * weight[m, None]).sum(0)
                    c[k2] = s / max(1e-9, float(np.linalg.norm(s)))
        score = float((weight * (v * c[lab]).sum(1)).sum()) - 0.3 * float(weight.sum()) * max(0.0, float(c[0] @ c[1]))
        if best is None or score > best[0]:
            best = (score, lab.copy())
    return best[1]


def activity(x, segment):
    """Yozuv 10 soniyalik (yarmi ustma-ust) oynalarga bo'linadi → (oynalar × kadrlar × 3 ovoz: gapiryaptimi, to'ldirilgan yozuv)."""
    import numpy as np

    n = max(1, math.ceil(max(0, len(x) - WIN) / HOP) + 1)
    pad = np.zeros((n - 1) * HOP + WIN, "float32")
    pad[:len(x)] = x
    act = np.zeros((n, FRAMES, 3), bool)
    for i in range(n):
        cls = segment(pad[i * HOP:i * HOP + WIN])
        for k, who in enumerate(POWERSET):
            for w in who:
                act[i, :, w] |= cls == k
    return act, pad


def runs(who, dur: float) -> list[tuple[float, float, str]]:
    """Kadrlar (-1 — jimlik, 0/1 — kim) → [(boshi, oxiri, so'zlovchi)]."""
    import numpy as np

    out: list[tuple[float, float, str]] = []
    step = WIN / FRAMES / RATE
    for run in np.split(np.arange(len(who)), np.flatnonzero(np.diff(who)) + 1):
        a, b, w = float(run[0] * step), min(dur, float((run[-1] + 1) * step)), int(who[run[0]])
        if w < 0 or a >= dur:
            continue
        if out and out[-1][2] == f"speaker_{w}" and a - out[-1][1] < 0.3:
            out[-1] = (out[-1][0], round(b, 3), out[-1][2])
        elif b - a >= 0.2:
            out.append((round(a, 3), round(b, 3), f"speaker_{w}"))
    return out


def talk(x, segment, who: int = 0) -> list[tuple[float, float, str]]:
    """Bir kishilik kanal: qayerda gapirilgan."""
    import numpy as np

    act, _ = activity(x, segment)
    n = len(act)
    on = np.zeros(int(((n - 1) * HOP + WIN) / (WIN / FRAMES)) + 1, bool)
    for i in range(n):
        at = round(i * HOP / (WIN / FRAMES))
        on[at:at + FRAMES] |= act[i].any(1)
    return runs(np.where(on, who, -1), len(x) / RATE)


def diarize(x, segment, embed) -> list[tuple[float, float, str]]:
    """Yozuv → [(boshi, oxiri, so'zlovchi)]. ``segment``: 10 s oyna → kadr sinflari; ``embed``: ovoz bo'lagi → iz."""
    import numpy as np

    act, pad = activity(x, segment)
    n = len(act)
    step = WIN / FRAMES
    vecs, weight, window, local = [], [], [], []
    for i in range(n):
        alone = act[i].sum(1) == 1
        for w in range(3):
            fr = np.flatnonzero(act[i, :, w] & alone)
            if len(fr) * step < 0.7 * RATE:
                continue
            parts = np.split(fr, np.flatnonzero(np.diff(fr) > 1) + 1)
            y = np.concatenate([pad[int(i * HOP + r[0] * step):int(i * HOP + (r[-1] + 1) * step)] for r in parts if len(r) >= 6] or [pad[:0]])
            if len(y) < 0.7 * RATE:
                continue
            vecs.append(embed(y))
            weight.append(min(6.0, len(y) / RATE))
            window.append(i)
            local.append((i, w))
    if not vecs:  # hamma gap juda qisqa — kimligini ajratib bo'lmaydi
        return talk(x, segment)
    v, t = np.asarray(vecs, "float32"), np.asarray(weight, "float32")
    got = split_two(v, t, np.asarray(window))
    if len(set(window)) == len(window) and got.any() and not got.all():
        # birorta oynada ikki xil ovoz uchramadi (avtojavob, bir kishining gapi): juda boshqacha bo'lsagina ikki odam
        a, b = ((v[got == k] * t[got == k, None]).sum(0).tolist() for k in (0, 1))
        if alike(a, b) > 0.6:
            got[:] = 0
    lab = dict(zip(local, (int(z) for z in got), strict=True))
    for i in range(n):  # juda qisqa gapirgan: shu oynadagi boshqa odam ma'lum bo'lsa — demak, bu ikkinchisi
        mine = {lab[i, w] for w in range(3) if (i, w) in lab}
        for w in range(3):
            if (i, w) not in lab and act[i, :, w].any() and len(mine) == 1:
                lab[i, w] = 1 - next(iter(mine))
    votes = np.zeros((int(((n - 1) * HOP + WIN) / step) + 1, 2), "float32")
    for i in range(n):
        at = round(i * HOP / step)
        for w in range(3):
            if (i, w) in lab:
                f = np.flatnonzero(act[i, :, w])
                edge = np.minimum(f, FRAMES - f) / FRAMES  # oyna chetida model kamroq biladi
                votes[at + f, lab[i, w]] += 0.2 + edge
    return runs(np.where(votes.sum(1) == 0, -1, votes.argmax(1)), len(x) / RATE)


# ================================================================ modellar
HF = "https://huggingface.co"
# Aniq nusxa (commit) va sha256 bilan: fayl almashib qolsa ishlatilmaydi. Hammasi ochiq, MIT / Apache 2.0.
MODELS = {
    "stt": [  # birinchisi olinmasa — keyingisi
        ("gigaam-uzbek-600m", "Alex13/sherpa-onnx-gigaam-uzbek-600m", "b53434a0b06418831dbc1cec73d6b851054f593d",
         {"model.int8.onnx": "8bff17ef8d7da04369a559b99b71c1155a90fc604d35d84c6d4e44159c1b0873",
          "tokens.txt": "2022129a0c61784d4a1838da59e5875f9b29d2c6ad12413cbedc98632f98710f"}),
        ("gigaam-multilingual-600m", "fussraider/GigaAM-Multilingual-sherpa-onnx-ctc", "9f5a77e8975211abe8511693accd3a63ee1e9f43",
         {"large/model.int8.onnx": "6b6f195026b0f90721cd4593c664becf009a71131550b664eec71446ec351c81",
          "large/tokens.txt": "9b5df7987cb4ca52c1a468649ce897fab1cd182067416e29fef49dfaa7a856c2"}),
    ],
    "segment": [("pyannote-segmentation-3", "csukuangfj/sherpa-onnx-pyannote-segmentation-3-0", "9403a6902bb58e3d5ae8c7e77c3422de279db2e0",
                 {"model.onnx": "220ad67ca923bef2fa91f2390c786097bf305bceb5e261d4af67b38e938e1079"})],
    "voice": [("wespeaker-resnet34", "csukuangfj/speaker-embedding-models", "7829dca2f727a909e19d85983779c16db91a8f98",
               {"wespeaker_en_voxceleb_resnet34_LM.onnx": "ce2c5db3fb2c438f1d58de35577c951bc27ea0d41ef74968de4a480a1a59e39b"})],
}


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while b := f.read(1 << 20):
            h.update(b)
    return h.hexdigest()


def fetch(url: str, dest: Path, want: str, progress) -> None:
    """Uzilib qolsa — kelgan joyidan davom etadi; tugagach sha256 tekshiriladi."""
    part = dest.with_name(dest.name + ".part")
    dest.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(6):
        have = part.stat().st_size if part.exists() else 0
        req = urllib.request.Request(url, headers={"Range": f"bytes={have}-"} if have else {})
        try:
            with urllib.request.urlopen(req, timeout=60) as r, part.open("ab" if have and r.status == 206 else "wb") as f:
                total = int(r.headers.get("Content-Length") or 0) + f.tell()
                while b := r.read(1 << 20):
                    f.write(b)
                    progress(f.tell(), total)
            break
        except urllib.error.HTTPError as e:
            if e.code == 416:  # hammasi allaqachon kelgan
                break
            if e.code in (401, 403, 404, 410) or attempt == 5:
                raise
        except (OSError, TimeoutError):
            if attempt == 5:
                raise
        time.sleep(2 ** attempt)
    if sha(part) != want:
        part.unlink()
        raise RuntimeError(f"{dest.name}: fayl buzilgan yoki almashtirilgan")
    part.replace(dest)


def ensure(kind: str, engine: Engine) -> tuple[str, Path]:
    err: Exception | None = None
    for name, repo, rev, files in MODELS[kind]:
        folder = MODELS_DIR / name
        try:
            for f, want in files.items():
                if not (dest := folder / Path(f).name).exists():
                    log.info("yuklanmoqda: %s/%s", repo, f)
                    fetch(f"{HF}/{repo}/resolve/{rev}/{f}", dest, want, engine.progress)
            return name, folder
        except (OSError, RuntimeError) as e:
            log.warning("%s olinmadi: %s", name, e)
            err = e
    raise RuntimeError(f"{kind} modeli yuklanmadi ({err})")


class Engine:
    def __init__(self) -> None:
        self.state, self.pct, self.error, self.speed, self.name = "download", 0, None, None, None
        self.stt = self.seg = self.emb = None

    def progress(self, done: int, total: int) -> None:
        if total > 50e6:  # kichik fayllar uchun foiz sakrab yurmasin
            self.pct = int(100 * done / total)

    def health(self) -> dict:
        return {"ready": self.state == "ready", "state": self.state, "pct": self.pct, "error": self.error, "model": self.name,
                "speed": self.speed}

    def prepare(self) -> None:
        """Internet bo'lmasa ham xizmat o'chib qolmaydi — 10 daqiqada bir qayta urinadi."""
        while self.state != "ready":
            try:
                self.state, self.pct = "download", 0
                (_, seg), (_, emb), (self.name, stt) = ensure("segment", self), ensure("voice", self), ensure("stt", self)
                self.state = "load"
                self.load(stt, seg, emb)
                self.state, self.error = "ready", None
                log.info("tayyor: %s", self.name)
            except Exception as e:
                log.exception("model tayyor bo'lmadi")
                self.state, self.error = "error", f"Nutq modeli yuklanmadi: {str(e)[:200]}"
                time.sleep(600)

    def load(self, stt: Path, seg: Path, emb: Path) -> None:
        import onnxruntime as ort
        import sherpa_onnx as so

        self.stt = so.OfflineRecognizer.from_nemo_ctc(model=str(stt / "model.int8.onnx"), tokens=str(stt / "tokens.txt"), num_threads=THREADS)
        self.emb = so.SpeakerEmbeddingExtractor(so.SpeakerEmbeddingExtractorConfig(model=str(next(emb.glob("*.onnx"))), num_threads=THREADS))
        opt = ort.SessionOptions()
        opt.intra_op_num_threads = THREADS
        self.seg = ort.InferenceSession(str(seg / "model.onnx"), opt, providers=["CPUExecutionProvider"])

    def segment(self, window):
        return self.seg.run(None, {self.seg.get_inputs()[0].name: window[None, None]})[0][0].argmax(1)

    def embed(self, x) -> list[float]:
        st = self.emb.create_stream()
        st.accept_waveform(RATE, x)
        st.input_finished()
        return self.emb.compute(st)

    def words(self, x, segs) -> list[dict]:
        out = []
        for a, b in pieces(segs, len(x) / RATE):
            st = self.stt.create_stream()
            st.accept_waveform(RATE, x[int(a * RATE):int(b * RATE)])
            self.stt.decode_stream(st)
            out += to_words(st.result.tokens, st.result.timestamps, a)
        return out

    def voice(self, x, segs, who: str) -> dict:
        import numpy as np

        mine = sorted((s for s in segs if s[2] == who), key=lambda s: s[0] - s[1])
        parts = [x[int(a * RATE):int(b * RATE)] for a, b, _ in mine if b - a >= 0.6][:25]
        if not parts:
            return {}
        y = np.ascontiguousarray(np.concatenate(parts)[:RATE * 90])
        return {"emb": [round(float(v), 4) for v in self.embed(y[:RATE * 40])], "lively": liveliness(y)}

    def learn(self, data: bytes, spans: list[tuple[float, float]]) -> dict:
        chans = decode(data)
        x = even(chans[0] if len(chans) == 1 else chans[0] + chans[1])
        return {"emb": self.voice(x, [(a, b, "m") for a, b in spans if 0 <= a < b], "m").get("emb")}

    def run(self, data: bytes) -> dict:
        import numpy as np

        t0 = time.monotonic()
        chans = decode(data)
        dur = len(chans[0]) / RATE
        if dur < 0.5 or max(float(np.abs(x).max()) for x in chans) < 1e-3:  # jimlik
            return {"words": [], "audio_duration_secs": round(dur, 2), "language_code": "uz", "speakers": {}}
        chans = [even(x) for x in chans]
        if len(chans) == 2:  # har kim o'z kanalida — ajratish shart emas
            per = [talk(x, self.segment, i) for i, x in enumerate(chans)]
            segs = sorted(per[0] + per[1])
            words = [{"type": "word", "speaker_id": f"speaker_{i}", **w} for i, x in enumerate(chans) for w in sentences(self.words(x, per[i]))]
            words = spaced(sorted(words, key=lambda w: w["start"]))
            speakers = {f"speaker_{i}": self.voice(x, per[i], f"speaker_{i}") for i, x in enumerate(chans)}
        else:
            x = chans[0]
            segs = diarize(x, self.segment, self.embed)
            speakers = {who: self.voice(x, segs, who) for who in sorted({s[2] for s in segs})}
            embs = [v["emb"] for v in speakers.values() if v.get("emb")]
            if len(embs) == 2 and alike(*embs) > SAME:  # avtojavob: bitta ovoz sun'iy ikkiga bo'lingan
                segs = [(a, b, "speaker_0") for a, b, _ in segs]
                speakers = {"speaker_0": self.voice(x, segs, "speaker_0")}
            words = assign(sentences(self.words(x, segs)), segs)
        speakers = {k: {**v, "cuts": cuts(segs, k)} for k, v in speakers.items() if v}
        took = time.monotonic() - t0
        self.speed = round(dur / max(0.1, took), 1)  # 1 soniyada necha soniyalik yozuv
        log.info("%.0f s yozuv, %.0f s da (%.1fx), %d so'z", dur, took, self.speed, sum(w["type"] == "word" for w in words))
        return {"words": words, "audio_duration_secs": round(dur, 2), "language_code": "uz", "speakers": speakers}


# ================================================================ HTTP
def make_app(engine: Engine):
    from aiohttp import web

    lock = asyncio.Lock()

    async def health(_):
        return web.json_response(engine.health())

    async def work(request, job):
        if engine.state != "ready":
            return web.json_response({"error": engine.error or engine.state}, status=503)
        data = await request.read()
        if not data:
            return web.json_response({"error": "bo'sh fayl"}, status=400)
        async with lock:  # bittadan: xotira va protsessor botga, darslarga qolsin
            try:
                return web.json_response(await asyncio.to_thread(job, data))
            except Exception as e:
                log.exception("transcribe")
                return web.json_response({"error": f"{type(e).__name__}: {str(e)[:160]}"}, status=422)

    async def transcribe(request):
        return await work(request, engine.run)

    async def voice(request):
        try:
            spans = [(float(a), float(b)) for a, _, b in (x.partition("-") for x in request.query.get("spans", "").split(",") if x)]
        except ValueError:
            return web.json_response({"error": "spans"}, status=400)
        return await work(request, lambda data: engine.learn(data, spans))

    app = web.Application(client_max_size=MAX_BYTES)
    app.router.add_get("/health", health)
    app.router.add_post("/transcribe", transcribe)
    app.router.add_post("/voice", voice)

    async def start(_):
        app["load"] = asyncio.create_task(asyncio.to_thread(engine.prepare))

    app.on_startup.append(start)
    return app


if __name__ == "__main__":
    from aiohttp import web

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    web.run_app(make_app(Engine()), host="0.0.0.0", port=int(os.environ.get("PORT", "8090")), print=None, access_log=None)
