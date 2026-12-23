"""Exode'dan Ta'lim bo'limiga ko'chirish: kurslar, modullar, darslar, dars bloklari va amaliyot mashqlari.

Exode'ning ochiq REST API'si dars ichidagi bloklarni va mashq savollarini bermaydi (faqat kurs tuzilmasi), shuning
uchun kontent Exode'dan JSON ko'rinishida olinadi (``exode-export``) va shu modul uni bizning formatga o'giradi:

    {"format": "exode-export", "version": 1, "media_base": "https://…" (ixtiyoriy),
     "courses": [{"id": 12, "name": "…", "description": "…",
                  "modules": [{"id": 1, "name": "…", "status": "Published",
                               "lessons": [{"id": 5, "name": "…", "description": "…", "status": "Published",
                                            "blocks": [{"type": "EditorJsBlock", "title": "…", "content": {…}}, …],
                                            "practice": {…sozlamalar, "tasks": [{"answerType": "Single", …}]}}]}]}]}

Bloklar Exode hujjatidagi shaklda (``EditorJsBlock``, ``TaskQuestion``, ``Checklist``, ``Button``, ``Checkpoint``,
``ChatMessage``, ``Video``, ``Audio``, ``Iframe``, ``NotionPage``). Kalitlar nomi biroz farq qilsa ham (``title``/
``name``, ``blocks``/``contentElements`` …) o'qiladi. Rasm, audio, video va fayllar serverga yuklab olinib, Ta'lim
kutubxonasiga (``Exode / <kurs>`` papkasi) qo'shiladi; yuklab bo'lmasa — asl havola saqlanadi va hisobotda ko'rsatiladi.

Exode'ning kurs eksporti (``exode-course-export``) ham o'qiladi — unda tuzilma tekis ro'yxatda keladi:

    {"format": "exode-course-export", "course": {"id": 3380, "name": "…", "description": "…"},
     "items": [{"id": 1, "name": "…", "order": 1, "parentId": null, "isPublished": true,
                "withContent": false, "withPractice": false}, …],          # parentId yo'q — modul, bor — dars
     "lessons": {"<id>": {"description": "…", "blocks": […], "medias": [{"name": "…", "storage": {"location": …}}],
                          "settings": {"starsForCompletion": 10}}},
     "practices": {"<id>": {"variants": [{"active": true, "order": 1, "tasks": [{"order": 1, "task": {…}}]}],
                            "questionMode": "List", "resultMode": "ShowCorrect", "passThreshold": …}}}

Modul va darslar Exode'dagi tartibda yoziladi; modulning o'zida kontent yoki amaliyot bo'lsa — u modulning birinchi
darsi bo'ladi. Darsga biriktirilgan fayllar (``medias``) — darsning «Biriktirilgan fayllar» ro'yxatiga.

Bir kurs ikki marta ko'chirilmaydi (``LmsCourse.source = "exode:<id>"``): qayta ko'chirish faqat ``replace`` bilan —
eski nusxa (o'quvchilar natijalari bilan) o'chirilib, yangidan yoziladi.
"""
from __future__ import annotations

import asyncio
import ipaddress
import json
import logging
import mimetypes
import re
import socket
from collections import Counter
from collections.abc import Awaitable, Callable
from html import escape
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, ClassVar
from urllib.parse import quote, unquote, urljoin, urlsplit, urlunsplit

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.timeutil import utcnow
from ..models import LmsCourse, LmsModule, Material, Setting, User
from . import lms as L
from . import lms_grading as G
from . import materials as MS
from .core import audit

log = logging.getLogger(__name__)
FORMAT = "exode-export"
COURSE_EXPORT = "exode-course-export"
STATE_KEY = "exode_import"
MAX_WARNINGS = 300

# Fetcher: (session, url, name, kind) -> Material.id yoki None
Fetcher = Callable[[AsyncSession, str, str, str], Awaitable[int | None]]


# =================================================================================== yordamchilar
def _g(d: Any, *keys: str, default: Any = None) -> Any:
    """Birinchi mavjud (None bo'lmagan) kalit qiymati."""
    if not isinstance(d, dict):
        return default
    for k in keys:
        v = d.get(k)
        if v is not None:
            return v
    return default


def _json(v: Any) -> Any:
    if isinstance(v, str) and v.strip()[:1] in ("{", "["):
        try:
            return json.loads(v)
        except ValueError:
            return v
    return v


def _list(d: Any, *keys: str) -> list:
    v = _json(_g(d, *keys))
    return [x for x in v if x is not None] if isinstance(v, list) else []


def _ordered(items: list) -> list:
    """Exode massivlari tartibda keladi; hammasida ``order`` bo'lsa — shu bo'yicha (barqaror) saralanadi."""
    if items and all(isinstance(x, dict) and isinstance(x.get("order"), (int, float)) for x in items):
        return sorted(items, key=lambda x: x["order"])
    return items


def _status(v: Any, default: str = "published") -> str:
    s = str(v or "").strip().lower()
    if not s:
        return default
    return "published" if s in ("published", "active", "true", "1") else "draft"


def _key(v: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", str(v or "").lower())


class _Plain(HTMLParser):
    BREAK: ClassVar[set[str]] = {"br", "p", "div", "li", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "blockquote"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in self.BREAK and self.out and not self.out[-1].endswith("\n"):
            self.out.append("\n")

    def handle_endtag(self, tag):
        if tag in self.BREAK:
            self.out.append("\n")

    def handle_data(self, data):
        self.out.append(data)


def plain(value: Any, limit: int = 5000) -> str:
    """HTML / EditorJS / oddiy matndan toza matn (qatorlar saqlanadi)."""
    value = _json(value)
    if isinstance(value, dict) and isinstance(value.get("blocks"), list):
        value = "\n".join(_ej_plain(b) for b in value["blocks"] if isinstance(b, dict))
    elif isinstance(value, list):
        value = "\n".join(plain(x, limit) for x in value)
    text = str(value or "")
    if "<" in text or "&" in text:
        p = _Plain()
        p.feed(text)
        p.close()
        text = "".join(p.out)
    text = text.replace("\xa0", " ")
    lines = [" ".join(line.split()) for line in text.split("\n")]
    text = "\n".join(lines)
    return re.sub(r"\n{3,}", "\n\n", text).strip()[:limit]


def _ej_plain(b: dict) -> str:
    d = b.get("data") if isinstance(b.get("data"), dict) else {}
    if isinstance(d.get("items"), list):
        return "\n".join(plain(_li_text(x)) for x in d["items"])
    if isinstance(d.get("content"), list):
        return "\n".join(" | ".join(plain(c) for c in row) for row in d["content"] if isinstance(row, list))
    return plain(_g(d, "text", "message", "code", "caption", default=""))


def _li_text(x: Any) -> str:
    if isinstance(x, dict):
        return str(_g(x, "content", "text", default=""))
    return str(x or "")


def _paras(text: str) -> str:
    """Oddiy matn → <p> paragraflar (HTML belgilari ekranlanadi)."""
    parts = [p for p in re.split(r"\n\s*\n", text or "") if p.strip()]
    return "".join("<p>" + escape(p.strip()).replace("\n", "<br>") + "</p>" for p in parts)


def _rich(value: Any) -> str:
    """HTML bo'lsa — o'zi, oddiy matn bo'lsa — paragraflar (keyin baribir tozalanadi)."""
    s = str(value or "")
    return s if re.search(r"<[a-zA-Z/][^>]*>", s) else _paras(s)


# =================================================================================== hisobot
class Report:
    def __init__(self) -> None:
        self.counts = {"courses": 0, "modules": 0, "lessons": 0, "blocks": 0, "tasks": 0,
                       "media_ok": 0, "media_failed": 0}
        self.created: list[dict] = []
        self.skipped: list[dict] = []
        self.warnings: list[str] = []
        self.where = ""

    def warn(self, msg: str) -> None:
        if len(self.warnings) < MAX_WARNINGS:
            self.warnings.append(f"{self.where}: {msg}" if self.where else msg)
        elif len(self.warnings) == MAX_WARNINGS:
            self.warnings.append("… (ogohlantirishlar ko'p — qolganlari ko'rsatilmadi)")

    def as_dict(self) -> dict:
        return {"counts": dict(self.counts), "created": list(self.created), "skipped": list(self.skipped),
                "warnings": list(self.warnings)}


# =================================================================================== EditorJS → bloklar
def _list_html(items: list, ordered: bool) -> str:
    tag = "ol" if ordered else "ul"
    out = []
    for it in items:
        if isinstance(it, dict):
            sub = it.get("items") if isinstance(it.get("items"), list) else []
            body = str(_g(it, "content", "text", default=""))
            meta = it.get("meta") if isinstance(it.get("meta"), dict) else {}
            if "checked" in meta:
                body = ("☑ " if meta.get("checked") else "☐ ") + body
            out.append(f"<li>{body}{_list_html(sub, ordered) if sub else ''}</li>")
        else:
            out.append(f"<li>{it}</li>")
    return f"<{tag}>{''.join(out)}</{tag}>" if out else ""


def _ej_html(t: str, d: dict) -> str | None:
    """Matn ichida qoladigan EditorJS bloklari → HTML. Alohida blok bo'ladiganlari uchun None."""
    if t == "paragraph":
        txt = str(d.get("text") or "")
        return f"<p>{txt}</p>" if txt.strip() else ""
    if t == "header":
        lvl = G.clamp_int(d.get("level"), 1, 6, 2)
        tag = "h2" if lvl <= 2 else "h3" if lvl == 3 else "h4"
        return f"<{tag}>{d.get('text') or ''}</{tag}>"
    if t in ("list", "nestedlist", "nestedList"):
        return _list_html(d.get("items") or [], str(d.get("style") or "").lower() == "ordered")
    if t == "checklist":
        items = [("☑ " if x.get("checked") else "☐ ") + str(x.get("text") or "") for x in d.get("items") or []
                 if isinstance(x, dict)]
        return _list_html(items, False)
    if t == "quote":
        cap = f"<br><i>— {d['caption']}</i>" if str(d.get("caption") or "").strip() else ""
        return f"<blockquote>{d.get('text') or ''}{cap}</blockquote>"
    if t == "delimiter":
        return "<hr>"
    if t == "table":
        rows = [r for r in d.get("content") or [] if isinstance(r, list)]
        if not rows:
            return ""
        head = bool(d.get("withHeadings"))
        html = ""
        for i, row in enumerate(rows):
            cell = "th" if head and i == 0 else "td"
            html += "<tr>" + "".join(f"<{cell}>{c if c is not None else ''}</{cell}>" for c in row) + "</tr>"
        if head:
            return f"<table><thead>{html.split('</tr>', 1)[0]}</tr></thead><tbody>{html.split('</tr>', 1)[1]}</tbody></table>"
        return f"<table><tbody>{html}</tbody></table>"
    if t == "raw":
        return str(d.get("html") or "")
    if t == "linkTool":
        link = G.safe_url(d.get("link"), allow_other=False)
        meta = d.get("meta") if isinstance(d.get("meta"), dict) else {}
        label = escape(plain(meta.get("title")) or link)
        return f'<p><a href="{escape(link)}">{label}</a></p>' if link else ""
    if t in ("toggle", "spoiler"):
        return f"<p><b>{d.get('text') or d.get('title') or ''}</b></p>"
    return None


def _file_url(d: dict) -> str:
    f = d.get("file")
    if isinstance(f, dict):
        return str(_g(f, "url", "location", "src", default=""))
    return str(_g(d, "url", "location", "src", default=""))


def editorjs_specs(doc: Any, title: str, report: Report) -> list[dict]:
    """EditorJS hujjat → bloklar: ketma-ket matnlar bitta «Matn» blokiga, rasm/video/fayl/kod — alohida."""
    doc = _json(doc)
    blocks = doc.get("blocks") if isinstance(doc, dict) else doc if isinstance(doc, list) else None
    if blocks is None:
        text = plain(doc)
        return [{"type": "text", "data": {"title": title, "html": _paras(text)}}] if text or title else []
    out: list[dict] = []
    buf: list[str] = []
    pending = title  # blok sarlavhasi — birinchi chiqadigan elementga (matn, rasm, fayl …)

    def take() -> str:
        nonlocal pending
        t, pending = pending, ""
        return t

    def flush() -> None:
        html = "".join(buf).strip()
        buf.clear()
        if html:
            out.append({"type": "text", "data": {"title": take(), "html": html}})

    def add(spec: dict) -> None:
        if pending:
            d = spec.setdefault("data", {})
            if spec["type"] in ("image", "files", "video", "audio", "embed") and not d.get("title"):
                d["title"] = take()
            else:
                out.append({"type": "text", "data": {"title": take(), "html": ""}})
        out.append(spec)

    def element(t: str, b: dict) -> None:
        d = b.get("data") if isinstance(b.get("data"), dict) else {}
        html = _ej_html(t, d)
        if html is not None:
            buf.append(html)
            return
        flush()
        tl = t.lower()
        if tl in ("image", "simpleimage", "img", "picture"):
            url = _file_url(d)
            if url:
                cap = plain(d.get("caption"), 1000)
                add({"type": "image", "data": {"caption": cap, "url": url},
                     "fetch": {"url": url, "name": _orig_name(d) or _name_from(url, "rasm"), "kind": "image"}})
        elif tl in ("attaches", "attachment", "file", "files"):
            url = _file_url(d)
            if url:
                f = d.get("file") if isinstance(d.get("file"), dict) else {}
                name = (_orig_name(d) or str(_g(f, "name", "title", default="") or _g(d, "title", default=""))
                        or _name_from(url, "fayl"))
                add(_file_spec(url, name, plain(d.get("title"), 300)))
        elif tl == "embed":
            for spec in _embed_specs(str(_g(d, "source", "embed", "url", default="")), plain(d.get("caption"), 300)):
                add(spec)
        elif tl in ("code", "codebox"):
            add({"type": "code", "data": {"language": str(d.get("language") or ""), "code": str(d.get("code") or "")}})
        elif tl in ("warning", "alert", "callout", "note"):
            body = _rich(_g(d, "message", "text", default=""))
            head = plain(d.get("title"), 200)
            add({"type": "message", "data": {"author": head, "html": body, "tone": "warning"}})
        elif tl in ("video", "audio"):
            url = _file_url(d)
            if url:
                add(_media_spec(tl, url, plain(d.get("caption"), 300), ""))
        else:
            text = _ej_plain(b)
            if text:
                buf.append(_paras(text))
            report.warn(f"matndagi «{t}» elementi oddiy matn sifatida olindi" if text else f"matndagi «{t}» elementi bo'sh — tashlandi")

    for b in blocks:
        if not isinstance(b, dict):
            continue
        t = str(b.get("type") or "")
        try:
            element(t, b)
        except Exception as e:  # noqa: BLE001 — bitta g'alati element butun importni to'xtatmasin
            report.warn(f"matndagi «{t}» elementi o'qilmadi ({e}) — o'tkazib yuborildi")
    flush()
    if pending and not out:  # ichi bo'sh, faqat sarlavhali blok — bo'lim sarlavhasi bo'lib qoladi
        out.append({"type": "divider", "data": {"title": take()}})
    return out


def _name_from(url: str, fallback: str) -> str:
    name = unquote(Path(urlsplit(url).path).name)
    return name[:200] if name else fallback


def _orig_name(d: Any) -> str:
    """Exode fayl obyektidagi asl nom: ``{"file": {"meta": {"originalName": …}}}`` yoki ``{"meta": {…}}``."""
    if not isinstance(d, dict):
        return ""
    for src in (d.get("file"), d.get("storage"), d):
        meta = src.get("meta") if isinstance(src, dict) and isinstance(src.get("meta"), dict) else {}
        name = str(meta.get("originalName") or "").strip()
        if name:
            return name[:200]
    return ""


def _file_spec(url: str, name: str, title: str = "") -> dict:
    return {"type": "files", "data": {"title": title}, "fetch": {"url": url, "name": name, "kind": "document"},
            "fallback": {"type": "button", "data": {"text": f"📎 {name}"[:120], "url": url, "style": "outline"}}}


def _media_spec(kind: str, url: str, title: str, description: str) -> dict:
    return {"type": kind, "data": {"title": title, "url": url, "description": description},
            "fetch": {"url": url, "name": _name_from(url, kind), "kind": kind}}


HOSTED_VIDEO = ("youtube.com", "youtu.be", "vimeo.com", "kinescope.io", "rutube.ru", "vk.com", "vkvideo.ru",
                "loom.com", "drive.google.com", "dailymotion.com")


def _is_hosted(url: str) -> bool:
    host = (urlsplit(url).hostname or "").lower()
    return any(host == h or host.endswith("." + h) for h in HOSTED_VIDEO)


def _embed_specs(url: str, title: str) -> list[dict]:
    url = G.safe_url(url, allow_other=False)
    if not url:
        return []
    if _is_hosted(url):
        return [{"type": "video", "data": {"title": title, "url": url}}]
    if url.startswith("https://"):
        return [{"type": "embed", "data": {"title": title, "url": url, "height": 520}}]
    return [{"type": "button", "data": {"text": title or "Ochish", "url": url, "style": "outline"}}]


# =================================================================================== Exode bloklari
MOVED_TASK = "_practice_task"  # dars ichida bo'lmaydigan savol: convert_lesson uni amaliyotga o'tkazadi


def convert_block(block: dict, report: Report) -> list[dict]:
    btype = _key(_g(block, "type", "elementType", "contentElementType", default=""))
    title = plain(_g(block, "title", "name", default=""), 300)
    c = _json(_g(block, "content", "data", "payload", default={}))
    c = c if isinstance(c, dict) else {"value": c}
    hidden = _g(block, "hidden", "isHidden", default=False) is True or _g(block, "visible", default=True) is False

    specs = _convert(btype, title, c, block, report)
    if hidden:
        for s in specs:
            s["visible"] = False
    return specs


def _convert(btype: str, title: str, c: dict, block: dict, report: Report) -> list[dict]:
    if btype in ("editorjsblock", "editorjs", "editor"):
        return editorjs_specs(c, title, report)
    if btype in ("text", "html", "richtext", "markdown"):
        val = _g(c, "html", "text", "value", "content", default="")
        if isinstance(_json(val), (dict, list)):
            return editorjs_specs(val, title, report)
        return [{"type": "text", "data": {"title": title, "html": _rich(val)}}]
    if btype in ("taskquestion", "question", "quiz"):
        return _quiz_specs(c, title, report)
    if btype == "checklist":
        items = [plain(_g(x, "text", "title", default="") if isinstance(x, dict) else x, 500)
                 for x in _list(c, "items", "list")]
        items = [x for x in items if x]
        if not items and not title:
            report.warn("bo'sh chek-list (matnsiz) o'tkazib yuborildi")
            return []
        return [{"type": "checklist", "data": {"title": title, "items": items}}]
    if btype in ("divider", "delimiter", "separator"):
        return [{"type": "divider", "data": {"title": title}}]
    if btype in ("button", "buttons"):
        out = []
        for x in _list(c, "buttons", "items") or [c]:
            url = G.safe_url(_g(x, "link", "url", "href", default=""))
            text = plain(_g(x, "text", "title", default=""), 120)
            if url or text:
                out.append({"type": "button", "data": {"text": text or "Ochish", "url": url, "style": "primary",
                                                       "note": title if len(out) == 0 else ""}})
        return out
    if btype in ("checkpoint", "continue"):
        return [{"type": "divider", "data": {"title": plain(_g(c, "text", "title", default=""), 200) or title}}]
    if btype in ("chatmessage", "message", "chat"):
        msgs = _list(c, "messages", "items") or [c]
        html = "".join(_rich(_g(m, "text", "html", "content", default="") if isinstance(m, dict) else m) for m in msgs)
        author = plain(_g(c, "senderName", "author", "name", default=""), 100)
        return [{"type": "message", "data": {"author": author, "html": html, "tone": "info"}}] if html else []
    if btype == "video":
        url = str(_g(c, "location", "url", "src", "link", default="") or "")
        if not url:
            report.warn(f"video bloki «{title or 'nomsiz'}» ichida havola yo'q (Exode'da ham bo'sh) — tashlandi")
            return []
        desc = plain(_g(c, "description", default=""), 5000)
        if _key(c.get("type")) == "thirdparty" or _is_hosted(url):
            return [{"type": "video", "data": {"title": title, "url": url, "description": desc}}]
        spec = _media_spec("video", url, title, desc)
        if c.get("downloadProtection"):
            spec["protected"] = True
        return [spec]
    if btype == "audio":
        url = str(_g(c, "location", "url", "src", default="") or "")
        if not url:
            report.warn(f"audio bloki «{title or 'nomsiz'}» ichida fayl yo'q (Exode'da ham bo'sh) — tashlandi")
            return []
        meta = c.get("meta") if isinstance(c.get("meta"), dict) else {}
        spec = _media_spec("audio", url, title, plain(c.get("description"), 5000))
        spec["fetch"]["name"] = str(meta.get("originalName") or spec["fetch"]["name"])
        return [spec]
    if btype in ("image", "picture", "photo"):
        url = str(_g(c, "location", "url", "src", default="") or "")
        return [{"type": "image", "data": {"title": title, "caption": plain(c.get("caption"), 1000), "url": url},
                 "fetch": {"url": url, "name": _orig_name(c) or _name_from(url, "rasm"), "kind": "image"}}] if url else []
    if btype in ("file", "files", "attachment", "attachments", "document", "pdf"):
        out = []
        for f in _list(c, "files", "items") or [c]:
            url = str(_g(f, "location", "url", "src", default="") or "")
            if url:
                name = str(_g(f, "originalName", "name", "title", default="") or _orig_name(f)
                           or _name_from(url, "fayl"))
                out.append(_file_spec(url, name, title if not out else ""))
        return out
    if btype in ("iframe", "embed"):
        return _embed_specs(str(_g(c, "src", "url", "link", default="")), title)
    if btype in ("notionpage", "notion"):
        return _embed_specs(str(_g(c, "notionUrl", "url", default="")), title or "Notion")
    if btype in ("survey", "poll"):
        q = plain(_g(c, "question", "title", "text", default=""), 500) or title
        opts = [plain(_g(o, "text", "title", default="") if isinstance(o, dict) else o, 300)
                for o in _list(c, "options", "variants", "answers")]
        opts = [o for o in opts if o]
        if q and len(opts) >= 2:
            return [{"type": "poll", "data": {"question": q, "options": opts}}]
    if btype == "scorm":
        report.warn(f"SCORM paket «{title or 'nomsiz'}» ko'chirilmadi — uni Exode'dan alohida yuklab, faylini qo'shing")
        return [{"type": "message", "data": {"author": "", "tone": "warning",
                                             "html": _paras(f"Bu yerda Exode'dagi SCORM paket bor edi: {title}")}}]
    report.warn(f"«{_g(block, 'type', default='?')}» turidagi blok tanilmadi — matn sifatida saqlandi")
    text = plain(c)
    return [{"type": "text", "data": {"title": title, "html": _paras(text)}}] if text or title else []


def _quiz_specs(c: dict, title: str, report: Report) -> list[dict]:
    task = c.get("task") if isinstance(c.get("task"), dict) else c
    if task is not c and not _g(task, "answerType", "type", "taskType", "kind"):
        report.warn(f"dars ichidagi bo'sh savol bloki «{title or 'nomsiz'}» (turi yo'q) o'tkazib yuborildi")
        return []
    conv = _safe_task(task, report)
    if conv is None:
        return []
    msgs = c.get("messages") if isinstance(c.get("messages"), dict) else {}
    ok, bad = plain(msgs.get("correct"), 1000), plain(msgs.get("incorrect"), 1000)
    expl = conv.get("explanation") or (ok if ok and (not bad or bad == ok) else
                                       f"To'g'ri bo'lsa: {ok}\nNoto'g'ri bo'lsa: {bad}" if ok else bad)
    if conv["type"] not in G.QUIZ_TYPES:
        # dars ichida bu tur yo'q (masalan, moslashtirish) — savol dars amaliyotining oxiriga o'tadi
        name = conv["title"] or title or G.default_task(conv["type"])[0]
        report.warn(f"dars ichidagi savol «{name[:40]}» ({G.TASK_TYPES[conv['type']]['label']}) "
                    "amaliyot oxiriga qo'shildi")
        return [{"type": MOVED_TASK, "task": dict(conv, title=name, explanation=expl)}]
    data = {"task": {"type": conv["type"], "title": conv["title"] or title, "data": conv["data"], "explanation": expl}}
    return [{"type": "quiz", "data": data}]


# =================================================================================== mashqlar
ANSWER_TYPES = {
    "single": "single", "singlechoice": "single", "radio": "single", "one": "single", "choice": "single",
    "multiple": "multiple", "multiplechoice": "multiple", "checkbox": "multiple", "many": "multiple",
    "truefalse": "true_false", "boolean": "true_false", "yesno": "true_false",
    "short": "short", "shortanswer": "short", "input": "short", "exact": "short", "string": "short",
    "word": "short", "textinput": "short", "number": "short",
    "text": "essay", "freetext": "essay", "free": "essay", "freeanswer": "essay", "open": "essay", "essay": "essay",
    "long": "essay", "detailed": "essay", "textarea": "essay", "written": "essay", "homework": "essay",
    "file": "file", "upload": "file", "attachment": "file", "document": "file", "files": "file",
    "audio": "speaking", "voice": "speaking", "record": "speaking", "speaking": "speaking", "video": "speaking",
    "matching": "matching", "match": "matching", "pairs": "matching", "relation": "matching", "compare": "matching",
    "mapping": "matching",
    "order": "word_order", "ordering": "word_order", "sequence": "word_order", "sort": "word_order",
    "wordorder": "word_order",
    "fillgaps": "fill_gaps", "gaps": "fill_gaps", "cloze": "fill_gaps", "fill": "fill_gaps", "blanks": "fill_gaps",
    "fillblanks": "fill_gaps", "fillinblanks": "fill_gaps", "fillspaces": "fill_gaps", "fillspace": "fill_gaps",
    "arrange": "fill_gaps",
}
# Exode bo'sh joy belgisi: matn ichida |_[skip:<uuid>]_|, javoblari question.skips[] da
SKIP_RE = re.compile(r"\|_\[skip:([^\]]*)\]_\|")
TF_TRUE = G.TRUE_WORDS | {"правда", "верно"}
TF_FALSE = G.FALSE_WORDS | {"ложь", "неверно"}


def _variants(task: dict) -> list:
    q = task.get("question") if isinstance(task.get("question"), dict) else {}
    return _list(q, "variants", "options", "answers") or _list(task, "variants", "options", "answers", "choices")


def _is_correct(v: Any) -> bool:
    return isinstance(v, dict) and (_g(v, "correct", "isCorrect", "right", "isRight", default=False) is True)


def _vtext(v: Any, limit: int = 1000) -> str:
    return plain(_g(v, "text", "title", "value", default="") if isinstance(v, dict) else v, limit)


def _tf_pair(variants: list) -> bool:
    """Ikki variant — «To'g'ri / Noto'g'ri» (yoki True/False, Ha/Yo'q …) bo'lsa, haqiqiy to'g'ri-noto'g'ri savol."""
    words = TF_TRUE | TF_FALSE
    return len(variants) == 2 and all(_vtext(v, 100).casefold() in words for v in variants)


def _gap_text(src: str, skips: list, answers: Callable[[dict], list[str]], report: Report, title: str) -> str:
    """Exode ``|_[skip:…]_|`` belgilari → bizning ``[javob|muqobil]`` bo'sh joylari (matndagi [ ] → ( ))."""
    by: dict[str, dict] = {}
    for s in skips:
        for k in (s.get("uuid"), s.get("id")):
            if k:
                by[str(k)] = s

    def lit(x: str) -> str:
        return x.replace("[", "(").replace("]", ")")

    out, pos, missing = [], 0, 0
    for i, m in enumerate(SKIP_RE.finditer(src)):
        out.append(lit(src[pos:m.start()]))
        skip = by.get(m.group(0)) or by.get(m.group(1)) or by.get(f"skip:{m.group(1)}") or (
            skips[i] if i < len(skips) else None)
        alts = [lit(a.replace("|", "/")).strip() for a in (answers(skip) if skip else []) if str(a or "").strip()]
        missing += not alts
        out.append("[" + "|".join(dict.fromkeys(alts or ["?"])) + "]")
        pos = m.end()
    out.append(lit(src[pos:]))
    if missing:
        report.warn(f"bo'sh joyli savol «{title[:40]}»: {missing} ta bo'sh joyning javobi topilmadi («?» qo'yildi)")
    text = "".join(out)
    if re.search(r"<[a-zA-Z/][^>]*>|&#?\w+;", text):
        text = plain(text, 10000)
    return text.strip()


def _task_extras(task: dict) -> tuple[str, list[dict]]:
    """Savol ichidagi bloklar (Exode ``task.blocks``): matni va media fayllari (rasm/audio/video)."""
    texts: list[str] = []
    media: list[dict] = []
    for b in _ordered([x for x in _list(task, "blocks", "contentBlocks") if isinstance(x, dict)]):
        bt = _key(_g(b, "type", default=""))
        c = _json(_g(b, "content", "data", default={}))
        c = c if isinstance(c, dict) else {}
        if bt in ("editorjsblock", "editorjs", "text", "html"):
            texts.append(plain(c if "blocks" in c else _g(c, "html", "text", default=""), 3000))
            for eb in c.get("blocks") if isinstance(c.get("blocks"), list) else []:
                d = eb.get("data") if isinstance(eb, dict) and isinstance(eb.get("data"), dict) else {}
                url = _file_url(d) if str(eb.get("type", "")).lower() in ("image", "simpleimage") else ""
                if url:
                    media.append({"url": url, "name": _orig_name(d) or _name_from(url, "rasm"), "kind": "image"})
        elif bt in ("image", "audio", "video"):
            url = str(_g(c, "location", "url", "src", default="") or "")
            if url and not (bt == "video" and _is_hosted(url)):
                media.append({"url": url, "name": _orig_name(c) or _name_from(url, bt), "kind": bt})
            elif url:
                texts.append(url)
    return "\n".join(t for t in texts if t), media


def convert_task(task: dict, report: Report) -> dict | None:
    """Exode savoli → {type, title, data, points, explanation, fetch?}."""
    if not isinstance(task, dict):
        return None
    if not _g(task, "answerType", "type", "taskType", "kind") and isinstance(task.get("task"), dict):
        task = task["task"]  # amaliyot variantidagi o'ram: {"order": 1, "task": {…}}
    raw_type = _g(task, "answerType", "type", "taskType", "kind", default="")
    ttype = ANSWER_TYPES.get(_key(raw_type))
    q = task.get("question") if isinstance(task.get("question"), dict) else {}
    title_src = _g(task, "title", "text", "name", default=None)
    if title_src is None:
        title_src = _g(q, "title", "text", "content", default="")
    body = _g(task, "description", "body", "content", default=None)
    title = plain(title_src, 2000)
    bj = _json(body)
    extra = plain(bj, 3000) if body is not None and (not isinstance(bj, dict) or "blocks" in bj) else ""
    if extra and extra not in title:
        title = f"{title}\n\n{extra}".strip()
    btext, bmedia = _task_extras(task)
    if btext and btext not in title:
        title = f"{title}\n\n{btext}".strip()
    fetch = None
    for src in (title_src, body):
        img = _first_image(src)
        if img:
            fetch = {"url": img, "name": _name_from(img, "rasm"), "kind": "image"}
            break
    if fetch is None and bmedia:
        fetch = bmedia[0]
    if len(bmedia) > 1:
        report.warn(f"savol «{title[:40]}» ichida {len(bmedia)} ta fayl bor — birinchisi olindi")
    variants = _variants(task)
    if ttype is None:
        ttype = "multiple" if sum(_is_correct(v) for v in variants) > 1 else "single" if variants else "essay"
        if raw_type:
            report.warn(f"«{raw_type}» turidagi savol «{title[:40]}» — {G.TASK_TYPES[ttype]['label']} sifatida olindi")
    if ttype == "true_false" and variants and not _tf_pair(variants):
        ttype = "single"  # Exode «Boolean»: variantlari boshqa so'zlar bo'lsa — bitta javobli savol
    explanation = plain(_g(task, "explanation", "comment", "hint", "solution", default=""), 3000)
    if not explanation:
        parts = [plain(_g(b, "content", "data", default=""), 3000) for b in _list(task, "explanationBlocks")
                 if isinstance(b, dict)]
        explanation = "\n".join(p for p in parts if p)[:3000]
    review = plain(_g(task, "reviewInstruction", default=""), 3000)  # o'qituvchi uchun baholash mezoni
    if review and review not in explanation:
        explanation = "\n".join(x for x in (explanation, f"Baholash mezoni: {review}") if x)[:3000]
    points =_g(task, "maxPoint", "points", "point", "score", default=1)

    data: dict
    if ttype in ("single", "multiple"):
        options, correct = [], []
        for i, v in enumerate(variants):
            oid = f"o{i + 1}"
            options.append({"id": oid, "text": _vtext(v)})
            if _is_correct(v):
                correct.append(oid)
        if options and not any(o["text"] for o in options) and not fetch:
            report.warn(f"savol «{title[:40]}» to'ldirilmagan (variantlari bo'sh) — o'tkazib yuborildi")
            return None
        if len(options) < 2:
            report.warn(f"savol «{title[:40]}» variantlari yetarli emas — yozma javobga aylantirildi")
            ttype, data = "essay", {}
        elif not correct:
            report.warn(f"savol «{title[:40]}» to'g'ri javobi belgilanmagan — birinchi variant qo'yildi, tekshiring")
            data = {"options": options, "correct": "o1" if ttype == "single" else ["o1"]}
        elif ttype == "single" and len(correct) > 1:
            ttype, data = "multiple", {"options": options, "correct": correct}
        else:
            data = {"options": options, "correct": correct[0] if ttype == "single" else correct}
    elif ttype == "true_false":
        val = _g(task, "correct", "answer", default=None)
        if val is None and variants:
            right = next((v for v in variants if _is_correct(v)), None)
            if right is None:
                report.warn(f"to'g'ri/noto'g'ri savol «{title[:40]}» javobi belgilanmagan — «To'g'ri» qo'yildi, tekshiring")
            val = _vtext(right, 100).casefold() in TF_TRUE if right else True
        data = {"correct": bool(val) if not isinstance(val, str) else val.strip().casefold() in TF_TRUE}
    elif ttype == "short":
        accepted = [_vtext(v, 300) for v in variants if not isinstance(v, dict) or _is_correct(v) or "correct" not in v]
        accepted += [plain(a, 300) for a in _list(task, "correctAnswers", "accepted", "answersList")]
        single = _g(task, "correctAnswer", "answer", default=None)
        if isinstance(single, str):
            accepted.append(plain(single, 300))
        accepted = [a for a in dict.fromkeys(accepted) if a]
        checking = q.get("checking") if isinstance(q.get("checking"), dict) else None
        any_answer = bool(checking and checking.get("correctAnyUserAnswer"))
        if any_answer:
            report.warn(f"qisqa javobli savol «{title[:40]}»: Exode'da istalgan javob qabul qilinardi — "
                        "mos kelmagan javoblar o'qituvchi tekshiruviga tushadi")
        if accepted and checking is not None:
            data = {"accepted": accepted, "case_sensitive": bool(checking.get("caseSensitive")) and not any_answer,
                    "manual_if_wrong": any_answer}
        elif accepted:
            data = {"accepted": accepted, "manual_if_wrong": True}
        else:
            ttype, data = "essay", {}
    elif ttype == "matching":
        pairs, distractors = [], []
        for v in _list(task, "pairs") or variants:
            if not isinstance(v, dict):
                continue
            if isinstance(v.get("first"), (dict, str)) or isinstance(v.get("second"), (dict, str)):
                left, right = _vtext(v.get("first"), 500), _vtext(v.get("second"), 500)  # Exode «Mapping»
            else:
                left = plain(_g(v, "left", "text", "question", "key", default=""), 500)
                right = plain(_g(v, "right", "match", "answer", "value", default=""), 500)
            if left and right:
                pairs.append({"left": left, "right": right})
            elif right:
                distractors.append(right)  # juftsiz o'ng tomon — chalg'ituvchi variant
            elif left:
                pairs.append({"left": left, "right": ""})
        data = {"pairs": pairs, "distractors": distractors} if len(pairs) >= 2 else {}
        if not data:
            report.warn(f"moslashtirish savoli «{title[:40]}» juftlari o'qilmadi — yozma javobga aylantirildi")
            ttype = "essay"
    elif ttype == "word_order":
        items = [x for x in (_vtext(v, 300) for v in variants) if x]
        if items:
            data = {"accepted": [" ".join(items)]}
        else:
            ttype, data = "essay", {}
    elif ttype == "fill_gaps":
        tws = _g(q, "textWithSkips", default=None) or _g(task, "textWithSkips", default=None)
        if isinstance(tws, str):
            ttype, data, title = _exode_gaps(task, q, tws, _key(raw_type) == "arrange", title, report)
        else:
            text = plain(_g(task, "gapsText", "template", "textWithGaps", default="") or title_src, 10000)
            if G.GAP_RE.search(text):
                data, title = {"text": text, "mode": "input"}, plain(_g(task, "instruction", default="") or "Bo'sh joylarni to'ldiring", 2000)
            else:
                report.warn(f"bo'sh joyli savol «{title[:40]}» formati tanilmadi — yozma javobga aylantirildi")
                ttype, data = "essay", {}
    elif ttype == "file":
        ttype, data = "essay", {"allow_file": True}
    elif ttype == "speaking":
        data = {"max_seconds": 180}
    elif ttype == "essay":
        kinds = {_key(x) for x in _list(task, "contentTypes")}
        data = {"allow_file": True} if kinds - {"text", ""} else {}  # Exode «Detailed»: rasm/fayl/audio ham mumkin
    else:
        data = {}
    return {"type": ttype, "title": title, "data": data, "points": points, "explanation": explanation, "fetch": fetch}


def _exode_gaps(task: dict, q: dict, tws: str, arrange: bool, title: str, report: Report) -> tuple[str, dict, str]:
    """Exode «FillSpaces» (yozib yoki ro'yxatdan tanlab to'ldirish) va «Arrange» (so'zlarni joyiga qo'yish)."""
    skips = [s for s in _list(q, "skips") or _list(task, "skips") if isinstance(s, dict)]
    extra: list[str] = []
    bank = arrange

    def answers(skip: dict) -> list[str]:
        nonlocal bank
        words = [w for w in _list(skip, "words", "variants", "options") if isinstance(w, dict)]
        good = [_vtext(w, 100) for w in words if _is_correct(w)]
        bad = [_vtext(w, 100) for w in words if not _is_correct(w)]
        if not arrange and (_key(skip.get("type")) == "select" or any(bad)):
            bank = True  # ochiladigan ro'yxat → so'zlar banki: to'g'ri javob va noto'g'ri variantlar o'sha-o'sha
            extra.extend(b for b in bad if b)
        text = plain(skip.get("text"), 100)
        return ([text] if arrange and text else []) or [x for x in good if x] or ([text] if text else [])

    text = _gap_text(tws, skips, answers, report, title)
    if arrange:
        extra += [_vtext(f, 100) for f in _list(q, "fakeSkips") or _list(task, "fakeSkips")]
    extra = [x for x in dict.fromkeys(extra) if x]
    if G.GAP_RE.search(text):
        default = "So'zlarni joyiga qo'ying" if arrange else "Bo'sh joylarni to'ldiring"
        return "fill_gaps", {"text": text, "mode": "bank" if bank else "input", "extra_words": extra}, title or default
    words = [plain(s.get("text"), 100) for s in skips if plain(s.get("text"), 100)]
    if arrange and words:
        return "word_order", {"accepted": [" ".join(words)], "distractors": extra}, title or "So'zlarni tartib bilan qo'ying"
    report.warn(f"bo'sh joyli savol «{title[:40]}» matnida bo'sh joy topilmadi — yozma javobga aylantirildi")
    return "essay", {}, title


def _first_image(src: Any) -> str | None:
    src = _json(src)
    if isinstance(src, dict) and isinstance(src.get("blocks"), list):
        for b in src["blocks"]:
            if isinstance(b, dict) and str(b.get("type", "")).lower() in ("image", "simpleimage"):
                url = _file_url(b.get("data") if isinstance(b.get("data"), dict) else {})
                if url:
                    return url
        return None
    m = re.search(r"<img[^>]+src=[\"']([^\"']+)", str(src or ""))
    return m.group(1) if m else None


RESULT_MODES = {"showcorrect": "learning", "showincorrect": "test", "resultonly": "exam"}


def _safe_task(t: Any, report: Report) -> dict | None:
    """convert_task; kutilmagan tuzilmali savol butun importni to'xtatmaydi — yozma javob bo'lib qoladi."""
    try:
        return convert_task(t, report)
    except Exception as e:  # noqa: BLE001 — g'alati savol importni to'xtatmasin
        task = t.get("task") if isinstance(t, dict) and isinstance(t.get("task"), dict) else t
        title = plain(_g(task, "title", default="") if isinstance(task, dict) else "", 2000) or "Savol"
        report.warn(f"savol «{title[:40]}» o'qilmadi ({e}) — yozma javob sifatida qo'shildi, tekshiring")
        return {"type": "essay", "title": title, "data": {}, "points": 1, "explanation": "", "fetch": None}


def convert_practice(p: Any, report: Report) -> tuple[dict, list[dict]]:
    """Amaliyot sozlamalari (p_*) va topshiriqlar (variant raqami bilan)."""
    p = _json(p)
    if not isinstance(p, dict):
        return {"p_enabled": False}, []
    groups: list[tuple[int, list]] = []
    variants = [v for v in _list(p, "variants") if not (isinstance(v, dict) and v.get("active") is False)]
    if variants and all(isinstance(v, dict) and isinstance(_json(_g(v, "tasks", "questions")), list) for v in variants):
        groups = [(i + 1, _list(v, "tasks", "questions")) for i, v in enumerate(_ordered(variants))]
    else:
        tasks = _list(p, "tasks", "questions", "items")
        ids: dict[Any, int] = {}
        by: dict[int, list] = {}
        for t in tasks:
            vid = _g(t, "variantId", "variant", default=None) if isinstance(t, dict) else None
            num = ids.setdefault(vid, len(ids) + 1)
            by.setdefault(num, []).append(t)
        groups = sorted(by.items())
    out = []
    for num, tasks in groups[:20]:
        for t in _ordered(tasks):
            conv = _safe_task(t, report)
            if conv:
                conv["variant"] = num
                out.append(conv)
    desc = "\n\n".join(x for x in (plain(p.get("name"), 300), plain(p.get("description"), 10000)) if x)
    fields = {
        "p_enabled": bool(out),
        "p_mode": RESULT_MODES.get(_key(p.get("resultMode")), "learning"),
        "p_display": "list" if _key(p.get("questionMode")) in ("", "list", "all", "page") else "sequential",
        "p_description": desc,
        "p_pass": p.get("passThreshold") or None,
        "p_attempts": p.get("maxAttempts") or None,
        "p_time_min": p.get("timeLimitInMinutes") or None,
        "p_deadline_days": p.get("deadlineInDays") or None,
        "p_shuffle_tasks": _key(p.get("variantMode")) == "random" and len(groups) <= 1,
        "p_shuffle_options": _g(p, "shuffleOptions", "shuffleVariants", default=False) is True,  # Exode tartibi
    }
    return fields, out


# =================================================================================== kurs
def lessons_of(module: dict) -> list:
    return _ordered(_list(module, "lessons", "children", "items"))


def blocks_of(lesson: dict) -> list:
    return _ordered(_list(lesson, "blocks", "contentElements", "elements", "content", "contents"))


def convert_lesson(lesson: dict, report: Report) -> dict:
    title = plain(_g(lesson, "name", "title", default=""), 200) or "Dars"
    specs: list[dict] = []
    desc = plain(_g(lesson, "description", default=""), 5000)
    if desc:
        specs.append({"type": "text", "data": {"title": "", "html": _paras(desc)}})
    for b in blocks_of(lesson):
        if isinstance(b, dict):
            try:
                specs.extend(convert_block(b, report))
            except Exception as e:  # noqa: BLE001 — bitta g'alati blok butun importni to'xtatmasin
                report.warn(f"«{_g(b, 'type', default='?')}» bloki o'qilmadi ({e}) — o'tkazib yuborildi")
    practice = _g(lesson, "practice", "lessonPractice", default=None)
    if practice is None and isinstance(_g(lesson, "tasks", "questions"), list):
        practice = {"tasks": _list(lesson, "tasks", "questions")}
    fields, tasks = convert_practice(practice, report)
    moved = [s["task"] for s in specs if s.get("type") == MOVED_TASK]
    if moved:
        specs = [s for s in specs if s.get("type") != MOVED_TASK]
        if "p_mode" not in fields:
            fields, _ = convert_practice({}, report)
        fields["p_enabled"] = True
        for v in sorted({t.get("variant", 1) for t in tasks} or {1}):  # har bir variant oxiriga
            tasks.extend(dict(t, variant=v) for t in moved)
    pinned = []
    for m in _list(lesson, "medias", "attachments", "pinned"):
        st = m.get("storage") if isinstance(m, dict) and isinstance(m.get("storage"), dict) else m
        url = str(_g(st, "location", "url", "src", default="") or "") if isinstance(st, dict) else ""
        if url:
            name = _orig_name(st) or str(_g(m, "originalName", "name", "title", default="") or "") or _name_from(url, "fayl")
            pinned.append({"url": url, "name": name[:200], "kind": "document"})
    return {"title": title, "status": _status(_g(lesson, "status", default="")), "blocks": specs,
            "practice": fields, "tasks": tasks, "pinned": pinned, "id": _g(lesson, "id", "lessonId", default=None)}


def _empty_lesson(conv: dict) -> bool:
    """Darsda ko'rinadigan narsa yo'q: faqat sarlavha-ajratgichlar, mashq va fayl yo'q."""
    return not conv["tasks"] and not conv["pinned"] and all(b.get("type") == "divider" for b in conv["blocks"])


def convert_course(course: dict, report: Report) -> dict:
    cid = _g(course, "id", "courseId", default=None)
    title = plain(_g(course, "name", "title", default=""), 200) or "Exode kursi"
    desc = plain(_g(course, "description", default=""), 5000)
    modules = []
    for md in _ordered(_list(course, "modules", "tree", "sections")):
        if not isinstance(md, dict):
            continue
        mtitle = plain(_g(md, "name", "title", default=""), 200) or "Modul"
        report.where = f"{title} → {mtitle}"
        lessons = []
        for ld in lessons_of(md):
            if isinstance(ld, dict):
                report.where = f"{title} → {mtitle} → {plain(_g(ld, 'name', 'title', default=''), 60)}"
                conv = convert_lesson(ld, report)
                if ld.get("moduleContent") and _empty_lesson(conv):
                    # Exode'da modul sahifasi yoqilgan, lekin unda faqat bo'sh blok — alohida dars qilinmaydi
                    report.warn("modul sahifasida faqat bo'sh blok bor — alohida dars qilinmadi")
                    continue
                lessons.append(conv)
        modules.append({"title": mtitle, "status": _status(_g(md, "status", default="")), "lessons": lessons})
    loose = [x for x in _list(course, "lessons") if isinstance(x, dict)]
    if loose and not modules:
        report.where = title
        modules.append({"title": "Darslar", "status": "published",
                        "lessons": [convert_lesson(x, report) for x in _ordered(loose)]})
    report.where = title
    for note in _list(course, "importNotes"):
        report.warn(str(note))
    report.where = ""
    stars = {k: G.clamp_int(course.get(src), 0, hi, None) for k, src, hi in
             (("stars_per_lesson", "starsPerLesson", 1000), ("stars_per_point", "starsPerPoint", 100))}
    stars = {k: v for k, v in stars.items() if v is not None}
    return {"source": f"exode:{cid}" if cid is not None else None, "id": cid, "title": title,
            "short": desc[:500], "description": _paras(desc), "modules": modules, "stars": stars}


def _most(values: list) -> Any:
    vals = [v for v in values if isinstance(v, (int, float)) and not isinstance(v, bool)]
    return Counter(vals).most_common(1)[0][0] if vals else None


def from_course_export(p: dict) -> dict:
    """``exode-course-export`` → ``exode-export`` kursi (modullar → darslar → bloklar, amaliyot).

    Tuzilma ``items`` ro'yxatida: ``parentId`` yo'q — modul, bor — shu modulning darsi (``order`` bo'yicha). Modulning
    o'zida kontent yoki amaliyot bo'lsa (``withContent``/``withPractice``) — u modulning birinchi darsi ham bo'ladi.
    Chuqurroq ichma-ich darslar yuqoridagi modulga, moduli topilmaganlari «Boshqa darslar» moduliga tushadi."""
    course = p.get("course") if isinstance(p.get("course"), dict) else {}
    contents = _json(p.get("lessons"))
    contents = contents if isinstance(contents, dict) else {}
    practices = _json(p.get("practices"))
    practices = practices if isinstance(practices, dict) else {}
    items = [x for x in _list(p, "items") if isinstance(x, dict)]
    items.sort(key=lambda x: (not isinstance(x.get("order"), (int, float)), x.get("order") or 0))
    by_id = {str(x.get("id")): x for x in items}

    def pub(it: dict) -> str:
        return "Published" if it.get("isPublished", True) is not False else "Draft"

    def lesson(it: dict) -> dict:
        key = str(it.get("id"))
        c = contents.get(key) if isinstance(contents.get(key), dict) else {}
        out = {"id": it.get("id"), "name": it.get("name") or c.get("name") or "", "status": pub(it),
               "description": c.get("description") or "", "blocks": _list(c, "blocks"), "medias": _list(c, "medias")}
        if isinstance(practices.get(key), dict):
            out["practice"] = practices[key]
        return out

    notes: list[str] = []

    def has_content(it: dict) -> bool:
        c = contents.get(str(it.get("id")))
        filled = isinstance(c, dict) and bool(_list(c, "blocks") or _list(c, "medias") or plain(c.get("description")))
        if "withContent" not in it and "withPractice" not in it:
            return filled
        on = bool(it.get("withContent") or it.get("withPractice"))
        if filled and not on:  # Exode'da modul sahifasi o'chirilgan — o'quvchi bu kontentni ko'rmaydi
            notes.append(f"«{it.get('name') or 'modul'}» modulida Exode'da yashirilgan kontent bor "
                         f"({len(_list(c, 'blocks'))} blok) — Exode'dagi kabi ko'chirilmadi")
        return on

    def root(it: dict) -> str | None:
        seen: set[str] = set()
        while it.get("parentId") is not None:
            pid = str(it["parentId"])
            if pid in seen or pid not in by_id:
                return None
            seen.add(pid)
            it = by_id[pid]
        return str(it.get("id"))

    modules: list[dict] = []
    mods: dict[str, dict] = {}
    for it in items:
        if it.get("parentId") is None:
            m = {"id": it.get("id"), "name": it.get("name") or "", "status": pub(it), "lessons": []}
            if has_content(it):
                m["lessons"].append(dict(lesson(it), moduleContent=True))
            modules.append(m)
            mods[str(it.get("id"))] = m
    orphans = []
    for it in items:
        if it.get("parentId") is not None:
            m = mods.get(root(it) or "")
            (m["lessons"] if m is not None else orphans).append(lesson(it))
    if orphans:
        modules.append({"id": None, "name": "Boshqa darslar", "status": "Published", "lessons": orphans})
    stars_lesson = _most([_g(c.get("settings"), "starsForCompletion") for c in contents.values() if isinstance(c, dict)])
    stars_point = _most([pr.get("starsPerTaskPoint") for pr in practices.values() if isinstance(pr, dict)])
    return {"id": _g(course, "id", "courseId", default=None), "name": course.get("name") or "",
            "description": course.get("description") or "", "modules": modules,
            "starsPerLesson": stars_lesson, "starsPerPoint": stars_point, "importNotes": notes}


def courses_from_payload(payload: Any) -> list[dict]:
    """``exode-export`` fayli, bitta kurs yoki kurslar ro'yxati."""
    payload = _json(payload)
    if isinstance(payload, list):
        return [c for c in payload if isinstance(c, dict)]
    if not isinstance(payload, dict):
        raise L.LmsError("Fayl JSON emas yoki bo'sh")
    if isinstance(payload.get("courses"), list):
        return [c for c in payload["courses"] if isinstance(c, dict)]
    if payload.get("format") == COURSE_EXPORT or (isinstance(payload.get("items"), list)
                                                  and isinstance(payload.get("lessons"), dict)):
        return [from_course_export(payload)]
    if isinstance(payload.get("course"), dict):
        c = dict(payload["course"])
        c.setdefault("modules", payload.get("modules") or payload.get("tree") or [])
        return [c]
    if isinstance(payload.get("modules"), list):
        return [payload]
    raise L.LmsError("Exode eksport fayli tanilmadi: «courses» ro'yxati topilmadi")


def summary(courses: list[dict]) -> list[dict]:
    """Ko'chirishdan oldin ko'rinish: har kursda nechta modul/dars/blok/mashq/fayl."""
    out = []
    for c in courses:
        rep = Report()
        conv = convert_course(c, rep)
        lessons = [x for m in conv["modules"] for x in m["lessons"]]
        out.append({"source": conv["source"], "title": conv["title"], "modules": len(conv["modules"]),
                    "lessons": len(lessons), "blocks": sum(len(x["blocks"]) for x in lessons),
                    "tasks": sum(len(x["tasks"]) for x in lessons),
                    "media": sum(1 for x in lessons for b in x["blocks"] if b.get("fetch"))
                    + sum(1 for x in lessons for t in x["tasks"] if t.get("fetch"))
                    + sum(len(x.get("pinned") or []) for x in lessons),
                    "warnings": len(rep.warnings)})
    return out


# =================================================================================== yozish
async def _resolve(session: AsyncSession, spec: dict, fetch: Fetcher | None, report: Report) -> dict | None:
    """Fayl kerak bo'lgan blok: yuklab olinadi → material_id; bo'lmasa havola yoki zaxira blok."""
    f = spec.get("fetch")
    btype, data = spec["type"], dict(spec.get("data") or {})
    if not f:
        return {"type": btype, "data": data, "visible": spec.get("visible", True)}
    mid = None
    if fetch is not None and f.get("url"):
        mid = await fetch(session, f["url"], f.get("name") or "", f.get("kind") or "document")
        if mid:
            report.counts["media_ok"] += 1
        else:
            report.counts["media_failed"] += 1
            report.warn(f"fayl yuklab olinmadi, asl havola qoldi: {f['url'][:160]}")
    if mid:
        if btype == "files":
            data["material_ids"] = [mid]
        else:
            data["material_id"] = mid
            if btype in ("image", "video", "audio") and not spec.get("protected"):
                data["url"] = ""
        return {"type": btype, "data": data, "visible": spec.get("visible", True)}
    if btype == "files" or (btype in ("video", "audio", "image") and not G.safe_url(data.get("url"), allow_other=False)):
        fb = spec.get("fallback") or {"type": "button", "data": {"text": f"📎 {f.get('name') or 'Fayl'}"[:120],
                                                                 "url": f.get("url", ""), "style": "outline"}}
        return {"type": fb["type"], "data": dict(fb["data"]), "visible": spec.get("visible", True)}
    return {"type": btype, "data": data, "visible": spec.get("visible", True)}


async def write_course(session: AsyncSession, actor: User, conv: dict, report: Report, *,
                       fetch: Fetcher | None = None, replace: bool = False, publish: bool = False,
                       course_fields: dict | None = None) -> LmsCourse | None:
    L.need(actor, "courses.import")
    if conv.get("source"):
        old = await session.scalar(select(LmsCourse).where(LmsCourse.source == conv["source"]))
        if old is not None:
            if not replace:
                report.skipped.append({"title": conv["title"], "id": old.id, "reason": "avval ko'chirilgan"})
                return None
            await audit(session, actor, "lms.course.delete", "lms_course", old.id, {"title": old.title, "exode": True})
            await L._delete_course_rows(session, old.id)
    stars = conv.get("stars") or {}
    c = await L.create_course(session, actor, conv["title"], dict(
        stars, short=conv.get("short") or "", description=conv.get("description") or "",
        status="published" if publish else "draft", gamification=any(v > 0 for v in stars.values()),
        **(course_fields or {})))
    c.source = conv.get("source")
    for m in list(await session.scalars(select(LmsModule).where(LmsModule.course_id == c.id))):
        await session.delete(m)
    await session.flush()
    report.counts["courses"] += 1
    for md in conv["modules"]:
        m = await L.create_module(session, actor, c, md["title"])
        m.status = md["status"]
        report.counts["modules"] += 1
        for ld in md["lessons"]:
            report.where = f"{conv['title']} → {md['title']} → {ld['title']}"
            x = await L.create_lesson(session, actor, m, ld["title"])
            await L.update_lesson(session, actor, x, dict(ld["practice"], status=ld["status"]))
            report.counts["lessons"] += 1
            prev = None
            for spec in ld["blocks"]:
                r = await _resolve(session, spec, fetch, report)
                if r is None:
                    continue
                if (r["type"] == "files" and prev is not None and prev.type == "files" and r["visible"] == prev.visible
                        and not r["data"].get("title")):
                    ids = list(prev.data.get("material_ids") or []) + list(r["data"].get("material_ids") or [])
                    prev.data = L.normalize_block("files", dict(prev.data, material_ids=ids))
                    continue
                try:
                    b = await L.create_block(session, actor, x, r["type"], data=r["data"])
                except L.LmsError as e:
                    report.warn(f"blok yozilmadi ({r['type']}): {e}")
                    continue
                b.visible = bool(r["visible"])
                prev = b
                report.counts["blocks"] += 1
            pins = []
            for f in ld.get("pinned") or []:
                mid = await fetch(session, f["url"], f["name"], f["kind"]) if fetch is not None else None
                if mid:
                    report.counts["media_ok"] += 1
                    pins.append(mid)
                    continue
                if fetch is not None:
                    report.counts["media_failed"] += 1
                    report.warn(f"biriktirilgan fayl yuklab olinmadi, havolasi qoldi: {f['url'][:160]}")
                try:  # yuklab bo'lmasa — dars oxirida Exode havolasi bilan tugma
                    await L.create_block(session, actor, x, "button", data={
                        "text": f"📎 {f['name']}"[:120], "url": f["url"], "style": "outline"})
                    report.counts["blocks"] += 1
                except L.LmsError as e:
                    report.warn(f"biriktirilgan fayl havolasi yozilmadi: {e}")
            if pins:
                await L.update_lesson(session, actor, x, {"pinned": pins})
            for td in ld["tasks"]:
                media_id = None
                if td.get("fetch") and fetch is not None:
                    media_id = await fetch(session, td["fetch"]["url"], td["fetch"]["name"],
                                           td["fetch"].get("kind") or "image")
                    report.counts["media_ok" if media_id else "media_failed"] += 1
                    if not media_id:
                        report.warn(f"savol fayli yuklab olinmadi: {td['fetch']['url'][:160]}")
                await L.create_task(session, actor, x, td["type"], variant=td.get("variant", 1), title=td["title"],
                                    data=td["data"], points=td.get("points") or 1,
                                    explanation=td.get("explanation") or "", media_id=media_id)
                report.counts["tasks"] += 1
    report.where = ""
    report.created.append({"id": c.id, "title": c.title})
    await audit(session, actor, "lms.exode.import", "lms_course", c.id, {"source": conv.get("source")})
    return c


async def import_payload(session: AsyncSession, actor: User, payload: Any, *, fetch: Fetcher | None = None,
                         replace: bool = False, publish: bool = False, only: set[str] | None = None,
                         report: Report | None = None) -> Report:
    """Bitta sessiyada (testlar va kichik fayllar uchun). Server ishida — ``run_job``."""
    report = report or Report()
    for course in courses_from_payload(payload):
        conv = convert_course(course, report)
        if only is not None and conv["source"] not in only:
            continue
        await write_course(session, actor, conv, report, fetch=fetch, replace=replace, publish=publish)
    return report


# =================================================================================== fayllarni yuklab olish
class _Retry(Exception):
    """Server vaqtincha javob bermadi (429/5xx) — qayta urinib ko'riladi."""


class MediaFetcher:
    """Exode'dagi rasm/audio/video/fayllarni serverga yuklab, Ta'lim kutubxonasiga qo'shadi.

    Bir fayl ikki marta yuklanmaydi (``Material.source``). Ichki tarmoq manzillari (localhost, 10.x, …) rad etiladi.
    HTML sahifa yoki HLS (.m3u8) kelsa — fayl emas, havola qoldiriladi."""

    def __init__(self, ctx, actor: User, *, folder: str = "Exode", base_url: str = "", allow_private: bool = False,
                 timeout: float = 3600) -> None:
        self.ctx, self.actor, self.folder = ctx, actor, folder[:120]
        self.base_url = base_url
        self.allow_private = allow_private
        self.timeout = timeout
        self.attempts, self.backoff = 3, 1.5
        self.cache: dict[str, int | None] = {}
        self.root = Path(ctx.config.materials_dir)
        self.limit = MS.max_bytes(ctx)
        self._http = None

    async def close(self) -> None:
        if self._http is not None:
            await self._http.close()
            self._http = None

    def absolute(self, url: str) -> str:
        url = (url or "").strip()
        if url.startswith("//"):
            url = "https:" + url
        if not re.match(r"^https?://", url, re.IGNORECASE) and self.base_url:
            url = urljoin(self.base_url.rstrip("/") + "/", url.lstrip("/"))
        if re.match(r"^https?://", url, re.IGNORECASE):  # Exode fayl nomlarida bo'sh joy va kirill harflar bo'ladi
            p = urlsplit(url)
            url = urlunsplit((p.scheme, p.netloc, quote(unquote(p.path), safe="/:@!$&'()*+,;=-._~"),
                              quote(p.query, safe="=&%/:+,;@!$'()*-._~?"), ""))
        return url

    @staticmethod
    def source_key(url: str) -> str:
        p = urlsplit(url)
        return f"{p.scheme}://{p.netloc}{p.path}"[:1000]

    async def _public_host(self, host: str) -> bool:
        if self.allow_private:
            return True
        if not host or host.lower() in ("localhost",) or host.lower().endswith(".local"):
            return False
        try:
            infos = await asyncio.get_running_loop().getaddrinfo(host, None, type=socket.SOCK_STREAM)
        except OSError:
            return False
        for info in infos:
            ip = ipaddress.ip_address(info[4][0])
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast \
                    or ip.is_unspecified:
                return False
        return True

    async def __call__(self, session: AsyncSession, url: str, name: str, kind: str) -> int | None:
        url = self.absolute(url)
        if not re.match(r"^https?://\S+$", url):
            return None
        key = self.source_key(url)
        if key in self.cache:
            return self.cache[key]
        old = await session.scalar(select(Material.id).where(Material.source == key, Material.deleted_at.is_(None),
                                                             Material.file_path.is_not(None)).limit(1))
        if old:
            self.cache[key] = old
            return old
        import aiohttp

        mid = None
        for attempt in range(self.attempts):
            try:
                mid = await self._download(session, url, key, name, kind)
                break
            except (TimeoutError, _Retry, OSError, aiohttp.ClientError) as e:  # tarmoq uzilishi, 5xx — biroz kutib qayta urinish
                log.warning("Exode fayli yuklanmadi (%s-urinish) %s: %s", attempt + 1, url[:200], e)
                if attempt + 1 < self.attempts:
                    await asyncio.sleep(self.backoff * (attempt + 1))
            except Exception as e:  # noqa: BLE001 — boshqa xato kursni to'xtatmasin
                log.warning("Exode fayli yuklanmadi %s: %s", url[:200], e)
                break
        self.cache[key] = mid
        return mid

    async def _download(self, session: AsyncSession, url: str, key: str, name: str, kind: str) -> int | None:
        import aiohttp

        if not await self._public_host(urlsplit(url).hostname or ""):
            log.warning("Exode fayli: ichki manzil rad etildi %s", url[:200])
            return None
        if self._http is None:
            self._http = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=self.timeout, sock_read=180),
                                               headers={"User-Agent": "Mozilla/5.0 (compatible; LisanImport/1.0)"})
        async with self._http.get(url, allow_redirects=True, max_redirects=5) as resp:
            if resp.status in (429, 500, 502, 503, 504):
                raise _Retry(f"HTTP {resp.status}")
            if resp.status != 200:
                return None
            if not await self._public_host(resp.url.host or ""):
                return None
            mime = (resp.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            if mime.startswith("text/html") or "mpegurl" in mime:
                return None
            size = int(resp.headers.get("Content-Length") or 0)
            if size > self.limit:
                log.warning("Exode fayli juda katta (%s bayt) %s", size, url[:200])
                return None
            fname = self._filename(name, url, resp.headers.get("Content-Disposition") or "", mime)
            rel = MS.new_disk_name(fname)
            dest = self.root / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            got = 0
            try:
                with dest.open("wb") as fh:
                    async for chunk in resp.content.iter_chunked(256 * 1024):
                        got += len(chunk)
                        if got > self.limit:
                            raise ValueError("fayl hajmi chegaradan katta")
                        fh.write(chunk)
            except BaseException:
                dest.unlink(missing_ok=True)
                raise
            if got == 0:
                dest.unlink(missing_ok=True)
                return None
        mime = mime if mime and mime != "application/octet-stream" else (mimetypes.guess_type(fname)[0] or mime)
        mkind = ("photo" if mime.startswith("image/") else "video" if mime.startswith("video/")
                 else "audio" if mime.startswith("audio/") else "document")
        m = Material(author_id=self.actor.id, library=True, folder=self.folder, public=False, kind=mkind,
                     title=MS.title_from(fname, "Fayl"), file_path=rel, file_name=fname[:200], mime=mime[:100] or None,
                     size=got, source=key)
        session.add(m)
        await session.flush()
        return m.id

    @staticmethod
    def _filename(name: str, url: str, disposition: str, mime: str) -> str:
        m = re.search(r"filename\*=UTF-8''([^;]+)|filename=\"?([^\";]+)", disposition, re.IGNORECASE)
        cand = (name or "").strip()
        if not cand and m:
            cand = unquote(m.group(1) or m.group(2) or "")
        if not cand:
            cand = _name_from(url, "fayl")
        cand = re.sub(r"[\\/\x00-\x1f]", "_", cand).strip()[:180] or "fayl"
        if not Path(cand).suffix and mime:
            ext = mimetypes.guess_extension(mime) or ""
            cand += ext
        return cand


# =================================================================================== fon ishi (panel)
async def load_state(session: AsyncSession) -> dict:
    row = await session.get(Setting, STATE_KEY)
    return dict(row.value) if row and isinstance(row.value, dict) else {}


async def save_state(ctx, state: dict) -> None:
    async with ctx.sessionmaker() as s:
        row = await s.get(Setting, STATE_KEY)
        if row is None:
            s.add(Setting(key=STATE_KEY, value=state))
        else:
            row.value = state
            row.updated_at = utcnow()
        await s.commit()


def is_running(ctx) -> bool:
    task = ctx.extra.get("exode_task")
    return task is not None and not task.done()


async def run_job(ctx, actor_id: int, payload: Any, *, replace: bool = False, publish: bool = False,
                  media: bool = True, only: set[str] | None = None, course_fields: dict | None = None) -> dict:
    """Har kurs alohida tranzaksiyada yoziladi: biri xato bo'lsa, qolganlari ko'chaveradi."""
    courses = courses_from_payload(payload)
    if only is not None:
        courses = [c for c in courses if f"exode:{_g(c, 'id', 'courseId')}" in only]
    base = str(payload.get("media_base") or "") if isinstance(payload, dict) else ""
    report = Report()
    state = {"status": "running", "started_at": utcnow().isoformat(timespec="seconds") + "Z", "finished_at": None,
             "total": len(courses), "done": 0, "current": "", "options": {"replace": replace, "publish": publish,
                                                                         "media": media}}

    async def push() -> None:
        await save_state(ctx, dict(state, **report.as_dict()))

    await push()
    fetcher = None
    try:
        for course in courses:
            conv = convert_course(course, report)
            state["current"] = conv["title"]
            await push()
            async with ctx.sessionmaker() as session:
                actor = await session.get(User, actor_id)
                if fetcher is None and media:
                    fetcher = MediaFetcher(ctx, actor, base_url=base)
                if fetcher is not None:
                    fetcher.actor = actor
                    fetcher.folder = f"Exode / {conv['title']}"[:120]
                    fetcher.cache.clear()
                try:
                    await write_course(session, actor, conv, report, fetch=fetcher, replace=replace, publish=publish,
                                       course_fields=course_fields)
                    await session.commit()
                except Exception as e:
                    await session.rollback()
                    log.exception("Exode kursi ko'chirilmadi: %s", conv["title"])
                    report.where = ""
                    report.warn(f"«{conv['title']}» kursi ko'chirilmadi: {e}")
                    report.skipped.append({"title": conv["title"], "id": None, "reason": f"xato: {e}"[:200]})
            state["done"] += 1
            await push()
        state["status"] = "done"
    except Exception as e:
        log.exception("Exode ko'chirish to'xtadi")
        state["status"] = "error"
        report.warn(f"Ko'chirish to'xtadi: {e}")
    finally:
        if fetcher is not None:
            await fetcher.close()
        state["finished_at"] = utcnow().isoformat(timespec="seconds") + "Z"
        state["current"] = ""
        await push()
    return dict(state, **report.as_dict())


def start_job(ctx, actor_id: int, payload: Any, **opts) -> None:
    if is_running(ctx):
        raise L.LmsError("Ko'chirish allaqachon ketmoqda — tugashini kuting", 409)
    ctx.extra["exode_task"] = asyncio.create_task(run_job(ctx, actor_id, payload, **opts))


# =================================================================================== serverda buyruq bilan
def main(argv: list[str] | None = None) -> int:
    """docker compose exec bot python -m lisanbot.services.exode /app/import/exode.json [--replace] [--publish]"""
    import argparse

    from ..config import Config
    from ..db import create_all, make_engine, make_sessionmaker
    from ..models import Role
    from .core import Ctx

    ap = argparse.ArgumentParser(prog="python -m lisanbot.services.exode",
                                 description="Exode eksport faylini Ta'lim bo'limiga ko'chirish")
    ap.add_argument("file", help="exode-export JSON fayli")
    ap.add_argument("--replace", action="store_true", help="avval ko'chirilgan kurslarni qaytadan yozish")
    ap.add_argument("--publish", action="store_true", help="kurslarni darhol e'lon qilish (aks holda qoralama)")
    ap.add_argument("--no-media", action="store_true", help="fayllarni yuklab olmasdan, Exode havolalarini qoldirish")
    ap.add_argument("--preview", action="store_true", help="faqat ko'rib chiqish: nima ko'chishini ko'rsatadi")
    args = ap.parse_args(argv)
    payload = json.loads(Path(args.file).read_bytes().decode("utf-8-sig"))
    courses = courses_from_payload(payload)
    for c in summary(courses):
        print(f"• {c['title']}: {c['modules']} modul, {c['lessons']} dars, {c['blocks']} blok, {c['tasks']} mashq, "
              f"{c['media']} fayl" + (f", {c['warnings']} ogohlantirish" if c["warnings"] else ""))
    if args.preview:
        return 0
    cfg = Config.from_env()

    async def go() -> dict:
        engine = make_engine(cfg.database_url)
        await create_all(engine)
        ctx = Ctx(config=cfg, sessionmaker=make_sessionmaker(engine))
        async with ctx.sessionmaker() as s:
            owner = await s.scalar(select(User).where(User.role == Role.OWNER).order_by(User.id).limit(1))
        if owner is None:
            raise SystemExit("Bazada rahbar (owner) foydalanuvchi yo'q")
        try:
            return await run_job(ctx, owner.id, payload, replace=args.replace, publish=args.publish,
                                 media=not args.no_media)
        finally:
            await engine.dispose()

    res = asyncio.run(go())
    c = res["counts"]
    print(f"✔ {c['courses']} kurs, {c['modules']} modul, {c['lessons']} dars, {c['blocks']} blok, {c['tasks']} mashq; "
          f"fayllar: {c['media_ok']} yuklandi, {c['media_failed']} yuklanmadi")
    for s in res["skipped"]:
        print(f"  o'tkazib yuborildi: {s['title']} ({s['reason']})")
    for w in res["warnings"]:
        print(f"  ! {w}")
    return 0 if res["status"] == "done" else 1


if __name__ == "__main__":
    import sys

    sys.exit(main())
