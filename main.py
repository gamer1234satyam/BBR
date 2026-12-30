# main.py — TG BANNER BOT (aiogram 3.x + Firebase Auto-Scan + UTR Auto-Verify + Force Join + Subscription Plans)
# pip install aiogram aiohttp
# Run: python main.py

import asyncio, json, os, time, logging, random, string, html
from datetime import datetime
from copy import deepcopy
from collections import defaultdict

import aiohttp
from aiogram import Bot, Dispatcher, F, Router
from aiogram.types import (
    Message, CallbackQuery,
    InlineKeyboardMarkup, InlineKeyboardButton,
    ReplyKeyboardMarkup, KeyboardButton,
    ChatMemberUpdated,
    FSInputFile, InputMediaPhoto
)
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.exceptions import TelegramBadRequest

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    datefmt="%H:%M:%S"
)
log = logging.getLogger("BlastBot")

# ========== PREMIUM EMOJI IDs ==========
EMOJI_FIRE = "5289722755871162900"
EMOJI_STAR = "5372849966689566579"
EMOJI_ROCKET = "5359664288241829619"
EMOJI_CROWN = "6237927637906364256"
EMOJI_SHIELD = "6235476345451716705"
EMOJI_MONEY = "6244678063775289843"
EMOJI_PHONE = "6239930832128056797"
EMOJI_CHECK = "4958689671950369798"
EMOJI_CROSS = "4958900559139570572"
EMOJI_WARNING = "4958526153955476488"
EMOJI_LOCK = "4956719506027185156"
EMOJI_GIFT = "5084613633418199991"
EMOJI_BELL = "5098265504796115765"
EMOJI_GEAR = "5116414868357907335"
EMOJI_VIDEO = "5372849966689566579"
EMOJI_QR = "5372849966689566579"

FIRE_EFFECT_ID = "5104841245755180586"

SMALL_CAPS_MAP = str.maketrans(
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789",
    "ᴀʙᴄᴅᴇғɢʜɪᴊᴋʟᴍɴᴏᴘǫʀsᴛᴜᴠᴡxʏᴢᴀʙᴄᴅᴇғɢʜɪᴊᴋʟᴍɴᴏᴘǫʀsᴛᴜᴠᴡxʏᴢ0123456789"
)

def sc(text: str) -> str:
    return text.translate(SMALL_CAPS_MAP)

def em(emoji_id: str, fallback: str = "⭐") -> str:
    if emoji_id:
        return f'<tg-emoji emoji-id="{emoji_id}">{fallback}</tg-emoji>'
    return fallback

def escape_html(text: str) -> str:
    return html.escape(text)

def btn(text: str, callback_data: str, emoji_id: str = None, fallback_emoji: str = "") -> InlineKeyboardButton:
    label = f"{fallback_emoji} {sc(text)}".strip() if (fallback_emoji and not emoji_id) else sc(text)
    if emoji_id:
        return InlineKeyboardButton(text=label, callback_data=callback_data, icon_custom_emoji_id=emoji_id)
    return InlineKeyboardButton(text=label, callback_data=callback_data)

def btn_url(text: str, url: str, emoji_id: str = None, fallback_emoji: str = "") -> InlineKeyboardButton:
    label = f"{fallback_emoji} {sc(text)}".strip() if (fallback_emoji and not emoji_id) else sc(text)
    if emoji_id:
        return InlineKeyboardButton(text=label, url=url, icon_custom_emoji_id=emoji_id)
    return InlineKeyboardButton(text=label, url=url)

def style_btn(text: str, style: str = "primary", request_contact: bool = False, request_location: bool = False) -> KeyboardButton:
    kb_btn = KeyboardButton(text=sc(text), request_contact=request_contact, request_location=request_location)
    if style in ["primary", "success", "danger"]:
        setattr(kb_btn, "style", style)
    return kb_btn

def default_reply_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [style_btn("🚀 Start Blast", style="success"), style_btn("📹 Videos", style="primary")],
            [style_btn("💰 Credits", style="primary"), style_btn("🛑 Stop Blast", style="danger")]
        ],
        resize_keyboard=True
    )

# ========== CONFIG ==========
MAIN_OWNER = int(os.getenv("MAIN_OWNER", "8723095427"))
SUPER_ADMIN_NAME = os.getenv("SUPER_ADMIN_NAME", "cyberrax")
SUPER_ADMIN_LINK = os.getenv("SUPER_ADMIN_LINK", "https://t.me/cyberrax")
_super_admins_env = os.getenv("SUPER_ADMINS", "")
if _super_admins_env:
    SUPER_ADMINS = [int(x.strip()) for x in _super_admins_env.split(",") if x.strip()]
else:
    SUPER_ADMINS = [MAIN_OWNER]

BOT_TOKEN = os.getenv("BOT_TOKEN", "8792016452:AAEw0Q8XGeeLjQqiVndEV6xr8Pzkg7ccFsk")
LOG_CHANNEL_ID = int(os.getenv("LOG_CHANNEL_ID", "-1004479210970"))

_DATA_FILE = os.getenv("DATA_FILE_PATH", "blast_bdata.json")
_VERSION = "v2-PREMIUM"
_PROGRESS_UPDATE_INTERVAL = 1.0
_SEND_DELAY = 0.3
_BACKGROUND_SCAN_INTERVAL = 60.0
EMPTY_FB_REMOVE_AFTER = 18000  # 5 minutes
FIREBASE_SCAN_INTERVAL = 5 * 24 * 60 * 60  # 5 days
FIREBASE_HEALTH_TIMEOUT = 8

SPEED_FAST = 0.04
SPEED_MEDIUM = 0.06
SPEED_SLOW = 0.1
SPEED_DEFAULT = SPEED_MEDIUM

PAYMENT_VERIFY_API = "https://autopay-anuragxanu-nothing.vercel.app/api/verify"

# ========== UTR VERIFY ==========
async def verify_payment(utr: str, amount: float) -> dict:
    try:
        async with aiohttp.ClientSession() as session:
            url = f"{PAYMENT_VERIFY_API}?utr={utr}&amount={amount}"
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=15)) as resp:
                if resp.status == 200:
                    result = await resp.json()
                    return result
                return {"success": False, "message": "API Error"}
    except Exception as e:
        log.error(f"Payment verification error: {e}")
        return {"success": False, "message": str(e)}

# ========== FIREBASE HELPERS ==========
def normalize_firebase_url(url: str) -> str:
    if not url:
        return ""
    url = url.strip().rstrip("/")
    for suffix in ["/clients.json", "/clients", "/webhookEvent", "/.json"]:
        if url.endswith(suffix):
            url = url[:-len(suffix)]
    if not url.startswith("http://") and not url.startswith("https://"):
        url = "https://" + url
    if url.startswith("http://"):
        url = "https://" + url[7:]
    return url.rstrip("/")

def extract_label_from_url(url: str) -> str:
    clean = url.replace("https://", "").replace("http://", "")
    parts = clean.split(".")
    if parts:
        label = parts[0]
        for suffix in ["-default-rtdb", "-default", "-rtdb"]:
            if label.endswith(suffix):
                label = label[:-len(suffix)]
        return label[:20]
    return clean[:20]

async def scan_firebase_url(url: str) -> tuple:
    """Scan single firebase URL, return (status, online, offline, total)"""
    try:
        async with aiohttp.ClientSession() as s:
            async with s.get(url.rstrip("/") + "/clients.json?shallow=true", timeout=aiohttp.ClientTimeout(total=FIREBASE_HEALTH_TIMEOUT)) as r:
                if r.status != 200:
                    return "dead", 0, 0, 0
                txt = (await r.text()).strip()
                if txt == "null" or not txt:
                    return "empty", 0, 0, 0
                data = json.loads(txt)
                if not isinstance(data, dict) or not data:
                    return "empty", 0, 0, 0
                total = len(data.keys())
                online = offline = 0
                for dev_id in list(data.keys())[:20]:
                    try:
                        async with s.get(url.rstrip("/") + f"/clients/{dev_id}.json", timeout=aiohttp.ClientTimeout(total=FIREBASE_HEALTH_TIMEOUT)) as r2:
                            if r2.status == 200:
                                dd = await r2.json()
                                if isinstance(dd, dict):
                                    if dd.get("isOnline") or dd.get("online") or dd.get("connected"):
                                        online += 1
                                    else:
                                        offline += 1
                    except Exception:
                        pass
                if online > 0:
                    return "live", online, offline, total
                elif offline > 0:
                    return "offline", online, offline, total
                return "empty", 0, 0, total
    except Exception as e:
        log.warning(f"[fb-scan] {url}: {e}")
        return "dead", 0, 0, 0

# ========== DATA LAYER ==========
def _default_data() -> dict:
    return {
        "owners": [MAIN_OWNER],
        "admins": [],
        "banned": [],
        "free_mode": False,
        "approved": [],
        "firebases": [],
        "users": {},
        "stats": {"total_sent": 0, "total_failed": 0, "api_usage": {}},
        "premium": {"ref_credits": 3},
        "pricing": {"plans": []},
        "redeem_codes": {},
        "settings": {"ref_credits": 3, "max_owners": 6},
        "sms_history": {},
        "activity_log": [],
        "protected_numbers": {},
        "videos": [],
        "force_join": {"channels": [], "enabled": False},
        "_empty_fb_tracker": {}
    }

def load() -> dict:
    if os.path.exists(_DATA_FILE):
        try:
            with open(_DATA_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            default = _default_data()
            for k, v in default.items():
                if k not in data:
                    data[k] = v
            if MAIN_OWNER not in data.get("owners", []):
                data["owners"].insert(0, MAIN_OWNER)
            for uid_str, u in data.get("users", {}).items():
                if "credits" not in u:
                    u["credits"] = 0
                if "sms_history" not in u:
                    u["sms_history"] = []
            return data
        except Exception as e:
            log.error(f"Load error: {e}")
            backup_file = f"{_DATA_FILE}.backup"
            if os.path.exists(backup_file):
                try:
                    with open(backup_file, "r", encoding="utf-8") as f:
                        return json.load(f)
                except Exception:
                    pass
    d = _default_data()
    save(d)
    return d

def save(d: dict):
    try:
        dir_name = os.path.dirname(_DATA_FILE)
        if dir_name:
            os.makedirs(dir_name, exist_ok=True)
        backup_file = f"{_DATA_FILE}.backup"
        with open(backup_file, "w", encoding="utf-8") as f:
            json.dump(d, f, indent=2, ensure_ascii=False)
        with open(_DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(d, f, indent=2, ensure_ascii=False)
    except Exception as e:
        log.error(f"Save error: {e}")

def reg_user(uid: int, name: str, d: dict) -> bool:
    k = str(uid)
    if k not in d["users"]:
        d["users"][k] = {
            "name": name, "uses": 0, "credits": 0,
            "joined_at": int(time.time()),
            "refer_code": None, "referred_by": None,
            "sms_history": []
        }
        return True
    return False

def log_activity(d: dict, action: str, uid: int, details: str = ""):
    d.setdefault("activity_log", []).append({
        "timestamp": int(time.time()), "uid": uid, "action": action, "details": details
    })
    if len(d["activity_log"]) > 1000:
        d["activity_log"] = d["activity_log"][-1000:]

def is_main_owner(uid: int) -> bool:
    return uid == MAIN_OWNER

def is_owner(uid: int, d: dict) -> bool:
    return uid in d.get("owners", [MAIN_OWNER]) or uid in SUPER_ADMINS

def is_admin(uid: int, d: dict) -> bool:
    return is_owner(uid, d) or uid in d.get("admins", [])

def is_banned(uid: int, d: dict) -> bool:
    return uid in d.get("banned", [])

def can_use(uid: int, d: dict) -> bool:
    if is_banned(uid, d):
        return False
    if is_admin(uid, d):
        return True
    if d.get("free_mode"):
        return True
    if uid in d.get("approved", []):
        return True
    return False

def role_tag(uid: int, d: dict) -> str:
    if is_main_owner(uid): return f"{em(EMOJI_CROWN, '👑')} ᴍᴀɪɴ ᴏᴡɴᴇʀ"
    if is_owner(uid, d): return f"{em(EMOJI_CROWN, '🔱')} ᴏᴡɴᴇʀ"
    if uid in d.get("admins", []): return f"{em(EMOJI_SHIELD, '🛡')} ᴀᴅᴍɪɴ"
    if uid in d.get("approved", []): return f"{em(EMOJI_CHECK, '✅')} ᴀᴘᴘʀᴏᴠᴇᴅ"
    if d.get("free_mode"): return f"{em(EMOJI_GIFT, '🆓')} ғʀᴇᴇ ᴜsᴇʀ"
    return f"{em(EMOJI_CROSS, '❌')} ɴᴏ ᴀᴄᴄᴇss"

def get_user_credits(uid: int, d: dict) -> int:
    return d.get("users", {}).get(str(uid), {}).get("credits", 0)

def add_credits(uid: int, amount: int, d: dict):
    k = str(uid)
    if k not in d.get("users", {}):
        d["users"][k] = {"credits": 0}
    d["users"][k]["credits"] = d["users"][k].get("credits", 0) + amount

def deduct_credits(uid: int, amount: int, d: dict) -> bool:
    k = str(uid)
    if k in d.get("users", {}):
        current = d["users"][k].get("credits", 0)
        if current >= amount:
            d["users"][k]["credits"] = current - amount
            return True
    return False

def generate_user_refer_code(uid: int, d: dict) -> str:
    k = str(uid)
    if k in d.get("users", {}) and d["users"][k].get("refer_code"):
        return d["users"][k]["refer_code"]
    while True:
        code = "REF" + "".join(random.choices(string.ascii_uppercase + string.digits, k=8))
        exists = any(u.get("refer_code") == code for u in d.get("users", {}).values())
        if not exists:
            break
    if k in d.get("users", {}):
        d["users"][k]["refer_code"] = code
    return code

def process_referral(new_uid: int, code: str, d: dict) -> tuple:
    referrer_uid = None
    for uid_str, udata in d.get("users", {}).items():
        if udata.get("refer_code") == code:
            referrer_uid = int(uid_str)
            break
    if not referrer_uid:
        return False, f"{em(EMOJI_CROSS, '❌')} ɪɴᴠᴀʟɪᴅ ʀᴇғᴇʀʀᴀʟ ᴄᴏᴅᴇ!", None
    if referrer_uid == new_uid:
        return False, f"{em(EMOJI_CROSS, '❌')} ᴀᴘɴᴀ ᴄᴏᴅᴇ ᴋʜᴜᴅ ᴜsᴇ ɴᴀʜɪɴ ᴋᴀʀ sᴀᴋᴛᴇ!", None
    if d["users"].get(str(new_uid), {}).get("referred_by"):
        return False, f"{em(EMOJI_CROSS, '❌')} ᴀᴀᴘ ᴘᴇʜʟᴇ sᴇ ʀᴇғᴇʀ ʜᴏ ᴄʜᴜᴋᴇ ʜᴀɪɴ!", None
    ref_credits = d.get("settings", {}).get("ref_credits", 3)
    add_credits(new_uid, ref_credits, d)
    add_credits(referrer_uid, ref_credits, d)
    d["users"][str(new_uid)]["referred_by"] = referrer_uid
    save(d)
    return True, f"{em(EMOJI_GIFT, '🎉')} ᴡᴇʟᴄᴏᴍᴇ! ᴀᴀᴘᴋᴏ {ref_credits} ᴄʀᴇᴅɪᴛs ᴍɪʟᴇ ʜᴀɪɴ!", referrer_uid

async def send_random_video(bot: Bot, chat_id: int, caption: str = ""):
    d = load()
    videos = d.get("videos", [])
    if videos:
        video_item = random.choice(videos)
        try:
            await bot.send_video(chat_id, video=video_item, caption=caption, parse_mode="HTML")
        except Exception as e:
            log.error(f"Failed to send random video: {e}")

def kb(*rows) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=t, callback_data=c) for t, c in row]
        for row in rows
    ])

def speed_kb(prefix: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            btn("ғᴀsᴛ", f"{prefix}:speed:fast", EMOJI_ROCKET, "🚀"),
            btn("ᴍᴇᴅɪᴜᴍ", f"{prefix}:speed:medium", EMOJI_STAR, "⚡"),
            btn("sʟᴏᴡ", f"{prefix}:speed:slow", EMOJI_PHONE, "🐢")
        ],
        [btn("ᴄᴀɴᴄᴇʟ", f"{prefix}:home", EMOJI_CROSS, "❌")]
    ])

def progress_bar(current: int, total: int, width: int = 20) -> str:
    if total <= 0:
        return "░" * width
    filled = min(width, int(width * current / total))
    return "█" * filled + "░" * (width - filled)

def progress_text(sent: int, failed: int, total: int, credits: int = None, speed_label: str = "⚡ MEDIUM") -> str:
    bar = progress_bar(sent + failed, total)
    percent = int(((sent + failed) / total) * 100) if total > 0 else 0
    lines = [
        f"{em(EMOJI_WARNING, '⏳')} <b>{sc('sending sms...')}</b>\n",
        f"{bar} <b>{percent}%</b>\n",
        f"{em(EMOJI_CHECK, '✅')} sᴇɴᴛ: <b>{sent}</b>",
        f"{em(EMOJI_CROSS, '❌')} ғᴀɪʟᴇᴅ: <b>{failed}</b>",
        f"{em(EMOJI_STAR, '📊')} ᴘʀᴏɢʀᴇss: <b>{sent + failed}</b> / <b>{total}</b>",
        f"{em(EMOJI_ROCKET, '⚡')} sᴘᴇᴇᴅ: <b>{speed_label}</b>\n",
    ]
    if credits is not None:
        lines.append(f"{em(EMOJI_MONEY, '💳')} ᴄʀᴇᴅɪᴛs ʟᴇғᴛ: <b>{credits}</b>")
    lines.append(f"\n<i>{em(EMOJI_WARNING, '🛑')} sᴛᴏᴘ ʙᴜᴛᴛᴏɴ ᴅᴀʙᴀʏᴇɪɴ ᴀɢᴀʀ ʙᴇᴇᴄʜ ᴍᴇɪɴ ʀᴏᴋɴᴀ ʜᴏ.</i>")
    return "\n".join(lines)

def stop_send_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [btn("sᴛᴏᴘ sᴇɴᴅɪɴɢ", "user:stop_send", EMOJI_CROSS, "🛑")]
    ])

def mask_number(number: str) -> str:
    if len(number) <= 4:
        return number
    return number[:2] + "******" + number[-4:]

# ========== GLOBAL STATE ==========
USER_SESSIONS = {}
SESSIONS_LOCK = asyncio.Lock()
CACHED_DEVICES = []
LAST_SCAN_TIME = 0
SCANNING_IN_PROGRESS = False
SCAN_STATUS = f"{em(EMOJI_WARNING, '⏳')} ɴᴏᴛ sᴛᴀʀᴛᴇᴅ"
DEVICE_HEALTH_LOG = []
FB_DEVICE_COUNTS = {}
SCAN_LOCK = asyncio.Lock()
PROTECTED_NUMBERS = {}

class UserSession:
    __slots__ = ['uid', 'cancelled', 'sent', 'failed', 'task', 'start_time', 'lock', 'number', 'target_uid']
    def __init__(self, uid: int):
        self.uid = uid
        self.cancelled = False
        self.sent = 0
        self.failed = 0
        self.task = None
        self.start_time = time.time()
        self.lock = asyncio.Lock()
        self.number = None
        self.target_uid = None

class S(StatesGroup):
    send_number = State()
    send_message = State()
    send_speed = State()
    send_count = State()
    owner_send_number = State()
    owner_send_message = State()
    owner_send_speed = State()
    owner_send_count = State()
    admin_send_number = State()
    admin_send_message = State()
    admin_send_speed = State()
    admin_send_count = State()
    redeem_code = State()
    add_firebase = State()
    add_firebase_file = State()
    add_owner = State()
    add_admin = State()
    ban_user = State()
    unban_user = State()
    broadcast = State()
    add_plan_name = State()
    add_plan_price = State()
    add_plan_credits = State()
    add_plan_qr = State()
    add_credits_uid = State()
    add_credits_amount = State()
    deduct_credits_uid = State()
    deduct_credits_amount = State()
    gen_redeem_credits = State()
    gen_redeem_uses = State()
    set_ref_credits = State()
    protect_number = State()
    track_number = State()
    transfer_credits_uid = State()
    transfer_credits_amount = State()
    add_all_credits_amount = State()
    deduct_all_credits_amount = State()
    add_video = State()
    buy_credits_plan = State()
    buy_credits_utr = State()
    force_add_channel = State()
    force_add_name = State()

# ========== BOT SETUP ==========
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())
R = Router()
dp.include_router(R)

# ========== FIREBASE SCAN WORKER ==========
async def firebase_scan_worker():
    """Scan firebase URLs every 5 days, auto-remove dead ones"""
    while True:
        try:
            d = load()
            fbs = d.get("firebases", [])
            if not fbs:
                await asyncio.sleep(60)
                continue
            log.info(f"[fb-scan] scanning {len(fbs)} URLs")
            for fb in fbs:
                url = fb.get("url", "")
                try:
                    status, online, offline, total = await scan_firebase_url(url)
                    fb["status"] = status
                    fb["online_devices"] = online
                    fb["offline_devices"] = offline
                    fb["total_devices"] = total
                    fb["last_checked"] = int(time.time())
                    if status == "dead":
                        fb["fail_count"] = fb.get("fail_count", 0) + 1
                    else:
                        fb["fail_count"] = 0
                except Exception as e:
                    log.warning(f"[fb-scan] {url}: {e}")
            before = len(d["firebases"])
            d["firebases"] = [fb for fb in d["firebases"] if fb.get("fail_count", 0) < 2]
            after = len(d["firebases"])
            save(d)
            if before != after:
                log.info(f"[fb-scan] auto-removed {before - after} dead URLs")
                try:
                    await bot.send_message(
                        MAIN_OWNER,
                        f"🧹 <b>Auto-removed {before - after} dead Firebase URLs</b>",
                        parse_mode="HTML"
                    )
                except Exception:
                    pass
        except Exception as e:
            log.error(f"[fb-scan] worker error: {e}")
        await asyncio.sleep(FIREBASE_SCAN_INTERVAL)

# ========== BACKGROUND SCANNER (every 60s) ==========
async def background_firebase_scanner():
    global CACHED_DEVICES, LAST_SCAN_TIME, SCANNING_IN_PROGRESS, SCAN_STATUS, DEVICE_HEALTH_LOG
    log.info("Background Firebase Scanner STARTED")
    while True:
        async with SCAN_LOCK:
            if SCANNING_IN_PROGRESS:
                await asyncio.sleep(5)
                continue
            SCANNING_IN_PROGRESS = True
        SCAN_STATUS = f"{em(EMOJI_WARNING, '🔍')} sᴄᴀɴɴɪɴɢ ғɪʀᴇʙᴀsᴇ ᴀᴘɪs..."
        start_scan = time.time()
        try:
            d = load()
            fbs = d.get("firebases", [])
            if not fbs:
                SCAN_STATUS = f"{em(EMOJI_WARNING, '⚠️')} ɴᴏ ғɪʀᴇʙᴀsᴇ ᴅʙs"
                CACHED_DEVICES = []
                async with SCAN_LOCK:
                    SCANNING_IN_PROGRESS = False
                await asyncio.sleep(_BACKGROUND_SCAN_INTERVAL)
                continue
            devices = await get_all_online_devices(d)
            scan_duration = time.time() - start_scan
            CACHED_DEVICES = devices
            for fb in fbs:
                fb_id = fb["id"]
                fb_label = fb.get("label", fb["url"][:30])
                fb_online = sum(1 for dv in devices if dv["fb_id"] == fb_id)
                FB_DEVICE_COUNTS[fb_id] = {
                    "label": fb_label, "online": fb_online,
                    "last_update": int(time.time())
                }
            LAST_SCAN_TIME = time.time()
            if devices:
                SCAN_STATUS = f"{em(EMOJI_CHECK, '🟢')} {len(devices)} ᴅᴇᴠɪᴄᴇs ᴏɴʟɪɴᴇ | ʟᴀsᴛ: {fmt_time(int(time.time()))}"
                log.info(f"[BG-SCAN] {len(devices)} devices online | {len(fbs)} DBs | {scan_duration:.1f}s")
            else:
                SCAN_STATUS = f"{em(EMOJI_CROSS, '🔴')} ɴᴏ ᴅᴇᴠɪᴄᴇs ᴏɴʟɪɴᴇ | ʟᴀsᴛ: {fmt_time(int(time.time()))}"
        except Exception as e:
            SCAN_STATUS = f"{em(EMOJI_CROSS, '❌')} ᴇʀʀᴏʀ: {str(e)[:30]}"
            log.error(f"[BG-SCAN] Error: {e}")
        finally:
            async with SCAN_LOCK:
                SCANNING_IN_PROGRESS = False
        await asyncio.sleep(_BACKGROUND_SCAN_INTERVAL)

def get_cached_devices() -> list:
    return CACHED_DEVICES

def get_scan_status() -> str:
    global SCAN_STATUS, CACHED_DEVICES, LAST_SCAN_TIME, SCANNING_IN_PROGRESS
    if SCANNING_IN_PROGRESS:
        return f"{em(EMOJI_WARNING, '⏳')} sᴄᴀɴɴɪɴɢ..."
    if not CACHED_DEVICES:
        return f"{em(EMOJI_CROSS, '🔴')} ɴᴏ ᴅᴇᴠɪᴄᴇs"
    device_count = len(CACHED_DEVICES)
    time_diff = time.time() - LAST_SCAN_TIME
    if time_diff < 60:
        return f"{em(EMOJI_CHECK, '🟢')} {device_count} ᴅᴇᴠɪᴄᴇs"
    elif time_diff < 300:
        return f"{em(EMOJI_WARNING, '🟡')} {device_count} ᴅᴇᴠɪᴄᴇs ({int(time_diff/60)}ᴍ ᴏʟᴅ)"
    else:
        return f"{em(EMOJI_CROSS, '🔴')} {device_count} ᴅᴇᴠɪᴄᴇs ({int(time_diff/60)}ᴍ ᴏʟᴅ)"

# ========== FIREBASE HELPER FUNCTIONS ==========
async def get_all_online_devices(d: dict) -> list:
    fbs = d.get("firebases", [])
    if not fbs:
        return []
    results = []
    results_lock = asyncio.Lock()
    fb_sem = asyncio.Semaphore(30)
    dev_sem = asyncio.Semaphore(50)

    async def fetch_one(fb: dict):
        async with fb_sem:
            shallow_url = fb["url"].rstrip("/") + "/clients.json?shallow=true"
            try:
                connector = aiohttp.TCPConnector(limit=100, ttl_dns_cache=300)
                timeout = aiohttp.ClientTimeout(total=12, connect=6)
                async with aiohttp.ClientSession(connector=connector, timeout=timeout) as s:
                    async with s.get(shallow_url) as r:
                        if r.status != 200:
                            return
                        txt = (await r.text()).strip()
                        if txt == "null" or not txt:
                            return
                        try:
                            device_ids = json.loads(txt)
                        except Exception:
                            return
                        if not isinstance(device_ids, dict) or not device_ids:
                            return
                        dev_ids = list(device_ids.keys())
                        async def fetch_dev(dev_id: str):
                            async with dev_sem:
                                try:
                                    url = fb["url"].rstrip("/") + f"/clients/{dev_id}.json"
                                    async with s.get(url) as r2:
                                        if r2.status != 200:
                                            return None
                                        txt2 = (await r2.text()).strip()
                                        if txt2 == "null" or not txt2:
                                            return None
                                        dev_data = json.loads(txt2)
                                        if isinstance(dev_data, dict) and device_is_online(dev_data):
                                            name = (dev_data.get("deviceName")
                                                    or dev_data.get("name")
                                                    or dev_id[:16])
                                            sims = dev_data.get("sims", [])
                                            if not isinstance(sims, list):
                                                sims = []
                                            return {
                                                "fb_id": fb["id"],
                                                "fb_url": fb["url"],
                                                "fb_label": fb.get("label", fb["url"][:30]),
                                                "dev_id": dev_id,
                                                "dev_name": name,
                                                "sims": sims,
                                            }
                                except asyncio.TimeoutError:
                                    pass
                                except Exception as e:
                                    log.debug(f"Device fetch {dev_id}: {e}")
                                return None
                        batch_size = 30
                        for i in range(0, len(dev_ids), batch_size):
                            batch = dev_ids[i:i + batch_size]
                            dev_results = await asyncio.gather(
                                *(fetch_dev(did) for did in batch),
                                return_exceptions=True
                            )
                            async with results_lock:
                                for res in dev_results:
                                    if res and not isinstance(res, Exception):
                                        results.append(res)
            except asyncio.TimeoutError:
                log.warning(f"fb timeout: {fb['url']}")
            except Exception as e:
                log.warning(f"fb shallow fetch {fb['url']}: {e}")

    await asyncio.gather(*(fetch_one(fb) for fb in fbs), return_exceptions=True)
    return results

def device_is_online(device_data: dict) -> bool:
    return any([
        device_data.get("isOnline"),
        device_data.get("online"),
        device_data.get("connected"),
        device_data.get("status") in ("online", "active", True, 1)
    ])

async def send_sms_via_device(fb_url: str, dev_id: str, sim_slot: int, to: str, message: str) -> bool:
    try:
        url = fb_url.rstrip("/") + f"/clients/{dev_id}/webhookEvent/sendSms.json"
        payload = {
            "from": sim_slot,
            "to": str(to).strip(),
            "message": str(message).strip(),
            "isSended": False,
            "timestamp": int(time.time())
        }
        timeout = aiohttp.ClientTimeout(total=6, connect=4)
        for attempt in range(2):
            try:
                async with aiohttp.ClientSession(timeout=timeout) as s:
                    async with s.put(url, json=payload) as r:
                        if 200 <= r.status < 300:
                            return True
            except (asyncio.TimeoutError, aiohttp.ClientError):
                if attempt == 0:
                    await asyncio.sleep(0.3)
                    continue
            except Exception as e:
                log.debug(f"send_sms exc: {e}")
                break
        return False
    except Exception as e:
        log.warning(f"send_sms_via_device error: {e}")
        return False

def fmt_time(ts: int) -> str:
    try:
        return datetime.fromtimestamp(ts).strftime("%d/%m/%Y %H:%M")
    except Exception:
        return "N/A"

def fmt_duration(seconds: int) -> str:
    if seconds < 60:
        return f"{seconds}s"
    return f"{seconds // 60}m {seconds % 60}s"

# ========== FORCE JOIN ==========
async def check_force_join(bot: Bot, uid: int, d: dict) -> list:
    fj = d.get("force_join", {})
    if not fj.get("enabled"):
        return []
    channels = fj.get("channels", [])
    if not channels:
        return []
    not_joined = []
    for ch in channels:
        chat_id = ch.get("chat_id")
        try:
            member = await bot.get_chat_member(chat_id, uid)
            if member.status in ("left", "kicked"):
                not_joined.append(ch)
        except Exception as e:
            log.debug(f"force_join check failed for {chat_id}: {e}")
            not_joined.append(ch)
    return not_joined

def force_join_kb(channels: list) -> InlineKeyboardMarkup:
    rows = []
    for ch in channels:
        url = ch.get("invite_link") or ch.get("url")
        label = ch.get("name", "Join")
        if url:
            rows.append([btn_url(f"ᴊᴏɪɴ {label}", url, EMOJI_BELL, "🔔")])
    rows.append([btn("ᴠᴇʀɪғʏ ✅", "user:verify_join", EMOJI_CHECK, "✅")])
    return InlineKeyboardMarkup(inline_keyboard=rows)

async def enforce_force_join(msg_or_cq, bot: Bot, uid: int) -> bool:
    d = load()
    not_joined = await check_force_join(bot, uid, d)
    if not not_joined:
        return True
    text = (
        f"{em(EMOJI_LOCK, '🔒')} <b>Force Join Required</b>\n\n"
        f"{em(EMOJI_BELL, '📢')} Bot use karne ke liye pehle in channels join karein:\n\n"
    )
    for ch in not_joined:
        text += f"  {em(EMOJI_CHECK, '•')} <b>{ch.get('name', 'Channel')}</b>\n"
    text += f"\n{em(EMOJI_WARNING, '⚠️')} Join karne ke baad <b>Verify</b> pe click karein."
    markup = force_join_kb(not_joined)
    try:
        if isinstance(msg_or_cq, CallbackQuery):
            await msg_or_cq.message.answer(text, reply_markup=markup, parse_mode="HTML")
            await msg_or_cq.answer()
        else:
            await msg_or_cq.answer(text, reply_markup=markup, parse_mode="HTML")
    except Exception as e:
        log.error(f"force_join prompt failed: {e}")
    return False

# ========== PANEL TEXT FUNCTIONS ==========
def owner_panel_text(d: dict) -> str:
    fbs = d.get("firebases", [])
    owners = d.get("owners", [])
    admins = d.get("admins", [])
    users = d.get("users", {})
    stats = d.get("stats", {})
    videos = d.get("videos", [])
    mode = f"{em(EMOJI_CHECK, '🟢')} ғʀᴇᴇ" if d.get("free_mode") else f"{em(EMOJI_CROSS, '🔴')} ᴀᴘᴘʀᴏᴠᴀʟ ʀᴇǫᴜɪʀᴇᴅ"
    active_sessions = sum(1 for s in USER_SESSIONS.values() if s.task and not s.task.done())
    scan_info = get_scan_status()
    fb_lines = []
    for fb_id, fb_data in FB_DEVICE_COUNTS.items():
        age = int(time.time() - fb_data.get("last_update", 0))
        status = em(EMOJI_CHECK, "🟢") if age < 60 else em(EMOJI_WARNING, "🟡") if age < 300 else em(EMOJI_CROSS, "🔴")
        fb_lines.append(f"  {status} {fb_data['label'][:20]}: {fb_data['online']} ᴏɴʟɪɴᴇ")
    fb_summary = "\n".join(fb_lines) if fb_lines else f"  {em(EMOJI_WARNING, '😴')} ɴᴏ ᴅᴀᴛᴀ"
    protected_count = len(PROTECTED_NUMBERS)
    fj = d.get("force_join", {})
    fj_count = len(fj.get("channels", []))
    fj_status = f"{em(EMOJI_CHECK, '🟢')} {fj_count}" if fj.get("enabled") else f"{em(EMOJI_CROSS, '🔴')} OFF"
    return (
        f"{em(EMOJI_CROWN, '👑')} <b>{sc('owner panel')}</b> — sᴍs ʙʟᴀsᴛ ʙᴏᴛ {_VERSION}\n"
        f"<b>Owner:</b> {SUPER_ADMIN_NAME}\n\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"{em(EMOJI_FIRE, '🔥')} ғɪʀᴇʙᴀsᴇ ᴅʙs  : <b>{len(fbs)}</b>\n"
        f"{em(EMOJI_CROWN, '👑')} sᴜᴘᴇʀ ᴀᴅᴍɪɴs  : <b>{len(owners)}</b>/6\n"
        f"{em(EMOJI_SHIELD, '🛡')} ᴀᴅᴍɪɴs        : <b>{len(admins)}</b>\n"
        f"{em(EMOJI_STAR, '👥')} ᴛᴏᴛᴀʟ ᴜsᴇʀs   : <b>{len(users)}</b>\n"
        f"{em(EMOJI_VIDEO, '📹')} ᴠɪᴅᴇᴏs        : <b>{len(videos)}</b>\n"
        f"{em(EMOJI_CHECK, '📤')} ᴛᴏᴛᴀʟ sᴇɴᴛ    : <b>{stats.get('total_sent', 0)}</b>\n"
        f"{em(EMOJI_CROSS, '❌')} ᴛᴏᴛᴀʟ ғᴀɪʟᴇᴅ  : <b>{stats.get('total_failed', 0)}</b>\n"
        f"{em(EMOJI_ROCKET, '🚀')} ᴀᴄᴛɪᴠᴇ sᴇɴᴅs  : <b>{active_sessions}</b>\n"
        f"{em(EMOJI_GIFT, '🔓')} ᴀᴄᴄᴇss ᴍᴏᴅᴇ   : {mode}\n"
        f"{em(EMOJI_MONEY, '💳')} ᴘʀɪᴄɪɴɢ ᴘʟᴀɴs : <b>{len(d.get('pricing', {}).get('plans', []))}</b>\n"
        f"{em(EMOJI_LOCK, '🔒')} ᴘʀᴏᴛᴇᴄᴛᴇᴅ     : <b>{protected_count}</b>\n"
        f"{em(EMOJI_LOCK, '📢')} ғᴏʀᴄᴇ ᴊᴏɪɴ    : {fj_status}\n"
        f"{em(EMOJI_PHONE, '📱')} ᴘᴇʀ ғɪʀᴇʙᴀsᴇ  :\n{fb_summary}\n"
        f"{em(EMOJI_GEAR, '🔄')} sᴄᴀɴɴᴇʀ       : {scan_info}\n"
        f"━━━━━━━━━━━━━━━━━━"
    )

def admin_panel_text(d: dict) -> str:
    users = d.get("users", {})
    stats = d.get("stats", {})
    banned = d.get("banned", [])
    videos = d.get("videos", [])
    mode = f"{em(EMOJI_CHECK, '🟢')} ғʀᴇᴇ" if d.get("free_mode") else f"{em(EMOJI_CROSS, '🔴')} ᴀᴘᴘʀᴏᴠᴀʟ ʀᴇǫᴜɪʀᴇᴅ"
    active_sessions = sum(1 for s in USER_SESSIONS.values() if s.task and not s.task.done())
    scan_info = get_scan_status()
    fb_lines = []
    for fb_id, fb_data in FB_DEVICE_COUNTS.items():
        age = int(time.time() - fb_data.get("last_update", 0))
        status = em(EMOJI_CHECK, "🟢") if age < 60 else em(EMOJI_WARNING, "🟡") if age < 300 else em(EMOJI_CROSS, "🔴")
        fb_lines.append(f"  {status} {fb_data['label'][:20]}: {fb_data['online']} ᴏɴʟɪɴᴇ")
    fb_summary = "\n".join(fb_lines) if fb_lines else f"  {em(EMOJI_WARNING, '😴')} ɴᴏ ᴅᴀᴛᴀ"
    protected_count = len(PROTECTED_NUMBERS)
    return (
        f"{em(EMOJI_SHIELD, '🛡')} <b>{sc('admin panel')}</b> — sᴍs ʙʟᴀsᴛ ʙᴏᴛ {_VERSION}\n\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"{em(EMOJI_STAR, '👥')} ᴛᴏᴛᴀʟ ᴜsᴇʀs   : <b>{len(users)}</b>\n"
        f"{em(EMOJI_VIDEO, '📹')} ᴠɪᴅᴇᴏs        : <b>{len(videos)}</b>\n"
        f"{em(EMOJI_CROSS, '🚫')} ʙᴀɴɴᴇᴅ        : <b>{len(banned)}</b>\n"
        f"{em(EMOJI_CHECK, '📤')} ᴛᴏᴛᴀʟ sᴇɴᴛ    : <b>{stats.get('total_sent', 0)}</b>\n"
        f"{em(EMOJI_CROSS, '❌')} ᴛᴏᴛᴀʟ ғᴀɪʟᴇᴅ  : <b>{stats.get('total_failed', 0)}</b>\n"
        f"{em(EMOJI_ROCKET, '🚀')} ᴀᴄᴛɪᴠᴇ sᴇɴᴅs  : <b>{active_sessions}</b>\n"
        f"{em(EMOJI_FIRE, '🔥')} ғɪʀᴇʙᴀsᴇ ᴅʙs  : <b>{len(d.get('firebases', []))}</b>\n"
        f"{em(EMOJI_LOCK, '🔒')} ᴘʀᴏᴛᴇᴄᴛᴇᴅ     : <b>{protected_count}</b>\n"
        f"{em(EMOJI_PHONE, '📱')} ᴘᴇʀ ғɪʀᴇʙᴀsᴇ  :\n{fb_summary}\n"
        f"{em(EMOJI_GIFT, '🔓')} ᴀᴄᴄᴇss ᴍᴏᴅᴇ   : {mode}\n"
        f"{em(EMOJI_GEAR, '🔄')} sᴄᴀɴɴᴇʀ       : {scan_info}\n"
        f"━━━━━━━━━━━━━━━━━━"
    )

def user_home_text(uid: int, d: dict) -> str:
    udata = d["users"].get(str(uid), {})
    fbs = d.get("firebases", [])
    credits = udata.get("credits", 0)
    scan_info = get_scan_status()
    return (
        f"{em(EMOJI_PHONE, '📱')} <b>sᴍs ʙʟᴀsᴛ ʙᴏᴛ {_VERSION}</b>\n"
        f"<b>Owner:</b> {SUPER_ADMIN_NAME}\n\n"
        f"{em(EMOJI_STAR, '👤')} ʀᴏʟᴇ    : {role_tag(uid, d)}\n"
        f"{em(EMOJI_MONEY, '💰')} ᴄʀᴇᴅɪᴛs : <b>{credits}</b>\n"
        f"{em(EMOJI_STAR, '🔢')} ᴜsᴇs    : <b>{udata.get('uses', 0)}</b>\n"
        f"{em(EMOJI_FIRE, '🔥')} ᴀᴘɪs    : <b>{len(fbs)}</b> ғɪʀᴇʙᴀsᴇ(s)\n"
        f"{em(EMOJI_GEAR, '🔄')} sᴄᴀɴɴᴇʀ : {scan_info}\n\n"
        f"ᴛᴀᴘ <b>{sc('send sms')}</b> ᴛᴏ sᴛᴀʀᴛ {em(EMOJI_ROCKET, '🚀')}"
    )

# ========== KEYBOARDS ==========
def owner_kb(d: dict) -> InlineKeyboardMarkup:
    mode_btn = (f"🔴 {sc('disable free mode')}", "owner:free:off") if d.get("free_mode") else (f"🟢 {sc('enable free mode')}", "owner:free:on")
    return InlineKeyboardMarkup(inline_keyboard=[
        [btn("sᴇɴᴅ sᴍs", "owner:send", EMOJI_ROCKET, "📤"), btn("ᴍᴀɴᴀɢᴇ ғɪʀᴇʙᴀsᴇ", "owner:fb:menu:0", EMOJI_FIRE, "🔥")],
        [btn("ᴍᴀɴᴀɢᴇ ᴠɪᴅᴇᴏs", "owner:videos:menu", EMOJI_VIDEO, "📹"), btn("ᴍᴀɴᴀɢᴇ sᴜᴘᴇʀ ᴀᴅᴍɪɴs", "owner:owners:menu", EMOJI_CROWN, "👑")],
        [btn("ᴍᴀɴᴀɢᴇ ᴀᴅᴍɪɴs", "owner:admins:menu", EMOJI_SHIELD, "🛡"), btn("ᴠɪᴇᴡ ᴜsᴇʀs", "owner:users:list", EMOJI_STAR, "👥")],
        [btn("ʙᴀɴ ᴜsᴇʀ", "owner:ban", EMOJI_CROSS, "🚫"), btn("ᴜɴʙᴀɴ ᴜsᴇʀ", "owner:unban:menu", EMOJI_CHECK, "✅")],
        [btn("ʙʀᴏᴀᴅᴄᴀsᴛ", "owner:broadcast", EMOJI_BELL, "📢"), btn("ᴀᴘɪ sᴛᴀᴛs", "owner:stats", EMOJI_STAR, "📊")],
        [btn("ᴀᴄᴛɪᴠɪᴛɪ ʟᴏɢ", "owner:activity", EMOJI_GEAR, "📜"), btn("ᴘʀɪᴄɪɴɢ ᴘʟᴀɴs", "owner:pricing:menu", EMOJI_MONEY, "💳")],
        [btn("ʀᴇᴅᴇᴇᴍ ᴄᴏᴅᴇs", "owner:redeem:menu", EMOJI_GIFT, "🎁"), btn("ᴀᴅᴅ ᴄʀᴇᴅɪᴛs", "owner:credits:add", EMOJI_MONEY, "💰")],
        [btn("ᴅᴇᴅᴜᴄᴛ ᴄʀᴇᴅɪᴛs", "owner:credits:deduct", EMOJI_CROSS, "💰"), btn("ᴀᴅᴅ ᴄʀᴇᴅɪᴛs ᴀʟʟ", "owner:add_all_credits", EMOJI_MONEY, "💰")],
        [btn("ᴅᴇᴅᴜᴄᴛ ᴀʟʟ", "owner:deduct_all_credits", EMOJI_CROSS, "💰"), btn("ғᴏʀᴄᴇ ᴊᴏɪɴ", "owner:fj:menu", EMOJI_LOCK, "📢")],
        [btn("sᴇᴛᴛɪɴɢs", "owner:settings", EMOJI_GEAR, "⚙️"), btn("sᴍs ʜɪsᴛᴏʀʏ", "owner:sms_history", EMOJI_STAR, "📋")],
        [btn("ᴇxᴘᴏʀᴛ sᴄʀɪᴘᴛ", "owner:export_script", EMOJI_GEAR, "📤"), btn("ᴘʀᴏᴛᴇᴄᴛ ɴᴜᴍʙᴇʀ", "owner:protect", EMOJI_LOCK, "🔒")],
        [btn("ᴘʀᴏᴛᴇᴄᴛᴇᴅ ʟɪsᴛ", "owner:protected_list", EMOJI_LOCK, "🔐"), btn("ᴛʀᴀᴄᴋ ɴᴜᴍʙᴇʀ", "owner:track", EMOJI_STAR, "📊")],
        [InlineKeyboardButton(text=mode_btn[0], callback_data=mode_btn[1])],
        [btn("ʀᴇғʀᴇsʜ", "owner:refresh", EMOJI_GEAR, "🔄")],
    ])

def admin_kb(d: dict) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [btn("sᴇɴᴅ sᴍs", "admin:send", EMOJI_ROCKET, "📤"), btn("ᴍᴀɴᴀɢᴇ ᴠɪᴅᴇᴏs", "owner:videos:menu", EMOJI_VIDEO, "📹")],
        [btn("ᴠɪᴇᴡ ᴜsᴇʀs", "admin:users:list", EMOJI_STAR, "👥"), btn("ᴀᴘɪ sᴛᴀᴛs", "admin:stats", EMOJI_STAR, "📊")],
        [btn("ʙᴀɴ ᴜsᴇʀ", "admin:ban", EMOJI_CROSS, "🚫"), btn("ᴜɴʙᴀɴ ᴜsᴇʀ", "admin:unban:menu", EMOJI_CHECK, "✅")],
        [btn("ʙʀᴏᴀᴅᴄᴀsᴛ", "admin:broadcast", EMOJI_BELL, "📢")],
        [btn("ʀᴇғʀᴇsʜ", "admin:refresh", EMOJI_GEAR, "🔄")],
    ])

def user_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [btn("sᴇɴᴅ sᴍs", "user:send", EMOJI_ROCKET, "📤")],
        [btn("📹 ᴠɪᴅᴇᴏs", "user:random_video", EMOJI_VIDEO, "📹"), btn("ᴄʀᴇᴅɪᴛs", "user:credits", EMOJI_MONEY, "💳")],
        [btn("ʀᴇᴅᴇᴇᴍ", "user:redeem", EMOJI_GIFT, "🎁"), btn("ʀᴇғᴇʀ", "user:refer", EMOJI_STAR, "👥")],
        [btn("sᴛᴀᴛs", "user:stats", EMOJI_STAR, "📊"), btn("ᴍʏ sᴍs ʜɪsᴛᴏʀʏ", "user:sms_history", EMOJI_STAR, "📜")],
        [btn("ʙᴜʏ ᴄʀᴇᴅɪᴛs", "user:pricing", EMOJI_MONEY, "💰")],
        [btn("ᴛʀᴀɴsғᴇʀ ᴄʀᴇᴅɪᴛs", "user:transfer", EMOJI_MONEY, "💸")],
        [btn("ɪɴғᴏ", "user:info", EMOJI_GEAR, "ℹ️")],
    ])

def videos_menu_kb(d: dict) -> InlineKeyboardMarkup:
    videos = d.get("videos", [])
    rows = [
        [btn("ᴀᴅᴅ ᴠɪᴅᴇᴏ", "owner:videos:add", EMOJI_CHECK, "➕")],
        [btn("🗑 ʙᴜʟᴋ ᴅᴇʟᴇᴛᴇ ᴀʟʟ ᴠɪᴅᴇᴏs", "owner:videos:bulk_del", EMOJI_CROSS, "🗑")]
    ]
    for idx, vid in enumerate(videos, 1):
        vid_label = f"Video #{idx}"
        rows.append([btn(vid_label, "noop", EMOJI_VIDEO, "📹"), btn("ʀᴇᴍᴏᴠᴇ", f"owner:videos:del:{idx-1}", EMOJI_CROSS, "🗑")])
    rows.append([btn("ʙᴀᴄᴋ", "owner:home", EMOJI_GEAR, "🔙")])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def fb_menu_kb(d: dict, page: int = 0) -> InlineKeyboardMarkup:
    fbs = d.get("firebases", [])
    per_page = 8
    total_pages = max(1, (len(fbs) + per_page - 1) // per_page)
    page = max(0, min(page, total_pages - 1))
    start_idx = page * per_page
    end_idx = start_idx + per_page
    current_fbs = fbs[start_idx:end_idx]
    rows = [
        [
            btn("ᴀᴅᴅ ғɪʀᴇʙᴀsᴇ", "owner:fb:add", EMOJI_CHECK, "➕"),
            btn("📁 ᴀᴅᴅ ᴠɪᴀ ᴛxᴛ", "owner:fb:add_file", EMOJI_CHECK, "📄")
        ]
    ]
    for fb in current_fbs:
        label = fb.get("label", fb["url"].replace("https://", ""))
        if len(label) > 16:
            label = label[:14] + ".."
        rows.append([
            btn(label, "noop", EMOJI_FIRE, "🔥"),
            btn("ʀᴇᴍᴏᴠᴇ", f"owner:fb:del:{fb['id']}:{page}", EMOJI_CROSS, "🗑")
        ])
    nav_row = []
    if page > 0:
        nav_row.append(btn("◀️ ᴘʀᴇᴠ", f"owner:fb:menu:{page-1}", EMOJI_GEAR, "◀️"))
    if page < total_pages - 1:
        nav_row.append(btn("ɴᴇxᴛ ▶️", f"owner:fb:menu:{page+1}", EMOJI_GEAR, "▶️"))
    if nav_row:
        rows.append(nav_row)
    rows.append([btn("ʙᴀᴄᴋ", "owner:home", EMOJI_GEAR, "🔙")])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def owners_menu_kb(d: dict) -> InlineKeyboardMarkup:
    owners = d.get("owners", [])
    rows = []
    if len(owners) < 6:
        rows.append([btn("ᴀᴅᴅ sᴜᴘᴇʀ ᴀᴅᴍɪɴ", "owner:owners:add", EMOJI_CHECK, "➕")])
    for oid in owners:
        if oid == MAIN_OWNER:
            rows.append([btn(f"{oid} (ᴍᴀɪɴ)", "noop", EMOJI_CROWN, "👑")])
        else:
            rows.append([btn(f"{oid}", "noop", EMOJI_CROWN, "🔱"), btn("ʀᴇᴍᴏᴠᴇ", f"owner:owners:del:{oid}", EMOJI_CROSS, "🗑")])
    rows.append([btn("ʙᴀᴄᴋ", "owner:home", EMOJI_GEAR, "🔙")])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def admins_menu_kb(d: dict) -> InlineKeyboardMarkup:
    admins = d.get("admins", [])
    rows = [[btn("ᴀᴅᴅ ᴀᴅᴍɪɴ", "owner:admins:add", EMOJI_CHECK, "➕")]]
    for aid in admins:
        rows.append([btn(f"{aid}", "noop", EMOJI_SHIELD, "🛡"), btn("ʀᴇᴍᴏᴠᴇ", f"owner:admins:del:{aid}", EMOJI_CROSS, "🗑")])
    rows.append([btn("ʙᴀᴄᴋ", "owner:home", EMOJI_GEAR, "🔙")])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def unban_menu_kb(d: dict, prefix: str) -> InlineKeyboardMarkup:
    banned = d.get("banned", [])
    rows = []
    for bid in banned:
        rows.append([btn(f"{bid}", f"{prefix}:unban:do:{bid}", EMOJI_CHECK, "🔓")])
    rows.append([btn("ʙᴀᴄᴋ", f"{prefix}:home", EMOJI_GEAR, "🔙")])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def users_list_kb(d: dict, prefix: str, page: int = 0) -> tuple:
    users = d.get("users", {})
    items = list(users.items())
    per = 10
    start = page * per
    chunk = items[start:start + per]
    approved = d.get("approved", [])
    banned = d.get("banned", [])
    lines = [f"{em(EMOJI_STAR, '👥')} <b>{sc('users')} ({len(items)} ᴛᴏᴛᴀʟ)</b>\n"]
    for uid_str, udata in chunk:
        uid = int(uid_str)
        name = udata.get("name", "Unknown")
        uses = udata.get("uses", 0)
        credits = udata.get("credits", 0)
        if uid in banned: status = em(EMOJI_CROSS, "🚫")
        elif uid in approved: status = em(EMOJI_CHECK, "✅")
        elif is_owner(uid, d): status = em(EMOJI_CROWN, "👑")
        elif uid in d["admins"]: status = em(EMOJI_SHIELD, "🛡")
        else: status = em(EMOJI_STAR, "👤")
        lines.append(f"{status} <code>{uid}</code> — {name[:18]} | {em(EMOJI_MONEY, '💰')}{credits} | {em(EMOJI_CHECK, '📤')}{uses}")
    text = "\n".join(lines)
    rows = []
    nav = []
    if page > 0: nav.append(btn("◀️ ᴘʀᴇᴠ", f"{prefix}:users:pg:{page-1}", EMOJI_GEAR, "◀️"))
    if start + per < len(items): nav.append(btn("ɴᴇxᴛ ▶️", f"{prefix}:users:pg:{page+1}", EMOJI_GEAR, "▶️"))
    if nav: rows.append(nav)
    rows.append([btn("ʙᴀᴄᴋ", f"{prefix}:home", EMOJI_GEAR, "🔙")])
    return text, InlineKeyboardMarkup(inline_keyboard=rows)

def api_stats_text(d: dict) -> str:
    stats = d.get("stats", {})
    api_use = stats.get("api_usage", {})
    fbs = {fb["id"]: fb for fb in d.get("firebases", [])}
    lines = [
        f"{em(EMOJI_STAR, '📊')} <b>{sc('api stats')}</b>\n",
        f"{em(EMOJI_CHECK, '📤')} ᴛᴏᴛᴀʟ sᴇɴᴛ   : <b>{stats.get('total_sent', 0)}</b>",
        f"{em(EMOJI_CROSS, '❌')} ᴛᴏᴛᴀʟ ғᴀɪʟᴇᴅ : <b>{stats.get('total_failed', 0)}</b>\n",
        "━━━━━━━━━━━━━━━━━━",
        f"<b>{sc('per firebase:')}</b>"
    ]
    if not api_use:
        lines.append(f"  {em(EMOJI_WARNING, '😴')} ɴᴏ ᴜsᴀɢᴇ ʏᴇᴛ.")
    for fb_id, fb_stats in api_use.items():
        fb = fbs.get(fb_id)
        label = fb.get("label", fb_id[:20]) if fb else fb_id[:20]
        label = label.replace("<", "&lt;").replace(">", "&gt;").replace("&", "&amp;")
        sent = fb_stats.get("sent", 0)
        failed = fb_stats.get("failed", 0)
        lines.append(f"{em(EMOJI_FIRE, '🔥')} {label}\n   {em(EMOJI_CHECK, '✅')} {sent} sᴇɴᴛ  {em(EMOJI_CROSS, '❌')} {failed} ғᴀɪʟᴇᴅ")
    return "\n".join(lines)

# ========== BOT INSTANCE ==========
BOT = Bot(token=BOT_TOKEN)
DP = Dispatcher(storage=MemoryStorage())
DP.include_router(R)

async def send_channel_log(text: str):
    try:
        await BOT.send_message(LOG_CHANNEL_ID, text, parse_mode="HTML")
    except Exception as e:
        log.error(f"Failed to send channel log: {e}")

async def send_fire_effect_private(chat_id: int):
    try:
        async with aiohttp.ClientSession() as session:
            url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
            payload = {"chat_id": chat_id, "text": "🔥", "message_effect_id": FIRE_EFFECT_ID}
            async with session.post(url, json=payload, timeout=5) as resp:
                res = await resp.json()
                if res.get("ok"):
                    msg_id = res["result"]["message_id"]
                    await asyncio.sleep(2)
                    del_url = f"https://api.telegram.org/bot{BOT_TOKEN}/deleteMessage"
                    await session.post(del_url, json={"chat_id": chat_id, "message_id": msg_id})
    except Exception as e:
        log.warning(f"Fire Effect Trigger Failed: {e}")

# ========== START ==========
@R.message(CommandStart(deep_link=True))
async def cmd_start_deep(msg: Message, state: FSMContext):
    await state.clear()
    uid = msg.from_user.id
    asyncio.create_task(send_fire_effect_private(msg.chat.id))
    name = msg.from_user.full_name or "User"
    username = f"@{msg.from_user.username}" if msg.from_user.username else "No Username"
    d = load()
    is_new = reg_user(uid, name, d)
    if is_new:
        log_text = (
            f"🆕 <b>NEW USER JOINED</b>\n\n"
            f"👤 <b>Name:</b> {name}\n"
            f"🆔 <b>User ID:</b> <code>{uid}</code>\n"
            f"🌐 <b>Username:</b> {username}\n"
            f"📅 <b>Time:</b> <code>{fmt_time(int(time.time()))}</code>"
        )
        asyncio.create_task(send_channel_log(log_text))
    args = msg.text.split()
    code = args[1] if len(args) > 1 else ""
    if code.startswith("REF"):
        if not d["users"].get(str(uid), {}).get("referred_by"):
            success, msg_text, referrer = process_referral(uid, code, d)
            if success and referrer:
                try:
                    ref_name = d["users"].get(str(uid), {}).get("name", "Someone")
                    await BOT.send_message(
                        referrer,
                        f"{em(EMOJI_GIFT, '🎉')} <b>{ref_name}</b> ne aapka referral code use kiya!\n"
                        f"{em(EMOJI_MONEY, '💰')} Aapko +{d['settings']['ref_credits']} credits mile hain.",
                        parse_mode="HTML"
                    )
                except Exception:
                    pass
        save(d)
    await send_random_video(BOT, msg.chat.id, caption=f"{em(EMOJI_ROCKET, '🚀')} Welcome to SMS Blast Bot!\nOwner: {SUPER_ADMIN_NAME}")
    if is_owner(uid, d):
        await msg.answer(owner_panel_text(d), reply_markup=owner_kb(d), parse_mode="HTML")
        return
    if is_admin(uid, d):
        await msg.answer(admin_panel_text(d), reply_markup=admin_kb(d), parse_mode="HTML")
        return
    if is_banned(uid, d):
        await msg.answer(f"{em(EMOJI_CROSS, '🚫')} <b>Aapko ban kar diya gaya hai.</b>", parse_mode="HTML")
        return
    if not can_use(uid, d):
        await msg.answer(f"{em(EMOJI_CROSS, '⛔')} <b>Access nahi hai!</b>", parse_mode="HTML")
        return
    allowed = await enforce_force_join(msg, BOT, uid)
    if not allowed:
        return
    await msg.answer(user_home_text(uid, d), reply_markup=user_kb(), parse_mode="HTML")

@R.message(Command("start"))
async def cmd_start(msg: Message, state: FSMContext):
    await state.clear()
    uid = msg.from_user.id
    asyncio.create_task(send_fire_effect_private(msg.chat.id))
    name = msg.from_user.full_name or "User"
    username = f"@{msg.from_user.username}" if msg.from_user.username else "No Username"
    d = load()
    is_new = reg_user(uid, name, d)
    save(d)
    if is_new:
        log_text = (
            f"🆕 <b>NEW USER JOINED</b>\n\n"
            f"👤 <b>Name:</b> {name}\n"
            f"🆔 <b>User ID:</b> <code>{uid}</code>\n"
            f"🌐 <b>Username:</b> {username}\n"
            f"📅 <b>Time:</b> <code>{fmt_time(int(time.time()))}</code>"
        )
        asyncio.create_task(send_channel_log(log_text))
    await send_random_video(BOT, msg.chat.id, caption=f"{em(EMOJI_ROCKET, '🚀')} Welcome to SMS Blast Bot!\nOwner: {SUPER_ADMIN_NAME}")
    if is_owner(uid, d):
        await msg.answer(owner_panel_text(d), reply_markup=owner_kb(d), parse_mode="HTML")
        return
    if is_admin(uid, d):
        await msg.answer(admin_panel_text(d), reply_markup=admin_kb(d), parse_mode="HTML")
        return
    if is_banned(uid, d):
        await msg.answer(f"{em(EMOJI_CROSS, '🚫')} <b>Aapko ban kar diya gaya hai.</b>", parse_mode="HTML")
        return
    if not can_use(uid, d):
        await msg.answer(f"{em(EMOJI_CROSS, '⛔')} <b>Access nahi hai!</b>", parse_mode="HTML")
        return
    allowed = await enforce_force_join(msg, BOT, uid)
    if not allowed:
        return
    await msg.answer(user_home_text(uid, d), reply_markup=user_kb(), parse_mode="HTML")

@R.message(Command("admin"))
async def cmd_admin(msg: Message, state: FSMContext):
    d = load()
    uid = msg.from_user.id
    if is_owner(uid, d):
        await msg.answer(owner_panel_text(d), reply_markup=owner_kb(d), parse_mode="HTML")
    elif is_admin(uid, d):
        await msg.answer(admin_panel_text(d), reply_markup=admin_kb(d), parse_mode="HTML")
    else:
        await msg.answer("🚫 Admin only.", parse_mode="HTML")

# ========== CALLBACKS: NAVIGATION ==========
@R.callback_query(F.data == "noop")
async def noop(cq: CallbackQuery):
    await cq.answer()

@R.callback_query(F.data == "owner:home")
async def owner_home(cq: CallbackQuery):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫", show_alert=True)
        return
    await cq.message.edit_text(owner_panel_text(d), reply_markup=owner_kb(d), parse_mode="HTML")

@R.callback_query(F.data == "admin:home")
async def admin_home(cq: CallbackQuery):
    d = load()
    if not is_admin(cq.from_user.id, d):
        await cq.answer("🚫", show_alert=True)
        return
    await cq.message.edit_text(admin_panel_text(d), reply_markup=admin_kb(d), parse_mode="HTML")

@R.callback_query(F.data == "user:home")
async def user_home(cq: CallbackQuery):
    d = load()
    uid = cq.from_user.id
    if not can_use(uid, d):
        await cq.answer("🚫", show_alert=True)
        return
    await cq.message.edit_text(user_home_text(uid, d), reply_markup=user_kb(), parse_mode="HTML")

@R.callback_query(F.data == "owner:refresh")
async def owner_refresh(cq: CallbackQuery):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫", show_alert=True)
        return
    await cq.message.edit_text(owner_panel_text(d), reply_markup=owner_kb(d), parse_mode="HTML")
    await cq.answer("🔄 Refreshed")

@R.callback_query(F.data == "admin:refresh")
async def admin_refresh(cq: CallbackQuery):
    d = load()
    if not is_admin(cq.from_user.id, d):
        await cq.answer("🚫", show_alert=True)
        return
    await cq.message.edit_text(admin_panel_text(d), reply_markup=admin_kb(d), parse_mode="HTML")
    await cq.answer("🔄 Refreshed")

@R.callback_query(F.data == "user:cancel")
async def user_cancel(cq: CallbackQuery, state: FSMContext):
    await state.clear()
    d = load()
    await cq.message.edit_text(user_home_text(cq.from_user.id, d), reply_markup=user_kb(), parse_mode="HTML")

@R.callback_query(F.data == "user:stop_send")
async def user_stop_send(cq: CallbackQuery):
    uid = cq.from_user.id
    if uid in USER_SESSIONS:
        USER_SESSIONS[uid].cancelled = True
        await cq.answer("🛑 Stopping...", show_alert=True)
    else:
        await cq.answer("⏳ No active session", show_alert=True)

@R.callback_query(F.data == "user:verify_join")
async def user_verify_join(cq: CallbackQuery):
    d = load()
    ok = await enforce_force_join(cq, BOT, cq.from_user.id)
    if ok:
        await cq.message.edit_text(user_home_text(cq.from_user.id, d), reply_markup=user_kb(), parse_mode="HTML")

# ========== CALLBACKS: USER FEATURES ==========
@R.callback_query(F.data == "user:random_video")
async def user_random_video(cq: CallbackQuery):
    d = load()
    if not can_use(cq.from_user.id, d):
        await cq.answer("🚫", show_alert=True)
        return
    await cq.answer("📹")
    await send_random_video(BOT, cq.message.chat.id, caption="🎬")

@R.callback_query(F.data == "user:credits")
async def user_credits(cq: CallbackQuery):
    d = load()
    uid = cq.from_user.id
    credits = get_user_credits(uid, d)
    await cq.answer(f"💰 Credits: {credits}", show_alert=True)

@R.callback_query(F.data == "user:stats")
async def user_stats(cq: CallbackQuery):
    d = load()
    uid = cq.from_user.id
    udata = d["users"].get(str(uid), {})
    await cq.answer(
        f"👤 Name: {udata.get('name','?')}\n"
        f"💰 Credits: {udata.get('credits',0)}\n"
        f"📩 Uses: {udata.get('uses',0)}\n"
        f"📅 Joined: {fmt_time(udata.get('joined_at',0))}",
        show_alert=True
    )

@R.callback_query(F.data == "user:sms_history")
async def user_sms_history(cq: CallbackQuery):
    d = load()
    uid = cq.from_user.id
    hist = d.get("sms_history", {}).get(str(uid), [])
    if not hist:
        await cq.answer("📜 No history", show_alert=True)
        return
    lines = ["📜 <b>SMS History</b>\n"]
    for h in hist[-10:]:
        lines.append(f"• {h.get('number','?')} — {h.get('status','?')} — {fmt_time(h.get('timestamp',0))}")
    await cq.message.edit_text("\n".join(lines), parse_mode="HTML", reply_markup=kb([("ʙᴀᴄᴋ", "user:home")]))

@R.callback_query(F.data == "user:info")
async def user_info(cq: CallbackQuery):
    await cq.answer(
        f"🤖 SMS Blast Bot {_VERSION}\n"
        f"👑 Owner: {SUPER_ADMIN_NAME}\n"
        f"📢 {SUPER_ADMIN_LINK}",
        show_alert=True
    )

@R.callback_query(F.data == "user:refer")
async def user_refer(cq: CallbackQuery):
    d = load()
    uid = cq.from_user.id
    code = generate_user_refer_code(uid, d)
    save(d)
    link = f"https://t.me/{(await BOT.get_me()).username}?start={code}"
    await cq.message.edit_text(
        f"🔗 <b>Referral</b>\n\n"
        f"📝 Code: <code>{code}</code>\n"
        f"🔗 Link: <code>{link}</code>\n\n"
        f"💰 +{d.get('settings',{}).get('ref_credits',3)} credits per referral!",
        parse_mode="HTML",
        reply_markup=kb([("sʜᴀʀᴇ ʟɪɴᴋ", "noop"), ("ʙᴀᴄᴋ", "user:home")])
    )

@R.callback_query(F.data == "user:redeem")
async def user_redeem_start(cq: CallbackQuery, state: FSMContext):
    await state.set_state(S.redeem_code)
    await cq.message.edit_text(
        "🎁 <b>Redeem Code</b>\n\nCode bhejo:",
        reply_markup=kb([("ᴄᴀɴᴄᴇʟ", "user:home")])
    )

@R.message(S.redeem_code)
async def user_redeem_code(msg: Message, state: FSMContext):
    code = (msg.text or "").strip().upper()
    d = load()
    uid = msg.from_user.id
    await state.clear()
    codes = d.get("redeem_codes", {})
    if code not in codes:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Invalid code.", parse_mode="HTML")
        return
    rc = codes[code]
    if rc.get("uses", 0) >= rc.get("max_uses", 1):
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Code exhausted.", parse_mode="HTML")
        return
    rc["uses"] = rc.get("uses", 0) + 1
    add_credits(uid, rc.get("credits", 0), d)
    save(d)
    await msg.answer(
        f"{em(EMOJI_CHECK, '✅')} +{rc.get('credits',0)} credits added!",
        reply_markup=kb([("ʜᴏᴍᴇ", "user:home")]),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "user:transfer")
async def user_transfer_start(cq: CallbackQuery, state: FSMContext):
    await state.set_state(S.transfer_credits_uid)
    await cq.message.edit_text("💸 <b>Transfer Credits</b>\n\nRecipient user ID:", reply_markup=kb([("ᴄᴀɴᴄᴇʟ", "user:home")]))

@R.message(S.transfer_credits_uid)
async def user_transfer_uid(msg: Message, state: FSMContext):
    try:
        target = int(msg.text.strip())
    except ValueError:
        await msg.answer("❌ Invalid user ID.")
        return
    await state.update_data(target_uid=target)
    await state.set_state(S.transfer_credits_amount)
    await msg.answer("💸 Amount:", reply_markup=kb([("ᴄᴀɴᴄᴇʟ", "user:home")]))

@R.message(S.transfer_credits_amount)
async def user_transfer_amount(msg: Message, state: FSMContext):
    fsmd = await state.get_data()
    try:
        amt = int(msg.text.strip())
    except ValueError:
        await msg.answer("❌ Invalid amount.")
        return
    d = load()
    uid = msg.from_user.id
    target = fsmd.get("target_uid")
    await state.clear()
    if amt <= 0 or amt > get_user_credits(uid, d):
        await msg.answer("❌ Invalid amount.")
        return
    deduct_credits(uid, amt, d)
    add_credits(target, amt, d)
    save(d)
    await msg.answer(f"✅ Sent {amt} credits to {target}.", reply_markup=kb([("ʜᴏᴍᴇ", "user:home")]))

# ========== CALLBACKS: OWNER ACTIONS ==========
@R.callback_query(F.data.startswith("owner:free:"))
async def owner_free_mode(cq: CallbackQuery):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫", show_alert=True)
        return
    val = cq.data.split(":")[2] == "on"
    d["free_mode"] = val
    save(d)
    await cq.message.edit_text(owner_panel_text(d), reply_markup=owner_kb(d), parse_mode="HTML")
    await cq.answer(f"Free mode: {'ON' if val else 'OFF'}")

@R.callback_query(F.data == "owner:credits:add")
async def owner_credits_add(cq: CallbackQuery, state: FSMContext):
    await state.set_state(S.add_credits_uid)
    await cq.message.edit_text("💰 <b>Add Credits</b>\n\nUser ID:", reply_markup=kb([("ᴄᴀɴᴄᴇʟ", "owner:home")]))

@R.message(S.add_credits_uid)
async def owner_add_credits_uid(msg: Message, state: FSMContext):
    try:
        uid = int(msg.text.strip())
    except ValueError:
        await msg.answer("❌ Invalid ID.")
        return
    await state.update_data(target_uid=uid)
    await state.set_state(S.add_credits_amount)
    await msg.answer("💰 Amount:", reply_markup=kb([("ᴄᴀɴᴄᴇʟ", "owner:home")]))

@R.message(S.add_credits_amount)
async def owner_add_credits_amount(msg: Message, state: FSMContext):
    fsmd = await state.get_data()
    try:
        amt = int(msg.text.strip())
    except ValueError:
        await msg.answer("❌ Invalid.")
        return
    d = load()
    target = fsmd.get("target_uid")
    await state.clear()
    add_credits(target, amt, d)
    save(d)
    await msg.answer(f"✅ +{amt} credits → {target}", reply_markup=kb([("ᴏᴡɴᴇʀ ᴘᴀɴᴇʟ", "owner:home")]))

@R.callback_query(F.data == "owner:credits:deduct")
async def owner_credits_deduct(cq: CallbackQuery, state: FSMContext):
    await state.set_state(S.deduct_credits_uid)
    await cq.message.edit_text("💳 <b>Deduct Credits</b>\n\nUser ID:", reply_markup=kb([("ᴄᴀɴᴄᴇʟ", "owner:home")]))

@R.message(S.deduct_credits_uid)
async def owner_deduct_uid(msg: Message, state: FSMContext):
    try:
        uid = int(msg.text.strip())
    except ValueError:
        await msg.answer("❌ Invalid.")
        return
    await state.update_data(target_uid=uid)
    await state.set_state(S.deduct_credits_amount)
    await msg.answer("💳 Amount:", reply_markup=kb([("ᴄᴀɴᴄᴇʟ", "owner:home")]))

@R.message(S.deduct_credits_amount)
async def owner_deduct_amount(msg: Message, state: FSMContext):
    fsmd = await state.get_data()
    try:
        amt = int(msg.text.strip())
    except ValueError:
        await msg.answer("❌ Invalid.")
        return
    d = load()
    target = fsmd.get("target_uid")
    await state.clear()
    deduct_credits(target, amt, d)
    save(d)
    await msg.answer(f"✅ -{amt} credits ← {target}", reply_markup=kb([("ᴏᴡɴᴇʀ ᴘᴀɴᴇʟ", "owner:home")]))

@R.callback_query(F.data == "owner:add_all_credits")
async def owner_add_all_start(cq: CallbackQuery, state: FSMContext):
    await state.set_state(S.add_all_credits_amount)
    await cq.message.edit_text("💰 <b>Add Credits to ALL users</b>\n\nAmount:", reply_markup=kb([("ᴄᴀɴᴄᴇʟ", "owner:home")]))

@R.message(S.add_all_credits_amount)
async def owner_add_all_amount(msg: Message, state: FSMContext):
    try:
        amt = int(msg.text.strip())
    except ValueError:
        await msg.answer("❌ Invalid.")
        return
    d = load()
    await state.clear()
    for uid_str in list(d.get("users", {}).keys()):
        add_credits(int(uid_str), amt, d)
    save(d)
    await msg.answer(f"✅ +{amt} to ALL ({len(d.get('users',{}))} users)", reply_markup=kb([("ᴏᴡɴᴇʀ ᴘᴀɴᴇʟ", "owner:home")]))

@R.callback_query(F.data == "owner:deduct_all_credits")
async def owner_deduct_all_start(cq: CallbackQuery, state: FSMContext):
    await state.set_state(S.deduct_all_credits_amount)
    await cq.message.edit_text("💳 <b>Deduct from ALL</b>\n\nAmount:", reply_markup=kb([("ᴄᴀɴᴄᴇʟ", "owner:home")]))

@R.message(S.deduct_all_credits_amount)
async def owner_deduct_all_amount(msg: Message, state: FSMContext):
    try:
        amt = int(msg.text.strip())
    except ValueError:
        await msg.answer("❌ Invalid.")
        return
    d = load()
    await state.clear()
    for uid_str in list(d.get("users", {}).keys()):
        deduct_credits(int(uid_str), amt, d)
    save(d)
    await msg.answer(f"✅ -{amt} from ALL", reply_markup=kb([("ᴏᴡɴᴇʀ ᴘᴀɴᴇʟ", "owner:home")]))

# ========== FIREBASE MANAGEMENT ==========
@R.callback_query(F.data.startswith("owner:fb:menu:"))
async def owner_fb_menu(cq: CallbackQuery):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫", show_alert=True)
        return
    page = int(cq.data.split(":")[3])
    await cq.message.edit_text(
        f"{em(EMOJI_FIRE, '🔥')} <b>Firebase Management</b>\n\n"
        f"Total: <b>{len(d.get('firebases', []))}</b>",
        reply_markup=fb_menu_kb(d, page),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "owner:fb:add")
async def owner_fb_add(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫", show_alert=True)
        return
    await state.set_state(S.add_firebase)
    await cq.message.edit_text(
        "🔥 <b>Add Firebase URL</b>\n\nFirebase DB URL bhejo:",
        reply_markup=kb([("ᴄᴀɴᴄᴇʟ", "owner:fb:menu:0")]),
        parse_mode="HTML"
    )

@R.message(S.add_firebase)
async def owner_fb_add_url(msg: Message, state: FSMContext):
    d = load()
    uid = msg.from_user.id
    if not is_owner(uid, d):
        await state.clear()
        return
    url = normalize_firebase_url(msg.text.strip())
    if not url:
        await msg.answer("❌ Invalid URL.")
        return
    fb = {
        "id": str(int(time.time())),
        "url": url,
        "label": extract_label_from_url(url),
        "added_at": int(time.time()),
        "added_by": uid,
        "status": "unknown",
        "fail_count": 0,
        "last_checked": 0,
        "online_devices": 0,
        "offline_devices": 0,
        "total_devices": 0
    }
    d.setdefault("firebases", []).append(fb)
    save(d)
    await state.clear()
    await msg.answer(f"{em(EMOJI_CHECK, '✅')} Firebase added: <code>{url}</code>", reply_markup=kb([("ꜰɪʀᴇʙᴀsᴇ ᴍᴇɴᴜ", "owner:fb:menu:0")]), parse_mode="HTML")

@R.callback_query(F.data.startswith("owner:fb:del:"))
async def owner_fb_del(cq: CallbackQuery):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫", show_alert=True)
        return
    parts = cq.data.split(":")
    fb_id = parts[3]
    page = int(parts[4]) if len(parts) > 4 else 0
    d["firebases"] = [fb for fb in d.get("firebases", []) if fb.get("id") != fb_id]
    save(d)
    await cq.message.edit_text(
        f"{em(EMOJI_FIRE, '🔥')} <b>Firebase Management</b>\n\n"
        f"Total: <b>{len(d.get('firebases', []))}</b>",
        reply_markup=fb_menu_kb(d, page),
        parse_mode="HTML"
    )

# ========== FORCE JOIN MANAGEMENT ==========
@R.callback_query(F.data == "owner:fj:menu")
async def owner_fj_menu(cq: CallbackQuery):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫", show_alert=True)
        return
    fj = d.get("force_join", {})
    channels = fj.get("channels", [])
    rows = []
    rows.append([btn("ᴀᴅᴅ ᴄʜᴀɴɴᴇʟ", "owner:fj:add", EMOJI_CHECK, "➕")])
    for ch in channels:
        rows.append([btn(f"{ch.get('name','?')} ({ch.get('chat_id')})", "noop", EMOJI_BELL, "📢"), btn("ʀᴇᴍᴏᴠᴇ", f"owner:fj:del:{ch.get('chat_id')}", EMOJI_CROSS, "🗑")])
    rows.append([InlineKeyboardButton(text=f"🔄 {'ᴅɪsᴀʙʟᴇ' if fj.get('enabled') else 'ᴇɴᴀʙʟᴇ'} ғᴏʀᴄᴇ ᴊᴏɪɴ", callback_data="owner:fj:toggle")])
    rows.append([btn("ʙᴀᴄᴋ", "owner:home", EMOJI_GEAR, "🔙")])
    await cq.message.edit_text(
        f"📢 <b>Force Join</b>\n\n"
        f"Status: {'🟢 ON' if fj.get('enabled') else '🔴 OFF'}\n"
        f"Channels: <b>{len(channels)}</b>",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "owner:fj:toggle")
async def owner_fj_toggle(cq: CallbackQuery):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫", show_alert=True)
        return
    fj = d.setdefault("force_join", {"channels": [], "enabled": False})
    fj["enabled"] = not fj.get("enabled", False)
    save(d)
    await owner_fj_menu(cq)

@R.callback_query(F.data == "owner:fj:add")
async def owner_fj_add(cq: CallbackQuery, state: FSMContext):
    await state.set_state(S.force_add_channel)
    await cq.message.edit_text(
        "📢 <b>Add Force Join</b>\n\nChannel ID (e.g. -1001234567890):",
        reply_markup=kb([("ᴄᴀɴᴄᴇʟ", "owner:fj:menu")]),
        parse_mode="HTML"
    )

@R.message(S.force_add_channel)
async def owner_fj_add_id(msg: Message, state: FSMContext):
    try:
        chat_id = int(msg.text.strip())
    except ValueError:
        await msg.answer("❌ Invalid channel ID.")
        return
    await state.update_data(chat_id=chat_id)
    await state.set_state(S.force_add_name)
    await msg.answer("Channel invite link (t.me/+...):")

@R.message(S.force_add_name)
async def owner_fj_add_link(msg: Message, state: FSMContext):
    fsmd = await state.get_data()
    chat_id = fsmd.get("chat_id")
    d = load()
    await state.clear()
    fj = d.setdefault("force_join", {"channels": [], "enabled": True})
    fj["channels"].append({
        "chat_id": chat_id,
        "invite_link": msg.text.strip(),
        "name": f"Channel {chat_id}"
    })
    save(d)
    await msg.answer("✅ Force join added.", reply_markup=kb([("ꜰᴏʀᴄᴇ ᴊᴏɪɴ", "owner:fj:menu")]))

@R.callback_query(F.data.startswith("owner:fj:del:"))
async def owner_fj_del(cq: CallbackQuery):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫", show_alert=True)
        return
    chat_id = cq.data.split(":")[3]
    fj = d.get("force_join", {})
    fj["channels"] = [ch for ch in fj.get("channels", []) if str(ch.get("chat_id")) != chat_id]
    save(d)
    await owner_fj_menu(cq)

# ========== PRICING PLANS ==========
@R.callback_query(F.data == "owner:pricing:menu")
async def owner_pricing_menu(cq: CallbackQuery):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫", show_alert=True)
        return
    plans = d.get("pricing", {}).get("plans", [])
    rows = [[btn("ᴀᴅᴅ ᴘʟᴀɴ", "owner:pricing:add", EMOJI_CHECK, "➕")]]
    for plan in plans:
        rows.append([
            btn(f"{plan.get('name','Plan')} — ₹{plan.get('price',0)}", "noop", EMOJI_MONEY, "💳"),
            btn("ʀᴇᴍᴏᴠᴇ", f"owner:pricing:del:{plan.get('id')}", EMOJI_CROSS, "🗑")
        ])
    rows.append([btn("ʙᴀᴄᴋ", "owner:home", EMOJI_GEAR, "🔙")])
    await cq.message.edit_text(
        f"💳 <b>Pricing Plans</b>\n\nPlans: <b>{len(plans)}</b>",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
        parse_mode="HTML"
    )

@R.callback_query(F.data.startswith("owner:pricing:del:"))
async def owner_pricing_del(cq: CallbackQuery):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫", show_alert=True)
        return
    pid = cq.data.split(":")[3]
    d["pricing"]["plans"] = [p for p in d["pricing"].get("plans", []) if p.get("id") != pid]
    save(d)
    await owner_pricing_menu(cq)

@R.callback_query(F.data == "owner:pricing:add")
async def owner_pricing_add(cq: CallbackQuery, state: FSMContext):
    await state.set_state(S.add_plan_name)
    await cq.message.edit_text(
        "💳 <b>Add Pricing Plan — Step 1/4</b>\n\nPlan name:",
        reply_markup=kb([("ᴄᴀɴᴄᴇʟ", "owner:pricing:menu")])
    )

@R.message(S.add_plan_name)
async def owner_plan_name(msg: Message, state: FSMContext):
    await state.update_data(plan_name=msg.text.strip())
    await state.set_state(S.add_plan_price)
    await msg.answer("💰 Price (INR):")

@R.message(S.add_plan_price)
async def owner_plan_price(msg: Message, state: FSMContext):
    try:
        price = int(float(msg.text.strip()))
    except ValueError:
        await msg.answer("❌ Invalid.")
        return
    await state.update_data(plan_price=price)
    await state.set_state(S.add_plan_credits)
    await msg.answer("🎁 Credits:")

@R.message(S.add_plan_credits)
async def owner_plan_credits(msg: Message, state: FSMContext):
    try:
        credits = int(msg.text.strip())
    except ValueError:
        await msg.answer("❌ Invalid.")
        return
    await state.update_data(plan_credits=credits)
    await state.set_state(S.add_plan_qr)
    await msg.answer("📱 QR image upload karein:")

@R.message(S.add_plan_qr, F.photo)
async def owner_plan_qr(msg: Message, state: FSMContext):
    fsmd = await state.get_data()
    plan = {
        "id": str(int(time.time())),
        "name": fsmd.get("plan_name", "Plan"),
        "price": fsmd.get("plan_price", 0),
        "credits": fsmd.get("plan_credits", 0),
        "currency": "INR",
        "qr_file_id": msg.photo[-1].file_id
    }
    d = load()
    d.setdefault("pricing", {}).setdefault("plans", []).append(plan)
    save(d)
    await state.clear()
    await msg.answer_photo(
        photo=plan["qr_file_id"],
        caption=f"✅ <b>Plan Added</b>\n\n📋 {plan['name']}\n💰 ₹{plan['price']} = {plan['credits']} credits",
        reply_markup=kb([("ᴘʀɪᴄɪɴɢ ᴍᴇɴᴜ", "owner:pricing:menu")]),
        parse_mode="HTML"
    )

# ========== BUY CREDITS ==========
@R.callback_query(F.data == "user:pricing")
async def user_pricing(cq: CallbackQuery, state: FSMContext):
    d = load()
    plans = d.get("pricing", {}).get("plans", [])
    if not plans:
        await cq.answer("❌ No plans available!", show_alert=True)
        return
    text = f"{em(EMOJI_MONEY, '💰')} <b>Buy Credits</b>\n\nSelect a plan:\n"
    rows = []
    for plan in plans:
        text += f"\n📋 <b>{plan['name']}</b>\n   💰 {plan['price']} INR = {plan['credits']} credits\n"
        rows.append([btn(f"{plan['name']} - {plan['price']} INR", f"buy:plan:{plan['id']}", EMOJI_MONEY, "💳")])
    rows.append([btn("ʙᴀᴄᴋ", "user:home", EMOJI_GEAR, "🔙")])
    await cq.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=rows), parse_mode="HTML")

@R.callback_query(F.data.startswith("buy:plan:"))
async def buy_plan_selected(cq: CallbackQuery, state: FSMContext):
    plan_id = cq.data.split(":")[2]
    d = load()
    plan = None
    for p in d.get("pricing", {}).get("plans", []):
        if p.get("id") == plan_id:
            plan = p
            break
    if not plan:
        await cq.answer("❌ Plan not found!", show_alert=True)
        return
    await state.update_data(buy_plan_id=plan_id)
    await state.set_state(S.buy_credits_utr)
    text = (
        f"{em(EMOJI_MONEY, '💰')} <b>Payment for: {plan['name']}</b>\n\n"
        f"💳 Amount: <b>{plan['price']} INR</b>\n"
        f"🎁 Credits: <b>{plan['credits']}</b>\n\n"
        f"📱 <b>Scan QR Code to Pay:</b>\n"
    )
    if plan.get("qr_file_id"):
        try:
            await cq.message.delete()
        except Exception:
            pass
        await cq.message.answer_photo(
            photo=plan["qr_file_id"],
            caption=text + f"\n\n<b>After payment, send UTR number:</b>",
            reply_markup=kb([("ᴄᴀɴᴄᴇʟ", "user:home")]),
            parse_mode="HTML"
        )
    else:
        await cq.message.edit_text(
            text + f"\n\n<b>After payment, send UTR number:</b>",
            reply_markup=kb([("ᴄᴀɴᴄᴇʟ", "user:home")]),
            parse_mode="HTML"
        )

@R.message(S.buy_credits_utr)
async def buy_credits_utr(msg: Message, state: FSMContext):
    if not msg.text:
        await msg.answer("❌ Please send a valid UTR number.")
        return
    utr = msg.text.strip()
    if not utr.isdigit() or len(utr) < 4:
        await msg.answer("❌ Valid UTR number bhejo (min 4 digits):")
        return
    fsmd = await state.get_data()
    plan_id = fsmd.get("buy_plan_id")
    d = load()
    plan = None
    for p in d.get("pricing", {}).get("plans", []):
        if p.get("id") == plan_id:
            plan = p
            break
    if not plan:
        await state.clear()
        await msg.answer("❌ Plan not found!")
        return
    await msg.answer("⏳ Verifying payment...")
    result = await verify_payment(utr, plan["price"])
    if result.get("success"):
        uid = msg.from_user.id
        add_credits(uid, plan["credits"], d)
        save(d)
        await state.clear()
        log_activity(d, "credit_bought", uid, f"UTR: {utr}, Plan: {plan['name']}")
        await msg.answer(
            f"✅ <b>Payment Verified!</b>\n\n"
            f"💰 +{plan['credits']} credits added!\n"
            f"💳 Balance: <b>{get_user_credits(uid, d)}</b>\n"
            f"📝 UTR: <code>{utr}</code>",
            reply_markup=kb([("ʜᴏᴍᴇ", "user:home")]),
            parse_mode="HTML"
        )
        try:
            await BOT.send_message(
                MAIN_OWNER,
                f"🆕 <b>New Credit Purchase</b>\n\n"
                f"👤 User: <code>{uid}</code>\n"
                f"📋 Plan: {plan['name']}\n"
                f"💰 Amount: ₹{plan['price']}\n"
                f"🎁 Credits: {plan['credits']}\n"
                f"📝 UTR: <code>{utr}</code>\n"
                f"✅ Status: <b>VERIFIED</b>",
                parse_mode="HTML"
            )
        except Exception:
            pass
    else:
        error_msg = result.get("message", "Payment verification failed")
        await msg.answer(
            f"❌ <b>Payment Verification Failed!</b>\n\n"
            f"Reason: {error_msg}\n\n"
            f"UTR: <code>{utr}</code>",
            reply_markup=kb([("ʙᴀᴄᴋ", "user:pricing"), ("ʜᴏᴍᴇ", "user:home")]),
            parse_mode="HTML"
        )

# ========== ADMIN ACTIONS ==========
@R.callback_query(F.data == "owner:ban")
async def owner_ban_start(cq: CallbackQuery, state: FSMContext):
    await state.set_state(S.ban_user)
    await cq.message.edit_text("🚫 <b>Ban User</b>\n\nUser ID:", reply_markup=kb([("ᴄᴀɴᴄᴇʟ", "owner:home")]))

@R.message(S.ban_user)
async def owner_ban_user(msg: Message, state: FSMContext):
    try:
        uid = int(msg.text.strip())
    except ValueError:
        await msg.answer("❌ Invalid.")
        return
    d = load()
    await state.clear()
    if uid not in d.get("banned", []):
        d.setdefault("banned", []).append(uid)
    save(d)
    await msg.answer(f"✅ Banned {uid}", reply_markup=kb([("ᴏᴡɴᴇʀ ᴘᴀɴᴇʟ", "owner:home")]))

@R.callback_query(F.data == "owner:unban:menu")
async def owner_unban_menu(cq: CallbackQuery):
    d = load()
    await cq.message.edit_text("✅ <b>Unban User</b>\n\nSelect:", reply_markup=unban_menu_kb(d, "owner"))

@R.callback_query(F.data.startswith("owner:unban:do:"))
async def owner_unban_do(cq: CallbackQuery):
    uid = int(cq.data.split(":")[3])
    d = load()
    d["banned"] = [x for x in d.get("banned", []) if x != uid]
    save(d)
    await cq.answer(f"✅ Unbanned {uid}", show_alert=True)
    await owner_unban_menu(cq)

@R.callback_query(F.data == "owner:broadcast")
async def owner_broadcast_start(cq: CallbackQuery, state: FSMContext):
    await state.set_state(S.broadcast)
    await cq.message.edit_text("📢 <b>Broadcast</b>\n\nMessage:", reply_markup=kb([("ᴄᴀɴᴄᴇʟ", "owner:home")]))

@R.message(S.broadcast)
async def owner_broadcast_send(msg: Message, state: FSMContext):
    d = load()
    await state.clear()
    users = d.get("users", {})
    sent = 0
    for uid_str in users:
        try:
            await BOT.send_message(int(uid_str), msg.text)
            sent += 1
            await asyncio.sleep(0.05)
        except Exception:
            pass
    await msg.answer(f"📢 Sent {sent}/{len(users)}", reply_markup=kb([("ᴏᴡɴᴇʀ ᴘᴀɴᴇʟ", "owner:home")]))

@R.callback_query(F.data == "owner:stats")
async def owner_stats(cq: CallbackQuery):
    d = load()
    await cq.message.edit_text(api_stats_text(d), reply_markup=kb([("ʙᴀᴄᴋ", "owner:home")]), parse_mode="HTML")

@R.callback_query(F.data == "admin:stats")
async def admin_stats(cq: CallbackQuery):
    d = load()
    await cq.message.edit_text(api_stats_text(d), reply_markup=kb([("ʙᴀᴄᴋ", "admin:home")]), parse_mode="HTML")

@R.callback_query(F.data == "owner:activity")
async def owner_activity(cq: CallbackQuery):
    d = load()
    log_entries = d.get("activity_log", [])[-20:]
    text = "📜 <b>Activity Log</b>\n\n"
    for e in log_entries:
        text += f"• {fmt_time(e['timestamp'])} — {e['action']} — {e['uid']}\n"
    await cq.message.edit_text(text[:4000], reply_markup=kb([("ʙᴀᴄᴋ", "owner:home")]), parse_mode="HTML")

# ========== SMS BLAST (owner/admin/user) ==========
@R.callback_query(F.data == "owner:send")
async def owner_send_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫", show_alert=True)
        return
    await state.set_state(S.owner_send_number)
    await cq.message.edit_text("📞 <b>Number</b> (10 digits):", reply_markup=kb([("ᴄᴀɴᴄᴇʟ", "owner:home")]))

@R.message(S.owner_send_number)
async def owner_got_number(msg: Message, state: FSMContext):
    if not msg.text:
        await msg.answer("❌ Invalid.")
        return
    await state.update_data(number=msg.text.strip())
    await state.set_state(S.owner_send_message)
    await msg.answer("💬 Message:", reply_markup=kb([("ᴄᴀɴᴄᴇʟ", "owner:home")]))

@R.message(S.owner_send_message)
async def owner_got_message(msg: Message, state: FSMContext):
    if not msg.text:
        await msg.answer("❌ Invalid.")
        return
    await state.update_data(message=msg.text.strip())
    await state.set_state(S.owner_send_speed)
    await msg.answer("⚡ Speed:", reply_markup=speed_kb("owner"))

@R.callback_query(F.data.in_({"owner:speed:fast", "owner:speed:medium", "owner:speed:slow"}))
async def owner_speed_selected(cq: CallbackQuery, state: FSMContext):
    speed_map = {"owner:speed:fast": SPEED_FAST, "owner:speed:medium": SPEED_MEDIUM, "owner:speed:slow": SPEED_SLOW}
    selected_speed = speed_map.get(cq.data, SPEED_MEDIUM)
    await state.update_data(send_speed=selected_speed)
    await state.set_state(S.owner_send_count)
    await cq.message.edit_text("📊 Quantity:", reply_markup=kb([("ᴄᴀɴᴄᴇʟ", "owner:home")]))

@R.message(S.owner_send_count)
async def owner_got_count(msg: Message, state: FSMContext):
    fsmd = await state.get_data()
    try:
        count = int(msg.text.strip())
    except ValueError:
        await msg.answer("❌ Invalid.")
        return
    await state.clear()
    number = fsmd.get("number", "")
    message_text = fsmd.get("message", "")
    send_speed = fsmd.get("send_speed", SPEED_DEFAULT)
    devices = get_cached_devices() or await get_all_online_devices(load())
    if not devices:
        await msg.answer("😴 No devices online!")
        return
    await run_sms_blast_with_progress(BOT, msg, msg.from_user.id, number, message_text, count, devices, send_speed)

@R.callback_query(F.data == "admin:send")
async def admin_send_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_admin(cq.from_user.id, d):
        await cq.answer("🚫", show_alert=True)
        return
    await state.set_state(S.admin_send_number)
    await cq.message.edit_text("📞 <b>Number</b> (10 digits):", reply_markup=kb([("ᴄᴀɴᴄᴇʟ", "admin:home")]))

@R.message(S.admin_send_number)
async def admin_got_number(msg: Message, state: FSMContext):
    if not msg.text:
        await msg.answer("❌ Invalid.")
        return
    await state.update_data(number=msg.text.strip())
    await state.set_state(S.admin_send_message)
    await msg.answer("💬 Message:", reply_markup=kb([("ᴄᴀɴᴄᴇʟ", "admin:home")]))

@R.message(S.admin_send_message)
async def admin_got_message(msg: Message, state: FSMContext):
    if not msg.text:
        await msg.answer("❌ Invalid.")
        return
    await state.update_data(message=msg.text.strip())
    await state.set_state(S.admin_send_speed)
    await msg.answer("⚡ Speed:", reply_markup=speed_kb("admin"))

@R.callback_query(F.data.in_({"admin:speed:fast", "admin:speed:medium", "admin:speed:slow"}))
async def admin_speed_selected(cq: CallbackQuery, state: FSMContext):
    speed_map = {"admin:speed:fast": SPEED_FAST, "admin:speed:medium": SPEED_MEDIUM, "admin:speed:slow": SPEED_SLOW}
    selected_speed = speed_map.get(cq.data, SPEED_MEDIUM)
    await state.update_data(send_speed=selected_speed)
    await state.set_state(S.admin_send_count)
    await cq.message.edit_text("📊 Quantity:", reply_markup=kb([("ᴄᴀɴᴄᴇʟ", "admin:home")]))

@R.message(S.admin_send_count)
async def admin_got_count(msg: Message, state: FSMContext):
    fsmd = await state.get_data()
    try:
        count = int(msg.text.strip())
    except ValueError:
        await msg.answer("❌ Invalid.")
        return
    await state.clear()
    number = fsmd.get("number", "")
    message_text = fsmd.get("message", "")
    send_speed = fsmd.get("send_speed", SPEED_DEFAULT)
    devices = get_cached_devices() or await get_all_online_devices(load())
    if not devices:
        await msg.answer("😴 No devices online!")
        return
    await run_sms_blast_with_progress(BOT, msg, msg.from_user.id, number, message_text, count, devices, send_speed)

@R.callback_query(F.data == "user:send")
async def user_send_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not can_use(cq.from_user.id, d):
        await cq.answer("🚫", show_alert=True)
        return
    await state.set_state(S.send_number)
    await cq.message.edit_text("📞 <b>Number</b> (10 digits):", reply_markup=kb([("ᴄᴀɴᴄᴇʟ", "user:home")]))

@R.message(S.send_number)
async def user_got_number(msg: Message, state: FSMContext):
    if not msg.text:
        await msg.answer("❌ Invalid.")
        return
    await state.update_data(number=msg.text.strip())
    await state.set_state(S.send_message)
    await msg.answer("💬 Message:", reply_markup=kb([("ᴄᴀɴᴄᴇʟ", "user:home")]))

@R.message(S.send_message)
async def user_got_message(msg: Message, state: FSMContext):
    if not msg.text:
        await msg.answer("❌ Invalid.")
        return
    await state.update_data(message=msg.text.strip())
    await state.set_state(S.send_speed)
    await msg.answer("⚡ Speed:", reply_markup=speed_kb("user"))

@R.callback_query(F.data.in_({"user:speed:fast", "user:speed:medium", "user:speed:slow"}))
async def user_speed_selected(cq: CallbackQuery, state: FSMContext):
    speed_map = {"user:speed:fast": SPEED_FAST, "user:speed:medium": SPEED_MEDIUM, "user:speed:slow": SPEED_SLOW}
    selected_speed = speed_map.get(cq.data, SPEED_MEDIUM)
    await state.update_data(send_speed=selected_speed)
    await state.set_state(S.send_count)
    await cq.message.edit_text("📊 Quantity:", reply_markup=kb([("ᴄᴀɴᴄᴇʟ", "user:home")]))

@R.message(S.send_count)
async def user_got_count(msg: Message, state: FSMContext):
    fsmd = await state.get_data()
    try:
        count = int(msg.text.strip())
    except ValueError:
        await msg.answer("❌ Invalid.")
        return
    await state.clear()
    number = fsmd.get("number", "")
    message_text = fsmd.get("message", "")
    send_speed = fsmd.get("send_speed", SPEED_DEFAULT)
    d = load()
    uid = msg.from_user.id
    if not is_admin(uid, d) and not is_owner(uid, d):
        if count > get_user_credits(uid, d):
            await msg.answer("❌ Not enough credits!")
            return
    devices = get_cached_devices() or await get_all_online_devices(d)
    if not devices:
        await msg.answer("😴 No devices online!")
        return
    await run_sms_blast_with_progress(BOT, msg, uid, number, message_text, count, devices, send_speed)

# ========== SMS BLAST RUNNER ==========
async def run_sms_blast_with_progress(bot: Bot, msg: Message, uid: int, number: str, message: str, count: int, devices: list, speed: float = SPEED_DEFAULT):
    async with SESSIONS_LOCK:
        if uid in USER_SESSIONS:
            old_session = USER_SESSIONS[uid]
            if old_session.task and not old_session.task.done():
                await msg.answer("⚠️ Ek sending already chal rahi hai!")
                return
            del USER_SESSIONS[uid]
        session = UserSession(uid)
        session.number = number
        USER_SESSIONS[uid] = session
    is_regular_user = not is_admin(uid, load()) and not is_owner(uid, load())
    current_credits = get_user_credits(uid, load()) if is_regular_user else None
    speed_label_display = "🚀 FAST" if speed == SPEED_FAST else "⚡ MEDIUM" if speed == SPEED_MEDIUM else "🐢 SLOW"
    try:
        progress_msg = await msg.answer(progress_text(0, 0, count, current_credits, speed_label_display), reply_markup=stop_send_kb(), parse_mode="HTML")
    except Exception as e:
        log.error(f"Failed to send progress message: {e}")
        async with SESSIONS_LOCK:
            if uid in USER_SESSIONS:
                del USER_SESSIONS[uid]
        return
    sent_ok = sent_fail = 0
    msgs_left = count
    api_usage_delta = {}
    last_update_time = time.time()
    start_time = time.time()
    device_pool = devices.copy()
    if not device_pool:
        await msg.answer("😴 No devices online!")
        async with SESSIONS_LOCK:
            if uid in USER_SESSIONS:
                del USER_SESSIONS[uid]
        return
    all_sims = []
    for device in device_pool:
        sims = device.get("sims", [])
        sim_slots = [s.get("simSlotIndex", 0) for s in sims] if sims else [0]
        for sim in sim_slots:
            all_sims.append({"fb_id": device["fb_id"], "fb_url": device["fb_url"], "dev_id": device["dev_id"], "sim": sim})
    random.shuffle(all_sims)
    try:
        while msgs_left > 0 and not session.cancelled:
            for sim_info in all_sims:
                if msgs_left <= 0 or session.cancelled:
                    break
                ok = await send_sms_via_device(sim_info["fb_url"], sim_info["dev_id"], sim_info["sim"], number, message)
                async with session.lock:
                    if ok:
                        sent_ok += 1
                        msgs_left -= 1
                        if is_regular_user:
                            d_temp = load()
                            deduct_credits(uid, 1, d_temp)
                            d_temp["stats"]["total_sent"] = d_temp["stats"].get("total_sent", 0) + 1
                            k = str(uid)
                            if k in d_temp["users"]:
                                d_temp["users"][k]["uses"] = d_temp["users"][k].get("uses", 0) + 1
                            d_temp.setdefault("sms_history", {}).setdefault(str(uid), []).append({
                                "number": number, "message": message[:100],
                                "timestamp": int(time.time()), "status": "sent"
                            })
                            save(d_temp)
                    else:
                        sent_fail += 1
                        msgs_left -= 1
                    if sim_info["fb_id"] not in api_usage_delta:
                        api_usage_delta[sim_info["fb_id"]] = {"sent": 0, "failed": 0}
                    api_usage_delta[sim_info["fb_id"]]["sent" if ok else "failed"] += 1
                    now = time.time()
                    if (now - last_update_time >= _PROGRESS_UPDATE_INTERVAL or (sent_ok + sent_fail) == count or session.cancelled):
                        current_credits_live = get_user_credits(uid, load()) if is_regular_user else None
                        try:
                            await progress_msg.edit_text(
                                progress_text(sent_ok, sent_fail, count, current_credits_live, speed_label_display),
                                reply_markup=stop_send_kb() if not session.cancelled else None,
                                parse_mode="HTML"
                            )
                        except TelegramBadRequest:
                            pass
                        last_update_time = now
                    await asyncio.sleep(speed)
    except Exception as e:
        log.error(f"Error in send loop: {e}")
    finally:
        async with session.lock:
            session.sent = sent_ok
            session.failed = sent_fail
        was_cancelled = session.cancelled
        async with SESSIONS_LOCK:
            if uid in USER_SESSIONS:
                del USER_SESSIONS[uid]
        if not is_regular_user:
            d_final = load()
            d_final["stats"]["total_sent"] = d_final["stats"].get("total_sent", 0) + sent_ok
            d_final["stats"]["total_failed"] = d_final["stats"].get("total_failed", 0) + sent_fail
            for fb_id, delta in api_usage_delta.items():
                d_final["stats"].setdefault("api_usage", {}).setdefault(fb_id, {"sent": 0, "failed": 0})
                d_final["stats"]["api_usage"][fb_id]["sent"] += delta["sent"]
                d_final["stats"]["api_usage"][fb_id]["failed"] += delta["failed"]
            save(d_final)
        else:
            d_final = load()
            d_final["stats"]["total_failed"] = d_final["stats"].get("total_failed", 0) + sent_fail
            for fb_id, delta in api_usage_delta.items():
                d_final["stats"].setdefault("api_usage", {}).setdefault(fb_id, {"sent": 0, "failed": 0})
                d_final["stats"]["api_usage"][fb_id]["failed"] += delta["failed"]
            save(d_final)
        d_log = load()
        duration = int(time.time() - start_time)
        log_activity(d_log, "sms_blast", uid, f"Sent: {sent_ok}, Failed: {sent_fail}, Total: {count}")
        save(d_log)
        credit_text = ""
        if is_regular_user:
            remaining = get_user_credits(uid, load())
            credit_text = f"\n💰 Credits Used: <b>{sent_ok}</b>\n💳 Remaining: <b>{remaining}</b>"
        stopped_text = f"\n🛑 <b>Stopped!</b>" if was_cancelled else ""
        duration_text = f"\n⏱ Duration: <b>{fmt_duration(duration)}</b>"
        back_btn = [btn("sᴇɴᴅ ᴀɴᴏᴛʜᴇʀ", "user:send", EMOJI_ROCKET, "📤"), btn("ʜᴏᴍᴇ", "user:home", EMOJI_STAR, "🏠")] if is_regular_user else [btn("ᴘᴀɴᴇʟ", "owner:home" if is_owner(uid, load()) else "admin:home", EMOJI_GEAR, "🔙")]
        try:
            await progress_msg.edit_text(
                f"✅ <b>SMS Blast Result</b>{stopped_text}\n\n"
                f"📞 To: <code>{mask_number(number)}</code>\n"
                f"💬 Message: <code>{message[:50]}</code>\n"
                f"✅ Sent: <b>{sent_ok}</b>\n"
                f"❌ Failed: <b>{sent_fail}</b>\n"
                f"🔥 APIs: <b>{len(api_usage_delta)}</b>"
                f"{duration_text}{credit_text}",
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[back_btn]),
                parse_mode="HTML"
            )
        except Exception as e:
            log.error(f"Failed to edit final progress: {e}")

# ========== OWNER USERS MANAGEMENT ==========
@R.callback_query(F.data.startswith("owner:users:pg:"))
async def owner_users_pg(cq: CallbackQuery):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫", show_alert=True)
        return
    page = int(cq.data.split(":")[3])
    text, markup = users_list_kb(d, "owner", page)
    await cq.message.edit_text(text, reply_markup=markup, parse_mode="HTML")

@R.callback_query(F.data.startswith("admin:users:pg:"))
async def admin_users_pg(cq: CallbackQuery):
    d = load()
    if not is_admin(cq.from_user.id, d):
        await cq.answer("🚫", show_alert=True)
        return
    page = int(cq.data.split(":")[3])
    text, markup = users_list_kb(d, "admin", page)
    await cq.message.edit_text(text, reply_markup=markup, parse_mode="HTML")

@R.callback_query(F.data == "owner:users:list")
async def owner_users_list(cq: CallbackQuery):
    d = load()
    text, markup = users_list_kb(d, "owner", 0)
    await cq.message.edit_text(text, reply_markup=markup, parse_mode="HTML")

@R.callback_query(F.data == "admin:users:list")
async def admin_users_list(cq: CallbackQuery):
    d = load()
    text, markup = users_list_kb(d, "admin", 0)
    await cq.message.edit_text(text, reply_markup=markup, parse_mode="HTML")

# ========== MAIN ==========
async def main():
    log.info("🚀 Starting TG BANNER BOT...")
    # Background workers
    asyncio.create_task(firebase_scan_worker())
    asyncio.create_task(background_firebase_scanner())
    log.info("🔄 Background workers started (firebase scan 5 days + device scan 60s)")
    # Start polling
    await DP.start_polling(BOT, allowed_updates=["message", "callback_query", "chat_member"])

if __name__ == "__main__":
    asyncio.run(main())
