"""Muhit o'zgaruvchilaridan (env) sozlamalarni o'qish.

Biznes siyosatlari (narxlar, chegirmalar, jarimalar) bu yerda EMAS — ular bazadagi
``settings`` jadvalida turadi va Axmadali bot orqali o'zgartira oladi
(qarang: ``lisanbot.domain.policy``).
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def load_env_file(path: str | Path | None = None) -> Path | None:
    """``.env`` faylni o'qiydi: avval joriy papkadan, keyin loyiha papkasidan.

    Kompyuterda ``start.bat`` bilan ishga tushirganda token va ID lar shu fayldan olinadi.
    Tizimda allaqachon o'rnatilgan o'zgaruvchilar (Docker, server) ustun turadi.
    """
    from dotenv import load_dotenv

    # .env.txt — Notepad "Matnli hujjat" qilib saqlab yuborgan holat
    candidates = [Path(path)] if path else [d / n for n in (".env", ".env.txt") for d in (Path.cwd(), PROJECT_ROOT)]
    for p in candidates:
        if p.is_file():
            load_dotenv(p, override=False, encoding="utf-8-sig")  # Notepad BOM qo'shsa ham o'qiydi
            return p
    return None


def _get(*names: str, default: str | None = None) -> str | None:
    """Bir nechta nomdan birinchi bo'sh bo'lmaganini oladi (eski .env nomlari ham ishlaydi)."""
    for n in names:
        v = os.environ.get(n)
        if v is not None and v.strip() != "":
            return v.strip().strip('"').strip("'")
    return default


def _people(raw: str | None) -> tuple[list[int], list[str]]:
    """Admin ro'yxati: raqamli ID lar va @username lar. Guruh ID lari (manfiy) olinmaydi.

    '123, 456' · '123;456' · '[123, 456]' · '123 456' · '@nodir, 123' — hammasi ishlaydi.
    Username faqat @ bilan olinadi (tasodifiy so'z admin bo'lib qolmasin).
    """
    ids: list[int] = []
    names: list[str] = []
    for tok in re.split(r"[\s,;|]+", (raw or "").strip()):
        tok = tok.strip("[](){}\"'`")
        if re.fullmatch(r"\d{3,}", tok):
            ids.append(int(tok))
        elif re.fullmatch(r"@[A-Za-z][A-Za-z0-9_]{4,31}", tok):
            names.append(tok[1:].lower())
    return ids, names


def _ids(raw: str | None) -> list[int]:
    return _people(raw)[0]


# Eski .env lardagi admin nomlari ham tushuniladi: ADMINS, ADMIN_ID, SUPER_ADMIN, SUPERADMIN_IDS, OWNER_ID,
# ADMIN_TG_ID, TG_ADMIN_ID, BOT_ADMINS, ADMIN_USERNAME ... (ADMIN_CHAT_ID, ADMIN_PASSWORD kabilar — yo'q)
_KEY_TAIL = r"S?(?:_(?:TG|TELEGRAM|USER))?(?:_?(?:IDS?|USERNAMES?|LIST))?$"
OWNER_KEY_RE = re.compile(r"^(?:(?:TG|TELEGRAM|BOT)_)?(?:SUPER_?)?(?:ADMIN|OWNER)" + _KEY_TAIL)
DEV_KEY_RE = re.compile(r"^(?:(?:TG|TELEGRAM|BOT)_)?(?:DEVELOPER|DEV)" + _KEY_TAIL)


def _collect(key_re: re.Pattern[str]) -> tuple[list[int], list[str], list[str]]:
    """Mos keladigan barcha o'zgaruvchilardan ID va username larni yig'adi. Qaytaradi (ids, usernames, kalitlar)."""
    ids: list[int] = []
    names: list[str] = []
    keys: list[str] = []
    for key in sorted(os.environ):
        if not key_re.match(key.upper()):
            continue
        i, n = _people(os.environ.get(key))
        if i or n:
            keys.append(key)
            ids += [x for x in i if x not in ids]
            names += [x for x in n if x not in names]
    return ids, names, keys


def _int(raw: str | None) -> int | None:
    m = re.search(r"-?\d+", raw or "")
    return int(m.group(0)) if m else None


def _e164(raw: str | None) -> str | None:
    """«+1 (929) 555-0101» → «+19295550101»; 10 xonali AQSh raqami — +1 qo'shiladi."""
    d = re.sub(r"\D", "", raw or "")
    if not d:
        return None
    return "+" + ("1" + d if len(d) == 10 and not (raw or "").strip().startswith("+") else d)


def _ad_accounts(raw: str | None) -> list[str]:
    """«act_123, 456» yoki Ads Manager havolasidagi «act=123» → ["act_123", "act_456"]."""
    out: list[str] = []
    for m in re.finditer(r"(?:act[_=])?(\d{5,20})", raw or ""):
        a = "act_" + m.group(1)
        if a not in out:
            out.append(a)
    return out


@dataclass(frozen=True)
class Config:
    bot_token: str
    database_url: str = "sqlite+aiosqlite:///lisan.db"
    company_tz: str = "Asia/Tashkent"

    # Bootstrap: bu Telegram ID lar birinchi /start da avtomatik rol oladi.
    owner_tg_ids: list[int] = field(default_factory=list)  # Axmadali
    owner_usernames: list[str] = field(default_factory=list)  # ID o'rniga @username yozilgan bo'lsa
    owner_keys: list[str] = field(default_factory=list)  # .env dagi qaysi nomlardan olindi (tekshiruv uchun)
    developer_tg_ids: list[int] = field(default_factory=list)  # Nodir (xatolar, backup)
    developer_usernames: list[str] = field(default_factory=list)

    # Guruhlar (ixtiyoriy). Bo'lmasa xabarlar shaxsiy chatga ketadi.
    work_group_chat_id: int | None = None  # kunlik hisobot
    alerts_chat_id: int | None = None  # qizil/sariq xabarlar nusxasi
    support_chat_id: int | None = None  # yordam murojaatlari (ticket)

    # Webhook / web-server
    web_host: str = "0.0.0.0"
    web_port: int = 8080
    public_base_url: str | None = None  # https://bot.example.com (Stripe success URL uchun)
    telegram_webhook: bool = False  # True bo'lsa polling o'rniga webhook

    # Integratsiyalar (bo'sh bo'lsa o'chiq)
    stripe_secret_key: str | None = None
    stripe_webhook_secret: str | None = None
    zoom_webhook_secret: str | None = None
    anthropic_api_key: str | None = None
    # Quo (sobiq OpenPhone) — IP telefoniya: qo'ng'iroqlar lid kartasiga va sotuv statistikasiga tushadi
    quo_api_key: str | None = None  # Quo → Settings → API → API key (qo'ng'iroq tafsilotlari, xulosa, matn)
    quo_webhook_secret: str | None = None  # Quo → Settings → Webhooks → webhook → «Signing secret»
    quo_api_url: str = "https://api.openphone.com"
    # Twilio — panel ichidan brauzer orqali qo'ng'iroq (kiruvchi ham panelda jiringlaydi), yozuv lid kartasida
    twilio_account_sid: str | None = None  # Console → Account Info → Account SID (AC…)
    twilio_auth_token: str | None = None  # Console → Account Info → Auth Token (webhook imzosi ham shu bilan)
    twilio_api_key: str | None = None  # Console → API keys & tokens → API key SID (SK…)
    twilio_api_secret: str | None = None  # o'sha API key ning Secret i (faqat yaratilganda ko'rinadi)
    twilio_number: str | None = None  # sotib olingan raqam, +1… (chiquvchi qo'ng'iroqlarda ko'rinadi)
    twilio_twiml_app_sid: str | None = None  # ixtiyoriy: qo'lda yaratilgan TwiML App (AP…); bo'lmasa panel yaratadi
    twilio_record: bool = True  # qo'ng'iroqlarni yozish (mijoz boshida «may be recorded» eshitadi)
    twilio_api_url: str = "https://api.twilio.com"
    # RingCentral — IP telefoniya. Ikki ilova: «server» (JWT: qo'ng'iroqlar tarixi va yozuvlar) va «panel» (telefon oynasi)
    ringcentral_client_id: str | None = None  # developers.ringcentral.com → ilova (JWT auth flow) → Client ID
    ringcentral_client_secret: str | None = None  # o'sha ilovaning Client Secret i
    ringcentral_jwt: str | None = None  # Developer Console → Credentials → JWT (Super Admin foydalanuvchi yaratadi)
    ringcentral_widget_client_id: str | None = None  # ikkinchi ilova (Client-side web app) — paneldagi telefon oynasi
    ringcentral_server_url: str = "https://platform.ringcentral.com"
    # CRM: Instagram Direct — bitta token bilan, Facebook sahifasisiz (services/instagram.py)
    instagram_token: str | None = None  # Meta ilova → Instagram → API setup with Instagram login → Generate token
    instagram_app_secret: str | None = None  # o'sha sahifadagi «Instagram app secret» (webhook imzosi)
    instagram_graph_url: str = "https://graph.instagram.com"
    # CRM: Messenger va Meta lid formalari (ixtiyoriy). Kalitlar faqat serverdagi .env da
    meta_app_secret: str | None = None  # Meta ilova → Settings → Basic → App secret (webhook imzosi)
    meta_page_token: str | None = None  # Facebook sahifa tokeni (lid formalari va Instagram javoblari)
    meta_graph_version: str = "v26.0"
    # Meta reklama kabineti (Ads Manager): balans, xarajat, kampaniyalar — faqat o'qish (ads_read)
    meta_ads_token: str | None = None  # Business Settings → System users → token (ads_read + reklama hisobi)
    meta_ad_account_ids: list[str] = field(default_factory=list)  # act_123..., vergul bilan bir nechta
    anthropic_model: str = "claude-opus-5-5"
    # Qo'ng'iroqlarning AI tahlili: yozuv → matn (ElevenLabs Scribe, o'zbekcha) → Claude (services/callai.py)
    elevenlabs_api_key: str | None = None
    elevenlabs_api_url: str = "https://api.elevenlabs.io"
    elevenlabs_model: str = "scribe_v3"
    voice_llm: str = "claude-haiku-5-5"  # telefon yordamchisi (services/voiceagent.py) shu til modeli bilan o'ylaydi: eng tezi
    speech_url: str | None = None  # o'zimizdagi nutq xizmati (speech/): kalitsiz, docker compose o'zi beradi
    healthcheck_url: str | None = None  # healthchecks.io "dead man's switch"
    # Kompyuterda https: auto — PUBLIC_BASE_URL https bo'lmasa cloudflared tunnel o'zi ochiladi; off — o'chiq
    tunnel: str = "auto"
    cloudflare_tunnel_token: str | None = None  # doimiy manzil uchun (Cloudflare Zero Trust → Tunnels)
    tunnel_protocol: str = "auto"  # auto (avval http2, keyin quic) | http2 | quic
    backup_dir: str = "backups"
    materials_dir: str = "materials"  # o'qituvchi yuklagan dars materiallari (ilova/panel orqali)
    recordings_dir: str = "recordings"  # ilova ichidagi video darslar yozuvi
    # Storage Box (tashqi disk) ulangan papka: eski yozuvlar va backup nusxalari shu yerga ko'chadi. Bo'sh — o'chiq
    archive_dir: str | None = None
    recordings_local_days: int = 3  # yozuv serverda necha kun turadi, keyin Storage Box'ga ko'chadi
    disk_min_free_gb: int = 10  # serverda kamida shuncha joy qoladi (kamaysa eski yozuvlar ko'chadi/o'chadi)
    upload_max_mb: int = 500  # material, mashq javobi va chatdagi fayl hajmi chegarasi (MB)
    course_upload_max_mb: int = 2000  # kurs videosi/fayli (rahbariyat va kurs eksperti yuklaydi), MB; eng ko'pi 2000
    # Video dars uchun TURN (mobil internet/qattiq NAT orqasida ham ulanish uchun). Bittasini sozlang:
    turn_urls: list[str] = field(default_factory=list)  # turn:bot.lisan.uz:3478?transport=udp, ...
    turn_username: str | None = None  # doimiy login/parol (masalan metered.ca)
    turn_password: str | None = None
    turn_secret: str | None = None  # coturn --static-auth-secret (docker-compose dagi turn xizmati)
    cloudflare_turn_key_id: str | None = None  # Cloudflare Realtime TURN (bepul 1 TB/oy)
    cloudflare_turn_api_token: str | None = None

    @property
    def tunnel_wanted(self) -> bool:
        if self.tunnel == "off":
            return False
        if self.cloudflare_tunnel_token:
            return True
        return not (self.public_base_url or "").startswith("https://")

    @property
    def webapp_url(self) -> str | None:
        """Mini App manzili. Telegram faqat HTTPS manzilni qabul qiladi."""
        if self.public_base_url and self.public_base_url.startswith("https://"):
            return self.public_base_url.rstrip("/") + "/app/"
        return None

    @property
    def stripe_enabled(self) -> bool:
        return bool(self.stripe_secret_key)

    @property
    def zoom_enabled(self) -> bool:
        return bool(self.zoom_webhook_secret)

    @property
    def quo_enabled(self) -> bool:
        return bool(self.quo_webhook_secret or self.quo_api_key)

    @property
    def twilio_enabled(self) -> bool:
        return bool(self.twilio_account_sid and self.twilio_auth_token and self.twilio_api_key
                    and self.twilio_api_secret and self.twilio_number)

    @property
    def ringcentral_enabled(self) -> bool:
        """Server qismi: qo'ng'iroqlar tarixi va yozuvlar (telefon oynasi alohida — ``ringcentral_widget_client_id``)."""
        return bool(self.ringcentral_client_id and self.ringcentral_client_secret and self.ringcentral_jwt)

    @property
    def meta_ads_enabled(self) -> bool:
        return bool(self.meta_ads_token and self.meta_ad_account_ids)

    @property
    def ai_enabled(self) -> bool:
        return bool(self.anthropic_api_key)

    @property
    def callai_enabled(self) -> bool:
        """Qo'ng'iroq suhbatlarini tahlil qilish: o'zimizning server (kalitsiz) yoki ElevenLabs + Claude kalitlari."""
        return bool(self.speech_url) or self.callai_cloud

    @property
    def callai_cloud(self) -> bool:
        return bool(self.elevenlabs_api_key and self.anthropic_api_key)

    @classmethod
    def from_env(cls, env_file: str | Path | None = None) -> Config:
        load_env_file(env_file)
        g = _get
        token = g("BOT_TOKEN", "TOKEN", "TELEGRAM_BOT_TOKEN", "TELEGRAM_TOKEN", "API_TOKEN")
        if not token:
            raise RuntimeError(
                ".env faylida BOT_TOKEN yo'q. .env ni oching va BOT_TOKEN=123456:ABC... qatorini yozing "
                "(token @BotFather dan olinadi)."
            )
        if not re.fullmatch(r"\d+:[\w-]{20,}", token):
            raise RuntimeError("BOT_TOKEN noto'g'ri ko'rinishda. To'g'ri namuna: 123456789:AAH... (@BotFather dan nusxa oling)")
        owner_ids, owner_names, owner_keys = _collect(OWNER_KEY_RE)
        dev_ids, dev_names, _ = _collect(DEV_KEY_RE)
        return cls(
            bot_token=token,
            owner_usernames=owner_names,
            owner_keys=owner_keys,
            developer_usernames=dev_names,
            database_url=g("DATABASE_URL", default="sqlite+aiosqlite:///lisan.db"),
            company_tz=g("COMPANY_TZ", default="Asia/Tashkent"),
            # Eski .env lardagi ADMINS / ADMIN_IDS ham egasi (to'liq huquq) sifatida olinadi
            owner_tg_ids=owner_ids,
            developer_tg_ids=dev_ids,
            work_group_chat_id=_int(g("WORK_GROUP_CHAT_ID")),
            alerts_chat_id=_int(g("ALERTS_CHAT_ID")),
            support_chat_id=_int(g("SUPPORT_CHAT_ID")),
            web_host=g("WEB_HOST", default="0.0.0.0" if g("PUBLIC_BASE_URL") else "127.0.0.1"),
            web_port=_int(g("WEB_PORT")) or 8080,
            public_base_url=g("PUBLIC_BASE_URL"),
            telegram_webhook=(g("TELEGRAM_WEBHOOK", default="0") or "0").lower() in ("1", "true", "yes"),
            stripe_secret_key=g("STRIPE_SECRET_KEY"),
            stripe_webhook_secret=g("STRIPE_WEBHOOK_SECRET"),
            zoom_webhook_secret=g("ZOOM_WEBHOOK_SECRET"),
            anthropic_api_key=g("ANTHROPIC_API_KEY"),
            elevenlabs_api_key=g("ELEVENLABS_API_KEY"),
            elevenlabs_api_url=(g("ELEVENLABS_API_URL", default="https://api.elevenlabs.io") or "").rstrip("/"),
            elevenlabs_model=g("ELEVENLABS_MODEL", default="scribe_v3") or "scribe_v3",
            voice_llm=g("VOICE_LLM") or cls.voice_llm,
            speech_url=(g("SPEECH_URL") or "").rstrip("/") or None,
            quo_api_key=g("QUO_API_KEY", "OPENPHONE_API_KEY"),
            quo_webhook_secret=g("QUO_WEBHOOK_SECRET", "OPENPHONE_WEBHOOK_SECRET"),
            quo_api_url=(g("QUO_API_URL", default="https://api.openphone.com") or "").rstrip("/"),
            twilio_account_sid=g("TWILIO_ACCOUNT_SID"),
            twilio_auth_token=g("TWILIO_AUTH_TOKEN"),
            twilio_api_key=g("TWILIO_API_KEY", "TWILIO_API_KEY_SID"),
            twilio_api_secret=g("TWILIO_API_SECRET", "TWILIO_API_KEY_SECRET"),
            twilio_number=_e164(g("TWILIO_NUMBER", "TWILIO_PHONE_NUMBER", "TWILIO_CALLER_ID")),
            twilio_twiml_app_sid=g("TWILIO_TWIML_APP_SID"),
            twilio_record=(g("TWILIO_RECORD", default="1") or "1").lower() not in ("0", "false", "no", "off"),
            twilio_api_url=(g("TWILIO_API_URL", default="https://api.twilio.com") or "").rstrip("/"),
            ringcentral_client_id=g("RINGCENTRAL_CLIENT_ID"),
            ringcentral_client_secret=g("RINGCENTRAL_CLIENT_SECRET"),
            ringcentral_jwt=g("RINGCENTRAL_JWT"),
            ringcentral_widget_client_id=g("RINGCENTRAL_WIDGET_CLIENT_ID"),
            ringcentral_server_url=(g("RINGCENTRAL_SERVER_URL", default="https://platform.ringcentral.com") or "").rstrip("/"),
            instagram_token=g("INSTAGRAM_TOKEN"),
            instagram_app_secret=g("INSTAGRAM_APP_SECRET"),
            instagram_graph_url=g("INSTAGRAM_GRAPH_URL", default="https://graph.instagram.com") or "https://graph.instagram.com",
            meta_app_secret=g("META_APP_SECRET"),
            meta_page_token=g("META_PAGE_TOKEN"),
            meta_graph_version=g("META_GRAPH_VERSION", default="v26.0") or "v26.0",
            meta_ads_token=g("META_ADS_TOKEN"),
            meta_ad_account_ids=_ad_accounts(g("META_AD_ACCOUNT_IDS", "META_AD_ACCOUNT_ID")),
            anthropic_model=g("ANTHROPIC_MODEL", default="claude-opus-5-5"),
            healthcheck_url=g("HEALTHCHECK_URL"),
            tunnel=(g("TUNNEL", default="auto") or "auto").lower(),
            cloudflare_tunnel_token=g("CLOUDFLARE_TUNNEL_TOKEN"),
            tunnel_protocol=(g("TUNNEL_PROTOCOL", default="auto") or "auto").lower(),
            backup_dir=g("BACKUP_DIR", default="backups"),
            materials_dir=g("MATERIALS_DIR", default="materials"),
            recordings_dir=g("RECORDINGS_DIR", default="recordings"),
            archive_dir=g("ARCHIVE_DIR"),
            recordings_local_days=_int(g("RECORDINGS_LOCAL_DAYS")) or 3,
            disk_min_free_gb=_int(g("DISK_MIN_FREE_GB")) or 10,
            upload_max_mb=_int(g("UPLOAD_MAX_MB")) or 500,
            course_upload_max_mb=_int(g("COURSE_UPLOAD_MAX_MB")) or 2000,
            turn_urls=[u.strip() for u in re.split(r"[,\s]+", g("TURN_URLS") or "") if u.strip()],
            turn_username=g("TURN_USERNAME"),
            turn_password=g("TURN_PASSWORD"),
            turn_secret=g("TURN_SECRET"),
            cloudflare_turn_key_id=g("CLOUDFLARE_TURN_KEY_ID"),
            cloudflare_turn_api_token=g("CLOUDFLARE_TURN_API_TOKEN"),
        )
