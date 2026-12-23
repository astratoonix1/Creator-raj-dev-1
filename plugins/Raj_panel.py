# ==================================================================
#  Raj Dev  |  Telegram: @raj_dev_01  |  GitHub: rajdev9101
#  Updates: t.me/raj_update_channel  |  Support: t.me/raj_support_group
# ==================================================================
#
#  RAJ CONTROL PANEL  (all-in-one plugin, owner only = ADMINS)
#  -------------------------------------------------------------
#  Commands (bot PM):
#    /raj          panel: every group, ON/OFF, links, stats, settings ...
#    /rajstats     today + yesterday report on demand
#    /rajexport    all groups as a CSV file
#    /rajcast      reply to any message with it -> sent to all ON groups
#  Commands (inside a group):
#    /raj on | off | status
#
#  Features
#    1. ON / OFF per group (OFF = bot stays but is silent for everyone
#       except ADMINS). Every group the bot sees is saved automatically.
#    2. New group alert in PM with  [ON] [OFF] [Reject & leave]  buttons.
#    3. All ON / All OFF (with confirmation).
#    4. Timer OFF  (1h / 6h / 24h, turns ON again by itself).
#    5. Group card: link, members, searches, file taps, last active,
#       IMDB / Auto-delete / Verify / File-secure toggles, leave,
#       ban / unban, remove from list.
#    6. Inactive groups screen (+ switch them all OFF).
#    7. Request tracker: /request or #request is remembered and the user
#       is told automatically when a matching file is added to CHANNELS.
#    8. Daily report to ADMINS (yesterday's numbers).
#    9. Anti-spam: a user who floods a group is ignored for a short time.
#   10. CSV export, broadcast to ON groups.
#   11. TMDB posters in SEARCH results (uses TMDB_API_KEY directly from
#       themoviedb.org; the group's "IMDB Poster" switch must be ON).
#   12. Auto reaction (big double-tap style animation) on the user's movie
#       message before the bot answers.
#   13. /promo : admin saves any number of text/link/photo posts; they are sent
#       to a user right after the bot delivers a movie file.
#   14. Stream/download link = premium only when PREMIUM_STREAM_MODE is set
#       (hard check, so old buttons of free users stop working too).
#   17. Auto-delete that survives restarts: files sent in PM and search results in
#       groups are saved in the DB and deleted when DELETE_TIME is over.
#   18. Files sent in PM are protected (no forward / save) for free users;
#       premium users and admins can forward.
#   19. Live activity log: every search, file sent, blocked stream, error ... is
#       printed in the console log AND sent to your PM in batches (switch in /raj).
#   20. /dev : anybody can connect his own bot (clone) through a short form; you
#       connect / disconnect / remove clones from /raj -> Clones.
#   21. Clone plans: whoever clones pays YOU. /dev shows the plan list, takes the bot
#       token + group link + payment screenshot, you Approve, the clone runs for
#       the bought days and stops by itself (/setplans, /setpay to edit).
#       "Protect ALL" switch: nobody but admins can forward any file.
#   22. A clone bot delivers the files ITSELF (its own username on every link and
#       message). If Telegram refuses the main bot's file_id, the file is moved
#       through the main bot once and cached for that clone.
#   16. Time words for /add_premium and /add_redeem are forgiving: 1d, 1day, 1days,
#       1 day, 1h, 1hour, 1min, 1month, 1year ... all work.
#   15. /raj -> Switches (live ON/OFF of bot-wide features, saved in the DB, works
#       without redeploy) and Variables (every env variable, set or default).
#
#  Optional environment variables
#    NEW_GROUP_DEFAULT = on | off   state of groups you never touched (on)
#    RAJ_REPORT_HOUR   = 0-23, -1 to disable   daily report hour IST (9)
#    RAJ_FLOOD_MSGS    = 6    messages ...
#    RAJ_FLOOD_SECS    = 10   ... within these seconds = spam (0 = off)
#    RAJ_FLOOD_BLOCK   = 60   seconds the spammer is ignored
#    RAJ_INACTIVE_DAYS = 30   days without activity = inactive
#    RAJ_POSTER_SOURCE = tmdb | imdb   poster for search results (tmdb)
#    RAJ_PLANS = 3:5,5:10,...          days:price list (or use /setplans)
#    RAJ_RELAY_MAX_MB = 1900           biggest file a clone may relay (MB)
#    RAJ_PAY_INFO = UPI id / text      shown to the buyer (or use /setpay)
#    RAJ_PROTECT_ALL = 1 | 0           no forward for anybody except admins (0)
#    RAJ_CLONE_LIMIT = 3               max clone bots running (RAM!)
#    RAJ_CLONE_PER_USER = 1            clones one person may connect
#    RAJ_CLONE_OPEN = 1 | 0            /dev form open for everybody (1)
#    RAJ_ACTIVITY_LOG = 1 | 0          live log in PM + console (1)
#    RAJ_LOG_HIDE_NAMES = 1 | 0        movie/file names shown as 'astratoonix' in log (1)
#    RAJ_LOG_CHAT = <chat id>          where the live log goes (first ADMIN)
#    RAJ_PROTECT_FREE = 1 | 0          free users cannot forward PM files (1)
#    RAJ_OFF_NOTICE = 1 | 0            OFF group: tell users to contact owner (1)
#    RAJ_OFF_PRICE_INR = 95            rupee price shown next to $1
#    RAJ_OWNER_USERNAME = raj_dev_01   username shown in that notice
#    RAJ_OFF_NOTICE_SECS = 600         min gap between notices per group
#    RAJ_PROMO_COOLDOWN = 60           seconds between promos to the same user
#    RAJ_REACT = 1 | 0                 react on movie search messages (1)
#    RAJ_REACT_EMOJIS = 👍,❤️,🔥,🎉   emojis picked at random
#
#  NOTE: the file name starts with a capital letter on purpose. Pyrogram
#  loads plugins alphabetically and this file must load BEFORE pmfilter.py.

import os
import io
import sys
import random
import re
import csv
import math
import html
import time
import uuid
import asyncio
import logging
from collections import deque
from datetime import datetime, timedelta, timezone

from pyrogram import Client, filters, enums, StopPropagation
from pyrogram.errors import MessageNotModified, FloodWait
from pyrogram.types import InlineKeyboardButton as _RawBtn, InlineKeyboardMarkup as Markup
import zlib
import hashlib
import mimetypes
import contextvars
import tempfile
import urllib.parse

from info import ADMINS, CHANNELS, GRP_LNK
try:
    from info import TMDB_API_KEY
except ImportError:  # pragma: no cover
    TMDB_API_KEY = ""
try:
    from info import IS_VERIFY
except ImportError:  # pragma: no cover
    IS_VERIFY = False
try:
    from info import PREMIUM_STREAM_MODE
except ImportError:  # pragma: no cover
    PREMIUM_STREAM_MODE = False
from utils import temp, get_settings, save_group_settings
from database.users_chats_db import db

logger = logging.getLogger(__name__)
IST = timezone(timedelta(hours=5, minutes=30))


# --- coloured buttons: every button gets a colour dot + its name; the one you tap turns green ---
DOTS = ["🔴", "🟡", "🔵", "🟣", "🟠"]
_ALLDOTS = ("🔴", "🟡", "🔵", "🟣", "🟠", "🟢", "🟤", "⚪", "⚫")
COLOR_BTNS = os.environ.get("RAJ_COLOR_BUTTONS", "1").strip() not in ("0", "false", "False", "no")
_clicked = None   # callback_data of the button being tapped right now


def _paint(text, key):
    if not COLOR_BTNS or text.startswith(_ALLDOTS):
        return text
    if key is not None and key == _clicked:
        return "🟢 " + text
    return f"{DOTS[zlib.crc32(text.encode('utf-8')) % len(DOTS)]} {text}"


def Btn(text, callback_data=None, url=None, **kw):
    return _RawBtn(_paint(text, callback_data), callback_data=callback_data, url=url, **kw)


def _env_int(name, default):
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


PAGE_SIZE = 8
NEW_GROUP_ON = os.environ.get("NEW_GROUP_DEFAULT", "on").strip().lower() not in ("off", "false", "0", "no")
REPORT_HOUR = _env_int("RAJ_REPORT_HOUR", 9)
FLOOD_MSGS = _env_int("RAJ_FLOOD_MSGS", 6)
FLOOD_SECS = _env_int("RAJ_FLOOD_SECS", 10)
FLOOD_BLOCK = _env_int("RAJ_FLOOD_BLOCK", 60)
INACTIVE_DAYS = _env_int("RAJ_INACTIVE_DAYS", 30)

# short callback code -> (settings key, label)
SETTING_KEYS = {
    "im": ("imdb", "IMDB Poster"),
    "ad": ("auto_delete", "Auto Delete"),
    "vf": ("is_verify", "Verify"),
    "fs": ("file_secure", "File Secure"),
    "rx": ("raj_react", "Reaction"),
    "bt": ("button", "Button Mode"),
}


def _def(key):
    return IS_VERIFY if key == "is_verify" else (True if key == "raj_react" else False)
STOP_WORDS = {"movie", "film", "full", "hd", "please", "pls", "plz", "send", "give", "me", "link",
              "download", "sir", "bro", "dubbed", "hindi", "english", "web", "series", "the", "in",
              "of", "and", "a", "to", "for"}

# --------------------------------------------------------------------------- #
# in-memory state
# --------------------------------------------------------------------------- #
STATE = {}        # chat_id -> True / False  (groups switched explicitly)
UNTIL = {}        # chat_id -> unix time when a timer OFF ends
KNOWN = set()     # chat ids saved in the database
ALERTED = set()   # groups we already sent a "new group" alert for
CAST = {}         # token -> (from_chat_id, message_id) waiting for confirmation
_loaded = False
_task = None
_bg = set()       # keeps references of background tasks
CLIENT = None
_flood = {}
_blocked = {}
_pend_group = {}


def _new_daily():
    return {"m": 0, "f": 0, "ng": 0, "rq": 0, "rf": 0}


_pend_daily = _new_daily()


# --------------------------------------------------------------------------- #
# small helpers
# --------------------------------------------------------------------------- #
def _today(offset_days=0):
    return (datetime.now(IST) - timedelta(days=offset_days)).strftime("%Y-%m-%d")


def _ago(ts):
    if not ts:
        return "N/A"
    d = max(0, int(time.time() - ts))
    if d < 3600:
        return f"{max(1, d // 60)} min pehle"
    if d < 86400:
        return f"{d // 3600} ghante pehle"
    return f"{d // 86400} din pehle"


def _e(x):
    return html.escape(str(x))


def _tokens(text):
    return [t for t in re.findall(r"\w+", (text or "").lower()) if t not in STOP_WORDS]


def _owner_ids():
    return [a for a in ADMINS if isinstance(a, int)]


async def _notify(text, markup=None):
    """Send a message to every owner in PM (ignore owners who never started the bot)."""
    if _main_client() is None:
        return
    for owner in _owner_ids():
        try:
            await CLIENT.send_message(owner, text, reply_markup=markup, disable_web_page_preview=True)
        except Exception as e:
            logger.warning(f"Raj panel: cannot notify {owner}: {e}")


def _spawn(coro):
    t = asyncio.get_running_loop().create_task(coro)
    _bg.add(t)
    t.add_done_callback(_bg.discard)
    return t


def _daily():
    return db.db["raj_daily"]


def _reqs():
    return db.db["raj_requests"]


# --------------------------------------------------------------------------- #
# load / save group state
# --------------------------------------------------------------------------- #
async def _load():
    global _loaded
    if _loaded:
        return
    try:
        cursor = await db.get_all_chats()
        async for doc in cursor:
            cid = int(doc["id"])
            KNOWN.add(cid)
            if "raj_on" in doc:
                STATE[cid] = bool(doc["raj_on"])
            if doc.get("raj_until"):
                UNTIL[cid] = doc["raj_until"]
        _loaded = True
    except Exception as e:
        logger.error(f"Raj panel: could not load group states: {e}")


def is_on(chat_id):
    cid = int(chat_id)
    state = STATE.get(cid, NEW_GROUP_ON)
    if not state:
        until = UNTIL.get(cid)
        if until and time.time() >= until:  # timer finished, background loop will save it
            return True
    return state


async def _set(chat_id, value, title="", until=0):
    cid = int(chat_id)
    STATE[cid] = value
    if until:
        UNTIL[cid] = until
    else:
        UNTIL.pop(cid, None)
    fields = {"raj_on": value, "raj_until": until or 0}
    res = await db.grp.update_one({"id": cid}, {"$set": fields})
    if res.matched_count == 0:  # group not saved in the database yet
        await db.add_chat(cid, title or str(cid))
        KNOWN.add(cid)
        await db.grp.update_one({"id": cid}, {"$set": fields})


async def _ensure_saved(cid, title=""):
    KNOWN.add(cid)
    try:
        if await db.grp.find_one({"id": cid}):
            return
        await db.add_chat(cid, title or str(cid))
    except Exception as e:
        logger.error(f"Raj panel: could not save group {cid}: {e}")


async def _all_groups():
    cursor = await db.get_all_chats()
    groups = []
    async for doc in cursor:
        groups.append({
            "id": int(doc["id"]),
            "title": doc.get("title") or str(doc["id"]),
            "msgs": doc.get("raj_msgs", 0),
            "files": doc.get("raj_files", 0),
            "last": doc.get("raj_last", 0),
            "link": doc.get("raj_link"),
            "banned": bool((doc.get("chat_status") or {}).get("is_disabled")),
        })
    groups.sort(key=lambda g: g["title"].casefold())
    return groups


async def _group_info(client, chat_id, create_link=True):
    """Return (link, members). link is None when it cannot be found."""
    chat_id = int(chat_id)
    doc = await db.grp.find_one({"id": chat_id}) or {}
    link = doc.get("raj_link")
    members = None
    try:
        chat = await client.get_chat(chat_id)
        members = getattr(chat, "members_count", None)
        if chat.username:                       # public group -> permanent link
            link = f"https://t.me/{chat.username}"
        elif not link:
            link = getattr(chat, "invite_link", None)
        if not link and create_link:            # private group -> make ONE extra invite link
            created = await client.create_chat_invite_link(chat_id, name="Raj Panel")
            link = created.invite_link
        if link and link != doc.get("raj_link"):
            await db.grp.update_one({"id": chat_id}, {"$set": {"raj_link": link}})
    except Exception as e:
        logger.warning(f"Raj panel: could not read group {chat_id}: {e}")
    return link, members


# --------------------------------------------------------------------------- #
# statistics (counted in memory, saved to the database every 30 seconds)
# --------------------------------------------------------------------------- #
def _count(cid, kind):
    g = _pend_group.setdefault(cid, {"m": 0, "f": 0, "last": 0})
    g[kind] += 1
    g["last"] = int(time.time())
    _pend_daily[kind] += 1


async def _flush():
    global _pend_daily
    groups = dict(_pend_group)
    daily = _pend_daily
    _pend_group.clear()
    _pend_daily = _new_daily()
    try:
        for cid, v in groups.items():
            await db.grp.update_one(
                {"id": cid},
                {"$inc": {"raj_msgs": v["m"], "raj_files": v["f"]}, "$set": {"raj_last": v["last"]}},
            )
        inc = dict(daily)
        for cid, v in groups.items():
            inc[f"g.{cid}.m"] = v["m"]
        if any(inc.values()):
            await _daily().update_one({"_id": _today()}, {"$inc": inc}, upsert=True)
    except Exception as e:
        logger.error(f"Raj panel: could not save stats: {e}")


async def _build_report(day, label):
    await _flush()
    d = await _daily().find_one({"_id": day}) or {}
    groups = await _all_groups()
    titles = {g["id"]: g["title"] for g in groups}
    on_count = sum(1 for g in groups if is_on(g["id"]))
    top = sorted(((int(k), v.get("m", 0)) for k, v in (d.get("g") or {}).items()), key=lambda x: -x[1])[:3]
    lines = [
        f"<b>📊 {label}  ({day})</b>\n",
        f"🔍 Group searches : <code>{d.get('m', 0)}</code>",
        f"📥 File taps : <code>{d.get('f', 0)}</code>",
        f"🆕 Naye groups : <code>{d.get('ng', 0)}</code>",
        f"📝 Requests : <code>{d.get('rq', 0)}</code>  ✅ Poori : <code>{d.get('rf', 0)}</code>",
        f"\n👥 Groups : <code>{len(groups)}</code>   🟢 {on_count}   🔴 {len(groups) - on_count}",
    ]
    if top:
        lines.append("\n🏆 <b>Top groups</b>")
        for cid, n in top:
            lines.append(f"• {_e(titles.get(cid, cid))} : <code>{n}</code>")
    return "\n".join(lines)


async def _maybe_report():
    if REPORT_HOUR < 0:
        return
    now = datetime.now(IST)
    if now.hour < REPORT_HOUR:
        return
    today = _today()
    meta = await _daily().find_one({"_id": "meta"}) or {}
    if meta.get("last_report") == today:
        return
    await _daily().update_one({"_id": "meta"}, {"$set": {"last_report": today}}, upsert=True)
    await _notify(await _build_report(_today(1), "Kal ka report"))


# --------------------------------------------------------------------------- #
# background loop: save stats, finish timers, daily report, clean up
# --------------------------------------------------------------------------- #
async def _tick(n):
    await _flush()
    now = time.time()
    for cid, until in list(UNTIL.items()):
        if until and now >= until and not STATE.get(cid, NEW_GROUP_ON):
            doc = await db.grp.find_one({"id": cid}) or {}
            await _set(cid, True)
            await _notify(f"⏱ Timer khatam: <b>{_e(doc.get('title', cid))}</b> ab 🟢 ON hai.")
        elif until and now >= until:
            UNTIL.pop(cid, None)
    await _maybe_report()
    if n % 120 == 0:  # about once an hour
        for uid in [u for u, t in _blocked.items() if t < now]:
            _blocked.pop(uid, None)
        for uid in [u for u, dq in _flood.items() if not dq or now - dq[-1] > 600]:
            _flood.pop(uid, None)
        try:
            await _reqs().delete_many({"$or": [
                {"done": True, "done_ts": {"$lt": now - 30 * 86400}},
                {"done": False, "ts": {"$lt": now - 60 * 86400}},
            ]})
        except Exception as e:
            logger.warning(f"Raj panel: request cleanup failed: {e}")


async def _loop():
    n = 0
    while True:
        await asyncio.sleep(30)
        try:
            await _tick(n)
        except Exception as e:
            logger.error(f"Raj panel: background task error: {e}")
        try:
            await _delete_due()
        except Exception as e:
            logger.error(f"Raj panel: delete queue error: {e}")
        try:
            await _clone_expiry_tick()
        except Exception as e:
            logger.warning(f"Raj panel: clone expiry failed: {e}")
        try:
            await _flush_alog()
        except Exception as e:
            logger.warning(f"Raj panel: activity log flush failed: {e}")
        n += 1


async def _safe_answer(query, text=None, **kw):
    """query.answer that never crashes on an old/expired button (QUERY_ID_INVALID)."""
    try:
        await query.answer(text, **kw)
    except Exception as e:
        logger.debug(f"Raj panel: answer skipped: {e}")


def _main_client():
    """The main bot client, even if no main-bot update has arrived yet (e.g. right after boot)."""
    if CLIENT is None:
        try:
            from raj_dev.Bot import raj_bot
            if getattr(raj_bot, "me", None) and getattr(raj_bot, "is_connected", False):
                _ensure_tasks(raj_bot)
        except Exception:
            pass
    return CLIENT


async def _boot_watch():
    for _ in range(90):                      # wait (max ~3 min) until the main bot is online
        if _main_client() is not None:
            return
        await asyncio.sleep(2)


def _ensure_tasks(client):
    global CLIENT, _task
    if not _is_main(client):        # clone bots never take over the background jobs
        return
    CLIENT = client
    _install_temp_ctx()
    _clones_boot_once()
    _late_poster_patch()
    if not _vars_applied:
        asyncio.get_running_loop().create_task(_apply_saved_vars())
    if _task is None or _task.done():
        _task = asyncio.get_running_loop().create_task(_loop())


# --------------------------------------------------------------------------- #
# anti-spam
# --------------------------------------------------------------------------- #
def _flooded(uid):
    if FLOOD_MSGS <= 0 or FLOOD_SECS <= 0:
        return False
    now = time.time()
    if _blocked.get(uid, 0) > now:
        return True
    dq = _flood.setdefault(uid, deque())
    dq.append(now)
    while dq and now - dq[0] > FLOOD_SECS:
        dq.popleft()
    if len(dq) > FLOOD_MSGS:
        _blocked[uid] = now + FLOOD_BLOCK
        dq.clear()
        return True
    return False


# --------------------------------------------------------------------------- #
# notice shown in a group that is switched OFF
# --------------------------------------------------------------------------- #
OFF_NOTICE = os.environ.get("RAJ_OFF_NOTICE", "1").strip() not in ("0", "false", "False", "no")
OFF_PRICE_INR = os.environ.get("RAJ_OFF_PRICE_INR", "95").strip()
OWNER_USERNAME = os.environ.get("RAJ_OWNER_USERNAME", "raj_dev_01").strip().lstrip("@")
OFF_NOTICE_SECS = _env_int("RAJ_OFF_NOTICE_SECS", 600)
_off_last = {}


async def _off_notice(client, message):
    try:
        if not OFF_NOTICE or not message.text or (message.from_user and message.from_user.is_bot):
            return
        cid = message.chat.id
        now = time.time()
        if now - _off_last.get(cid, 0) < OFF_NOTICE_SECS:
            return
        _off_last[cid] = now
        text = (
            "⚠️ <b>This group's bot service is currently inactive.</b>\n\n"
            "To activate it, please contact the owner.\n"
            f"💰 Server cost: <b>$1</b> (≈ ₹{OFF_PRICE_INR}) – this covers the bot's server charges.\n\n"
            f"👤 Owner: @{OWNER_USERNAME}"
        )
        sent = await message.reply_text(text, disable_web_page_preview=True)

        async def _del():
            await asyncio.sleep(120)
            try:
                await sent.delete()
            except Exception:
                pass
        asyncio.create_task(_del())
    except Exception as e:
        logger.debug(f"Raj panel: off notice failed: {e}")


# --------------------------------------------------------------------------- #
# gates (run before every other plugin)
# --------------------------------------------------------------------------- #
@Client.on_message(filters.group & filters.incoming & ~filters.service, group=-1)
async def raj_message_gate(client, message):
    await _load()
    _ensure_tasks(client)
    cid = message.chat.id
    uid = message.from_user.id if message.from_user else None
    owner = uid is not None and uid in ADMINS

    if _loaded and cid not in KNOWN:  # every group the bot sees shows up in /raj
        await _ensure_saved(cid, message.chat.title or "")

    if not owner:
        if not is_on(cid):
            await _off_notice(client, message)
            raise StopPropagation
        if uid is not None and _flooded(uid):
            raise StopPropagation
        txt = message.text or ""
        if txt and not txt.startswith("/"):
            _count(cid, "m")


@Client.on_callback_query(group=-1)
async def raj_callback_gate(client, query):
    msg = query.message
    if not msg or msg.chat.type not in (enums.ChatType.GROUP, enums.ChatType.SUPERGROUP):
        return
    await _load()
    owner = query.from_user.id in ADMINS
    if is_on(msg.chat.id) or owner:
        if not owner and (query.data or "").startswith(("file", "sendfiles", "allfiles")):
            _count(msg.chat.id, "f")
        return
    try:
        await query.answer("🚫 Bot is OFF in this group.", show_alert=True)
    except Exception:
        pass
    raise StopPropagation


# --------------------------------------------------------------------------- #
# new group alert
# --------------------------------------------------------------------------- #
@Client.on_message(filters.group & filters.new_chat_members, group=-1)
async def raj_new_group(client, message):
    try:
        me = temp.ME or (await client.get_me()).id
        if me not in [u.id for u in message.new_chat_members]:
            return
        cid = message.chat.id
        if cid in ALERTED:
            return
        ALERTED.add(cid)
        await _load()
        _ensure_tasks(client)
        _pend_daily["ng"] += 1
        link, members = await _group_info(client, cid, create_link=False)
        who = message.from_user.mention if message.from_user else "Anonymous"
        status = "🟢 ON" if is_on(cid) else "🔴 OFF"
        text = (
            "<b>🆕 Naye group mein bot add hua</b>\n\n"
            f"📛 {_e(message.chat.title)}\n"
            f"🆔 <code>{cid}</code>\n"
            f"👥 Members : <code>{members if members is not None else 'N/A'}</code>\n"
            f"👤 Added by : {who}\n"
            f"🔗 {_e(link) if link else 'link nahi mila'}\n"
            f"⚙️ Abhi : <b>{status}</b>"
        )
        markup = Markup([
            [Btn("🟢 ON karo", callback_data=f"rajg|a|{cid}|1"), Btn("🔴 OFF rakho", callback_data=f"rajg|a|{cid}|0")],
            [Btn("🚪 Reject & Leave", callback_data=f"rajg|al|{cid}")],
        ])
        await _notify(text, markup)
    except Exception as e:
        logger.error(f"Raj panel: new group alert failed: {e}")


# --------------------------------------------------------------------------- #
# panel screens
# --------------------------------------------------------------------------- #
async def _render(page):
    groups = await _all_groups()
    total = len(groups)
    on_count = sum(1 for g in groups if is_on(g["id"]))
    pages = max(1, math.ceil(total / PAGE_SIZE))
    page = min(max(page, 0), pages - 1)
    chunk = groups[page * PAGE_SIZE:(page + 1) * PAGE_SIZE]

    text = (
        "<b>⚙️ Raj Control Panel</b>\n\n"
        f"👥 Total groups : <code>{total}</code>\n"
        f"🟢 ON : <code>{on_count}</code>    🔴 OFF : <code>{total - on_count}</code>\n"
        f"🆕 New groups default : <b>{'ON' if NEW_GROUP_ON else 'OFF'}</b>\n\n"
        "👇 Naam pe tap = ON/OFF   |   🔗 pe tap = card (link, stats, settings)\n"
        f"📄 Page {page + 1}/{pages}"
    )
    if not total:
        text += "\n\n<i>Abhi koi group nahi mila. Bot ko jis group mein pehla message milega, wo yahan aa jayega.</i>"

    rows = []
    for g in chunk:
        icon = "🟢" if is_on(g["id"]) else "🔴"
        rows.append([
            Btn(f"{icon} {g['title'][:26]}", callback_data=f"rajg|t|{g['id']}|{page}"),
            Btn("🔗", callback_data=f"rajg|i|{g['id']}|{page}"),
        ])
    if chunk:
        rows.append([Btn("🟢 Sab ON", callback_data=f"rajg|ao|{page}"), Btn("🔴 Sab OFF", callback_data=f"rajg|af|{page}")])
        rows.append([Btn("📋 Page ke links", callback_data=f"rajg|l|{page}"), Btn("🧹 Inactive", callback_data=f"rajg|ia|{page}")])
        rows.append([Btn("📊 Stats", callback_data=f"rajg|sx|{page}"), Btn("📤 CSV", callback_data=f"rajg|ex|{page}")])
    rows.append([Btn("⚙️ Switches", callback_data="rajg|vs|0"), Btn("📋 Variables", callback_data="rajg|vl|0")])
    rows.append([Btn("📖 Commands", callback_data="rajg|cl"), Btn("🧬 Clones", callback_data="rajg|cn")])
    nav = []
    if page > 0:
        nav.append(Btn("◀️ Prev", callback_data=f"rajg|p|{page - 1}"))
    nav.append(Btn("🔄 Refresh", callback_data=f"rajg|p|{page}"))
    if page < pages - 1:
        nav.append(Btn("Next ▶️", callback_data=f"rajg|p|{page + 1}"))
    rows.append(nav)
    rows.append([Btn("❌ Close", callback_data="close_data")])
    return text, Markup(rows)


# --------------------------------------------------------------------------- #
# command guide : /raj -> "Commands" (sections, 10 per page, with examples)
# --------------------------------------------------------------------------- #
CMD_PER_PAGE = 10
CMD_GUIDE = [
    ("⭐ Premium", [
        ("/plan", "Premium plans dekho", "/plan"),
        ("/myplan", "Apna premium status", "/myplan"),
        ("/add_premium", "User ko premium do (ID + time)", "/add_premium 123456789 30d"),
        ("/remove_premium", "Premium hatao", "/remove_premium 123456789"),
        ("/get_premium", "Kisi ka premium status", "/get_premium 123456789"),
        ("/premium_users", "Sab premium users ki list", "/premium_users"),
        ("/add_redeem", "Redeem codes banao", "/add_redeem 1d 5"),
        ("/redeem", "User redeem code lagata hai", "/redeem ABC123XYZ"),
        ("/trial_reset", "Free trial reset karo", "/trial_reset 123456789"),
    ]),
    ("🎬 Movie / Search", [
        ("/start", "Bot start / file deep-link", "/start"),
        ("/movies", "Latest movies list", "/movies"),
        ("/series", "Latest series list", "/series"),
        ("/trendlist", "Trending searches", "/trendlist"),
        ("/top_search", "Top searched words", "/top_search"),
        ("/imdb", "Movie ki IMDb info", "/imdb Pushpa 2"),
        ("/request", "Movie request karo", "/request Kalki 2898 AD"),
        ("/pm_search", "PM mein search on/off", "/pm_search on"),
        ("/font", "Text ka font style badlo", "/font Raj Dev"),
        ("/img", "Photo ko link banao (reply karke)", "/img  (photo pe reply)"),
    ]),
    ("🛠 Group Settings", [
        ("/settings", "Group ki settings panel", "/settings"),
        ("/set_template", "IMDb caption template", "/set_template"),
        ("/set_caption", "File ka caption", "/set_caption {file_name}"),
        ("/set_shortner", "Link shortener 1", "/set_shortner site.com API_KEY"),
        ("/set_shortner_2", "Link shortener 2", "/set_shortner_2 site.com API_KEY"),
        ("/set_shortner_3", "Link shortener 3", "/set_shortner_3 site.com API_KEY"),
        ("/set_tutorial", "Verify tutorial link 1", "/set_tutorial https://t.me/..."),
        ("/set_time", "Verify time (seconds)", "/set_time 3600"),
        ("/set_fsub", "Force-subscribe channel", "/set_fsub -1001234567890"),
        ("/set_log_channel", "Group ka log channel", "/set_log_channel -1001234567890"),
        ("/verify", "Group verify on/off", "/verify off"),
        ("/del_msg", "Auto-delete message set", "/del_msg"),
    ]),
    ("👑 Admin / Users", [
        ("/users", "Total users", "/users"),
        ("/chats", "Total groups list", "/chats"),
        ("/stats", "Bot ki database stats", "/stats"),
        ("/ban", "User ban karo", "/ban 123456789 spam"),
        ("/unban", "User unban karo", "/unban 123456789"),
        ("/details", "User/group details", "/details 123456789"),
        ("/id", "ID dekho", "/id"),
        ("/info", "User ki info", "/info 123456789"),
        ("/send", "User ko message bhejo", "/send 123456789 (message pe reply)"),
        ("/leave", "Bot group chhode", "/leave -1001234567890"),
        ("/disable", "Group ko ban karo", "/disable -1001234567890 reason"),
        ("/enable", "Group ban hatao", "/enable -1001234567890"),
        ("/invite", "Group ka invite link", "/invite -1001234567890"),
    ]),
    ("📢 Broadcast / Files", [
        ("/broadcast", "Sab users ko message (reply)", "/broadcast  (message pe reply)"),
        ("/grp_broadcast", "Sab groups ko message (reply)", "/grp_broadcast  (message pe reply)"),
        ("/movie_update", "Update channel notice on/off", "/movie_update on"),
        ("/delete", "File delete (reply karke)", "/delete  (file pe reply)"),
        ("/deletefiles", "Keyword wali sab files delete", "/deletefiles camrip"),
        ("/deleteall", "Database ki sab files delete", "/deleteall"),
        ("/setskip", "Indexing skip number", "/setskip 100"),
        ("/clear_junk", "Dead users hatao", "/clear_junk"),
        ("/junk_group", "Dead groups hatao", "/junk_group"),
        ("/delreq", "Join-request data saaf", "/delreq"),
        ("/resetallgroup", "Sab groups ki setting reset", "/resetallgroup"),
    ]),
    ("🧰 System", [
        ("/commands", "Bot ke commands list", "/commands"),
        ("/alive", "Bot zinda hai ya nahi", "/alive"),
        ("/ping", "Bot ki speed", "/ping"),
        ("/system", "Server ki info", "/system"),
        ("/logs", "Error log file", "/logs"),
        ("/restart", "Bot restart", "/restart"),
        ("/reload", "Bot reload", "/reload"),
        ("/stickerid", "Sticker ID (reply)", "/stickerid  (sticker pe reply)"),
    ]),
    ("🤖 Raj Panel", [
        ("/raj", "Groups ON/OFF panel (PM)", "/raj"),
        ("/raj on|off|status", "Group ke andar on/off/status", "/raj off"),
        ("/rajstats", "Aaj/kal ka report", "/rajstats"),
        ("/rajexport", "Groups ki CSV file", "/rajexport"),
        ("/rajcast", "ON groups ko message (reply)", "/rajcast  (message pe reply)"),
        ("/promo", "Movie ke baad jaane wale posts", "/promo"),
        ("/cancel", "Post add / form cancel", "/cancel"),
        ("/dev", "Apna bot connect karo (clone form)", "/dev"),
        ("/setplans", "Clone plan list badlo (din:price)", "/setplans 3:5,5:10,15:20"),
        ("/setpay", "Buyer ko dikhne wala payment text", "/setpay UPI: raj@upi"),
    ]),
]


def _cmd_sections():
    rows = []
    for i, (name, items) in enumerate(CMD_GUIDE):
        rows.append([Btn(f"{name} ({len(items)})", callback_data=f"rajg|cm|{i}|0")])
    rows.append([Btn("⬅️ Back", callback_data="rajg|p|0")])
    total = sum(len(i) for _, i in CMD_GUIDE)
    return (f"📖 <b>Commands guide</b>\nKul {total} commands. Section chuno:", Markup(rows))


def _cmd_page(sec, page):
    name, items = CMD_GUIDE[sec]
    pages = max(1, math.ceil(len(items) / CMD_PER_PAGE))
    page = max(0, min(page, pages - 1))
    chunk = items[page * CMD_PER_PAGE:(page + 1) * CMD_PER_PAGE]
    lines = [f"📖 <b>{name}</b>  (page {page + 1}/{pages})", ""]
    for cmd, desc, example in chunk:
        lines.append(f"<b>{html.escape(cmd)}</b> — {html.escape(desc)}\n   ▫️ <code>{html.escape(example)}</code>")
    nav = []
    if page > 0:
        nav.append(Btn("◀️ Prev", callback_data=f"rajg|cm|{sec}|{page - 1}"))
    if page < pages - 1:
        nav.append(Btn("Next ▶️", callback_data=f"rajg|cm|{sec}|{page + 1}"))
    rows = [nav] if nav else []
    rows.append([Btn("📚 Sections", callback_data="rajg|cl"), Btn("⬅️ Panel", callback_data="rajg|p|0")])
    return "\n".join(lines), Markup(rows)


# --------------------------------------------------------------------------- #
# Switches (live ON/OFF) and Variables list
# --------------------------------------------------------------------------- #
# kind "info": a bool in info.py, flipped in info and in every loaded module that copied it
# kind "own" : a flag inside this file
# kind "db"  : the bot's own database switch (same as /pm_search and /movie_update)
SWITCHES = [
    ("PREMIUM_STREAM_MODE", "Stream: Premium only", "info"),
    ("STREAM_MODE", "Stream/Download button", "info"),
    ("EMOJI_MODE", "Bot's own reaction", "info"),
    ("RAJ_REACT", "Raj reaction (movie)", "own"),
    ("RAJ_OFF_NOTICE", "OFF-group notice", "own"),
    ("RAJ_COLOR_BUTTONS", "Colour buttons", "own"),
    ("RAJ_TMDB_SEARCH", "TMDB poster (search)", "own"),
    ("RAJ_PROTECT_FREE", "Free: no forward (PM)", "own"),
    ("RAJ_ACTIVITY_LOG", "Live activity log", "own"),
    ("RAJ_LOG_HIDE_NAMES", "Log: hide names", "own"),
    ("RAJ_CLONE_OPEN", "/dev clone form open", "own"),
    ("RAJ_PROTECT_ALL", "Protect ALL files", "own"),
    ("PM_SEARCH", "PM search", "db"),
    ("MOVIE_UPDATE", "Update channel post", "db"),
    ("TMDB_POSTER", "TMDB poster (channel)", "info"),
    ("MELCOW_NEW_USERS", "Welcome new users", "info"),
    ("PROTECT_CONTENT", "Protect content", "info"),
    ("SPELL_CHECK_REPLY", "Spell check reply", "info"),
    ("LINK_PREVIEW", "Link preview in post", "info"),
    ("LANDSCAPE_POSTER", "Landscape poster", "info"),
    ("NO_RESULTS_MSG", "No-result log msg", "info"),
    ("BUTTON_MODE", "Button mode (new grp)", "info"),
    ("IMDB", "IMDB poster (new grp)", "info"),
    ("AUTO_DELETE", "Auto delete (new grp)", "info"),
]
SW_PER_PAGE = 10
SECRET_HINTS = ("TOKEN", "HASH", "KEY", "SECRET", "PASSWORD", "URI", "MONGO", "SESSION")
_vars_applied = False


def _vars_col():
    return db.db["raj_vars"]


def _bot_id():
    try:
        return CLIENT.me.id
    except Exception:
        return temp.ME


def _set_info_flag(name, value):
    import info as _i
    setattr(_i, name, value)
    if isinstance(globals().get(name), bool):
        globals()[name] = value
    for mname, mod in list(sys.modules.items()):
        try:
            if mod is not None and mname != "info" and isinstance(getattr(mod, name, None), bool):
                setattr(mod, name, value)
        except Exception:
            pass


def _set_own_flag(name, value):
    global REACT_ON, OFF_NOTICE, COLOR_BTNS, POSTER_SOURCE, PROTECT_FREE, ACTIVITY_LOG, LOG_MASK, CLONE_OPEN, PROTECT_ALL
    if name == "RAJ_REACT":
        REACT_ON = value
        if value:
            _install_react_patch()
    elif name == "RAJ_OFF_NOTICE":
        OFF_NOTICE = value
    elif name == "RAJ_COLOR_BUTTONS":
        COLOR_BTNS = value
    elif name == "RAJ_TMDB_SEARCH":
        POSTER_SOURCE = "tmdb" if value else "imdb"
    elif name == "RAJ_PROTECT_FREE":
        PROTECT_FREE = value
    elif name == "RAJ_ACTIVITY_LOG":
        ACTIVITY_LOG = value
    elif name == "RAJ_LOG_HIDE_NAMES":
        LOG_MASK = value
    elif name == "RAJ_CLONE_OPEN":
        CLONE_OPEN = value
    elif name == "RAJ_PROTECT_ALL":
        PROTECT_ALL = value


async def _get_switch(name, kind):
    if kind == "info":
        import info as _i
        return bool(getattr(_i, name, False))
    if kind == "own":
        return {"RAJ_REACT": REACT_ON, "RAJ_OFF_NOTICE": OFF_NOTICE, "RAJ_COLOR_BUTTONS": COLOR_BTNS,
                "RAJ_TMDB_SEARCH": POSTER_SOURCE == "tmdb", "RAJ_PROTECT_FREE": PROTECT_FREE, "RAJ_ACTIVITY_LOG": ACTIVITY_LOG, "RAJ_LOG_HIDE_NAMES": LOG_MASK, "RAJ_CLONE_OPEN": CLONE_OPEN, "RAJ_PROTECT_ALL": PROTECT_ALL}[name]
    if name == "PM_SEARCH":
        return bool(await db.pm_search_status(_bot_id()))
    return bool(await db.movie_update_status(_bot_id()))


async def _put_switch(name, kind, value):
    if kind == "info":
        _set_info_flag(name, value)
    elif kind == "own":
        _set_own_flag(name, value)
    elif name == "PM_SEARCH":
        await db.update_pm_search_status(_bot_id(), value)
        return
    else:
        await db.update_movie_update_status(_bot_id(), value)
        return
    await _vars_col().update_one({"_id": name}, {"$set": {"value": value}}, upsert=True)


async def _apply_saved_vars():
    """After a restart the switches saved from the panel win over the Render env values."""
    global _vars_applied
    if _vars_applied:
        return
    _vars_applied = True
    try:
        kinds = {n: k for n, _, k in SWITCHES}
        async for d in _vars_col().find({}):
            k = kinds.get(d["_id"])
            if k == "info":
                _set_info_flag(d["_id"], bool(d["value"]))
            elif k == "own":
                _set_own_flag(d["_id"], bool(d["value"]))
    except Exception as e:
        logger.warning(f"Raj panel: could not load saved switches: {e}")


async def _render_switches(page):
    pages = max(1, math.ceil(len(SWITCHES) / SW_PER_PAGE))
    page = max(0, min(page, pages - 1))
    chunk = SWITCHES[page * SW_PER_PAGE:(page + 1) * SW_PER_PAGE]
    rows, row = [], []
    for i, (name, label, kind) in enumerate(chunk, start=page * SW_PER_PAGE):
        try:
            on = await _get_switch(name, kind)
        except Exception:
            on = False
        row.append(Btn(f"{'✅' if on else '❌'} {label}", callback_data=f"rajg|vt|{i}|{page}"))
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    nav = []
    if page > 0:
        nav.append(Btn("◀️ Prev", callback_data=f"rajg|vs|{page - 1}"))
    if page < pages - 1:
        nav.append(Btn("Next ▶️", callback_data=f"rajg|vs|{page + 1}"))
    if nav:
        rows.append(nav)
    rows.append([Btn("📋 Variables list", callback_data="rajg|vl|0"), Btn("⬅️ Panel", callback_data="rajg|p|0")])
    text = (f"⚙️ <b>Bot switches</b>  (page {page + 1}/{pages})\n"
            "Dabate hi turant ON/OFF — redeploy nahi chahiye, restart ke baad bhi yaad rahega.\n"
            "<i>(new grp) = sirf naye groups ka default; purane groups /settings ya /raj se.</i>")
    return text, Markup(rows)


def _env_catalog():
    """Every environment variable the bot reads (parsed from info.py) + the Raj ones."""
    out, seen = [], set()
    try:
        import info as _i
        src = open(os.path.join(os.path.dirname(_i.__file__), "info.py"), encoding="utf-8").read()
        for line in src.splitlines():
            names = re.findall(r"(?:environ|getenv)(?:\.get)?\(\s*[\"'](\w+)[\"']", line) + \
                    re.findall(r"environ\[[\"'](\w+)[\"']\]", line)
            note = line.split("#", 1)[1].strip() if "#" in line else ""
            for n in names:
                if n not in seen:
                    seen.add(n)
                    out.append((n, note[:70]))
    except Exception as e:
        logger.warning(f"Raj panel: could not read info.py: {e}")
    extra = [
        ("RAJ_REACT", "Movie message pe reaction (1/0)"), ("RAJ_REACT_EMOJIS", "Reaction emojis, comma se"),
        ("RAJ_POSTER_SOURCE", "tmdb | imdb search poster"), ("RAJ_OFF_NOTICE", "OFF group notice (1/0)"),
        ("RAJ_OFF_PRICE_INR", "Notice mein rupee price"), ("RAJ_OWNER_USERNAME", "Notice mein owner username"),
        ("RAJ_OFF_NOTICE_SECS", "Notice gap (seconds)"), ("RAJ_PROMO_COOLDOWN", "Promo gap per user (seconds)"),
        ("RAJ_COLOR_BUTTONS", "Colour buttons (1/0)"), ("RAJ_REPORT_HOUR", "Daily report hour (IST)"),
        ("RAJ_FLOOD_MSGS", "Anti-flood messages"), ("RAJ_FLOOD_SECS", "Anti-flood window"),
        ("RAJ_FLOOD_BLOCK", "Anti-flood block seconds"), ("RAJ_INACTIVE_DAYS", "Inactive group days"),
        ("NEW_GROUP_DEFAULT", "New group on/off"),
    ]
    for n, note in extra:
        if n not in seen:
            seen.add(n)
            out.append((n, note))
    return out


async def _render_vars(page):
    cat = _env_catalog()
    pages = max(1, math.ceil(len(cat) / CMD_PER_PAGE))
    page = max(0, min(page, pages - 1))
    lines = [f"📋 <b>Variables</b>  (page {page + 1}/{pages}, kul {len(cat)})",
             "✅ = Render mein set hai · ▫️ = default chal raha hai", ""]
    for name, note in cat[page * CMD_PER_PAGE:(page + 1) * CMD_PER_PAGE]:
        val = os.environ.get(name)
        if val is None:
            state = "▫️ default"
        elif any(h in name.upper() for h in SECRET_HINTS):
            state = "✅ set (chhupa hua)"
        else:
            state = f"✅ {html.escape(val[:35])}"
        lines.append(f"<code>{name}</code> — {state}" + (f"\n   <i>{html.escape(note)}</i>" if note else ""))
    nav = []
    if page > 0:
        nav.append(Btn("◀️ Prev", callback_data=f"rajg|vl|{page - 1}"))
    if page < pages - 1:
        nav.append(Btn("Next ▶️", callback_data=f"rajg|vl|{page + 1}"))
    rows = [nav] if nav else []
    rows.append([Btn("⚙️ Switches", callback_data="rajg|vs|0"), Btn("⬅️ Panel", callback_data="rajg|p|0")])
    return "\n".join(lines), Markup(rows)


async def _render_detail(client, cid, page):
    doc = await db.grp.find_one({"id": cid}) or {}
    title = doc.get("title") or str(cid)
    link, members = await _group_info(client, cid)
    on = is_on(cid)
    banned = bool((doc.get("chat_status") or {}).get("is_disabled"))
    try:
        settings = await get_settings(cid)
    except Exception:
        settings = {}

    lines = [
        f"<b>{'🟢' if on else '🔴'} {_e(title)}</b>\n",
        f"🆔 <code>{cid}</code>",
        f"👥 Members : <code>{members if members is not None else 'N/A'}</code>",
        f"⚙️ Bot : <b>{'ON' if on else 'OFF'}</b>" + (" (🚫 banned)" if banned else ""),
        f"🔍 Searches : <code>{doc.get('raj_msgs', 0)}</code>   📥 Files : <code>{doc.get('raj_files', 0)}</code>",
        f"🕒 Last active : {_ago(doc.get('raj_last'))}",
    ]
    until = UNTIL.get(cid)
    if until and not STATE.get(cid, NEW_GROUP_ON) and until > time.time():
        lines.append(f"⏱ ON hoga : {max(1, int((until - time.time()) // 60))} min mein")
    lines.append(f"🔗 {_e(link) if link else '<i>link nahi mila (bot admin nahi ya group se hata diya gaya)</i>'}")

    rows = []
    if link:
        rows.append([Btn("🔗 Group kholo", url=link)])
    rows.append([Btn("🔴 OFF karo" if on else "🟢 ON karo", callback_data=f"rajg|d|{cid}|{page}")])
    if on:
        rows.append([Btn("⏱ 1h OFF", callback_data=f"rajg|m|{cid}|1|{page}"),
                     Btn("⏱ 6h OFF", callback_data=f"rajg|m|{cid}|6|{page}"),
                     Btn("⏱ 24h OFF", callback_data=f"rajg|m|{cid}|24|{page}")])
    row = []
    for code, (key, label) in SETTING_KEYS.items():
        default = _def(key)
        row.append(Btn(f"{'✅' if settings.get(key, default) else '❌'} {label}", callback_data=f"rajg|s|{cid}|{code}|{page}"))
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    rows.append([
        Btn("🚪 Leave", callback_data=f"rajg|lv|{cid}|{page}"),
        Btn("✅ Unban" if banned else "🚫 Ban", callback_data=f"rajg|{'ub' if banned else 'bn'}|{cid}|{page}"),
        Btn("🗑 List se hatao", callback_data=f"rajg|rm|{cid}|{page}"),
    ])
    rows.append([Btn("⬅️ Back", callback_data=f"rajg|p|{page}")])
    return "\n".join(lines), Markup(rows)


async def _render_links(client, page):
    groups = await _all_groups()
    pages = max(1, math.ceil(len(groups) / PAGE_SIZE))
    page = min(max(page, 0), pages - 1)
    chunk = groups[page * PAGE_SIZE:(page + 1) * PAGE_SIZE]
    infos = await asyncio.gather(*[_group_info(client, g["id"]) for g in chunk])
    lines = [f"<b>📋 Group links  (page {page + 1}/{pages})</b>\n"]
    for g, (link, members) in zip(chunk, infos):
        icon = "🟢" if is_on(g["id"]) else "🔴"
        lines.append(
            f"{icon} <b>{_e(g['title'])}</b>\n"
            f"🆔 <code>{g['id']}</code>  👥 {members if members is not None else 'N/A'}\n"
            f"🔗 {_e(link) if link else '<i>link nahi mila</i>'}\n"
        )
    return "\n".join(lines), Markup([[Btn("⬅️ Back", callback_data=f"rajg|p|{page}")]])


async def _inactive_list():
    limit = time.time() - INACTIVE_DAYS * 86400
    return [g for g in await _all_groups() if g["last"] and g["last"] < limit]


def _confirm(text, yes, no):
    return text, Markup([[Btn("✅ Haan", callback_data=yes), Btn("❌ Nahi", callback_data=no)]])


async def _export_csv():
    groups = await _all_groups()
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["title", "id", "bot_status", "banned", "searches", "file_taps", "last_active_ist", "link"])
    for g in groups:
        last = datetime.fromtimestamp(g["last"], IST).strftime("%Y-%m-%d %H:%M") if g["last"] else ""
        w.writerow([g["title"], g["id"], "ON" if is_on(g["id"]) else "OFF", "yes" if g["banned"] else "no",
                    g["msgs"], g["files"], last, g["link"] or ""])
    out = io.BytesIO(buf.getvalue().encode("utf-8-sig"))
    out.name = "raj_groups.csv"
    return out, len(groups)


# --------------------------------------------------------------------------- #
# commands (private chat)
# --------------------------------------------------------------------------- #
@Client.on_message(filters.private & filters.command("raj") & filters.user(ADMINS))
async def raj_panel(client, message):
    await _load()
    _ensure_tasks(client)
    text, markup = await _render(0)
    await message.reply_text(text, reply_markup=markup, disable_web_page_preview=True)


@Client.on_message(filters.private & filters.command("rajstats") & filters.user(ADMINS))
async def raj_stats(client, message):
    await _load()
    _ensure_tasks(client)
    text = await _build_report(_today(), "Aaj ka report") + "\n\n" + await _build_report(_today(1), "Kal ka report")
    await message.reply_text(text)


@Client.on_message(filters.private & filters.command("rajexport") & filters.user(ADMINS))
async def raj_export(client, message):
    await _load()
    doc, n = await _export_csv()
    await client.send_document(message.chat.id, doc, caption=f"📤 {n} groups")


@Client.on_message(filters.private & filters.command("rajcast") & filters.user(ADMINS))
async def raj_cast(client, message):
    await _load()
    _ensure_tasks(client)
    if not message.reply_to_message:
        return await message.reply_text("Kisi message ko reply karke <code>/rajcast</code> likho. Wo sabhi 🟢 ON groups mein jayega.")
    targets = [g for g in await _all_groups() if is_on(g["id"]) and not g["banned"]]
    if not targets:
        return await message.reply_text("Koi ON group nahi mila.")
    token = uuid.uuid4().hex[:8]
    CAST[token] = (message.chat.id, message.reply_to_message.id)
    await message.reply_text(
        f"📢 Ye message <b>{len(targets)}</b> ON groups mein bhejna hai?",
        reply_markup=Markup([[Btn("✅ Haan, bhejo", callback_data=f"rajg|c|y|{token}"),
                              Btn("❌ Cancel", callback_data=f"rajg|c|n|{token}")]]),
    )


async def _do_cast(client, status, from_chat, msg_id):
    targets = [g for g in await _all_groups() if is_on(g["id"]) and not g["banned"]]
    ok = fail = 0
    for i, g in enumerate(targets, 1):
        try:
            try:
                await client.copy_message(g["id"], from_chat, msg_id)
            except FloodWait as fw:
                await asyncio.sleep(getattr(fw, "value", 5) + 1)
                await client.copy_message(g["id"], from_chat, msg_id)
            ok += 1
        except Exception as e:
            fail += 1
            logger.warning(f"Raj panel: cast to {g['id']} failed: {e}")
        if i % 10 == 0:
            try:
                await status.edit_text(f"📢 Bhej raha hoon... {i}/{len(targets)}")
            except Exception:
                pass
        await asyncio.sleep(0.4)
    try:
        await status.edit_text(f"📢 <b>Ho gaya</b>\n\n✅ Gaya : <code>{ok}</code>\n❌ Fail : <code>{fail}</code>")
    except Exception:
        pass


# --------------------------------------------------------------------------- #
# panel buttons
# --------------------------------------------------------------------------- #
async def _leave(client, cid):
    try:
        await client.leave_chat(cid)
        return True
    except Exception as e:
        logger.warning(f"Raj panel: could not leave {cid}: {e}")
        return False


async def _raj_panel_cb_impl(client, query):
    await _load()
    _ensure_tasks(client)
    p = query.data.split("|")
    act = p[1]
    ans = ""        # text shown as a small popup
    result = None   # (text, markup) to show

    if act == "p":
        result = await _render(int(p[2]))

    elif act == "vs":                                    # switches screen
        result = await _render_switches(int(p[2]))

    elif act == "vt":                                    # flip one switch
        idx, page = int(p[2]), int(p[3])
        name, label, kind = SWITCHES[idx]
        new = not await _get_switch(name, kind)
        await _put_switch(name, kind, new)
        ans = f"{label}: {'ON' if new else 'OFF'}"
        result = await _render_switches(page)

    elif act == "vl":                                    # variables list
        result = await _render_vars(int(p[2]))

    elif act == "cn":                                    # clones screen
        result = await _render_clones()

    elif act in ("cd", "cc", "cr", "ce"):                      # disconnect / connect / remove a clone
        ans = await _clone_action(act, int(p[2]))
        result = await _render_clones()

    elif act == "cl":                                    # command guide: sections
        result = _cmd_sections()

    elif act == "cm":                                    # command guide: one section page
        result = _cmd_page(int(p[2]), int(p[3]))

    elif act in ("t", "d"):                              # toggle
        cid, page = int(p[2]), int(p[3])
        new = not is_on(cid)
        await _set(cid, new)
        ans = "🟢 ON kar diya" if new else "🔴 OFF kar diya"
        result = await (_render(page) if act == "t" else _render_detail(client, cid, page))

    elif act == "i":                                     # group card
        result = await _render_detail(client, int(p[2]), int(p[3]))

    elif act == "m":                                     # timer OFF
        cid, hours, page = int(p[2]), int(p[3]), int(p[4])
        await _set(cid, False, until=int(time.time() + hours * 3600))
        ans = f"⏱ {hours} ghante ke liye OFF"
        result = await _render_detail(client, cid, page)

    elif act == "s":                                     # per-group setting toggle
        cid, code, page = int(p[2]), p[3], int(p[4])
        if code in SETTING_KEYS:
            key = SETTING_KEYS[code][0]
            settings = await get_settings(cid)
            default = _def(key)
            value = not settings.get(key, default)
            await save_group_settings(cid, key, value)
            ans = f"{SETTING_KEYS[code][1]} : {'ON' if value else 'OFF'}"
        result = await _render_detail(client, cid, page)

    elif act == "lv":                                    # leave
        cid, page = int(p[2]), int(p[3])
        result = _confirm("🚪 Bot is group ko chhod de?", f"rajg|lvy|{cid}|{page}", f"rajg|i|{cid}|{page}")
    elif act == "lvy":
        cid, page = int(p[2]), int(p[3])
        ans = "Group chhod diya" if await _leave(client, cid) else "Leave nahi ho paya"
        result = await _render(page)

    elif act == "bn":                                    # ban group (same as /disable)
        cid, page = int(p[2]), int(p[3])
        result = _confirm("🚫 Group ko ban karke bot hata de? Wo bot dobara use nahi kar payega.",
                          f"rajg|bny|{cid}|{page}", f"rajg|i|{cid}|{page}")
    elif act == "bny":
        cid, page = int(p[2]), int(p[3])
        await db.disable_chat(cid, "Banned from Raj panel")
        if cid not in temp.BANNED_CHATS:
            temp.BANNED_CHATS.append(cid)
        await _leave(client, cid)
        ans = "🚫 Ban ho gaya"
        result = await _render(page)
    elif act == "ub":
        cid, page = int(p[2]), int(p[3])
        await db.re_enable_chat(cid)
        if cid in temp.BANNED_CHATS:
            temp.BANNED_CHATS.remove(cid)
        ans = "✅ Unban ho gaya"
        result = await _render_detail(client, cid, page)

    elif act == "rm":                                    # remove from the list
        cid, page = int(p[2]), int(p[3])
        result = _confirm("🗑 Is group ko list aur database se hata dein? (Bot group mein rahega to wo dobara aa jayega)",
                          f"rajg|rmy|{cid}|{page}", f"rajg|i|{cid}|{page}")
    elif act == "rmy":
        cid, page = int(p[2]), int(p[3])
        await db.delete_chat(cid)
        KNOWN.discard(cid)
        STATE.pop(cid, None)
        UNTIL.pop(cid, None)
        ans = "🗑 Hata diya"
        result = await _render(page)

    elif act in ("ao", "af"):                            # all on / all off (ask)
        page = int(p[2])
        word = "ON" if act == "ao" else "OFF"
        total = len(await _all_groups())
        result = _confirm(f"⚠️ Saare <b>{total}</b> groups ko <b>{word}</b> karna hai?", f"rajg|{act}y|{page}", f"rajg|p|{page}")
    elif act in ("aoy", "afy"):
        page = int(p[2])
        value = act == "aoy"
        for g in await _all_groups():
            await _set(g["id"], value, g["title"])
        ans = "Sab ON kar diye" if value else "Sab OFF kar diye"
        result = await _render(page)

    elif act == "l":                                     # links of the page
        ans = "Links la raha hoon..."
        result = await _render_links(client, int(p[2]))

    elif act == "ia":                                    # inactive groups
        page = int(p[2])
        inactive = await _inactive_list()
        lines = [f"<b>🧹 Inactive groups</b>  ({INACTIVE_DAYS}+ din se chup)\n",
                 f"Total : <code>{len(inactive)}</code>\n"]
        for g in inactive[:20]:
            lines.append(f"{'🟢' if is_on(g['id']) else '🔴'} {_e(g['title'])}  <i>({_ago(g['last'])})</i>")
        if len(inactive) > 20:
            lines.append(f"... aur {len(inactive) - 20}")
        if not inactive:
            lines.append("<i>Koi inactive group nahi. (Activity ka record ab se banna shuru hua hai.)</i>")
        rows = []
        if inactive:
            rows.append([Btn("🔴 Sabko OFF karo", callback_data=f"rajg|iay|{page}")])
        rows.append([Btn("⬅️ Back", callback_data=f"rajg|p|{page}")])
        result = ("\n".join(lines), Markup(rows))
    elif act == "iay":
        page = int(p[2])
        inactive = await _inactive_list()
        for g in inactive:
            await _set(g["id"], False, g["title"])
        ans = f"{len(inactive)} groups OFF kiye"
        result = await _render(page)

    elif act == "sx":                                    # stats screen
        page = int(p[2])
        text = await _build_report(_today(), "Aaj ka report") + "\n\n" + await _build_report(_today(1), "Kal ka report")
        result = (text, Markup([[Btn("⬅️ Back", callback_data=f"rajg|p|{page}")]]))

    elif act == "ex":                                    # CSV
        doc, n = await _export_csv()
        await client.send_document(query.message.chat.id, doc, caption=f"📤 {n} groups")
        ans = "CSV bhej di"
        result = await _render(int(p[2]))

    elif act == "a":                                     # new-group alert: ON / OFF
        cid, val = int(p[2]), p[3] == "1"
        title = ""
        try:
            title = (await client.get_chat(cid)).title or ""
        except Exception:
            pass
        await _ensure_saved(cid, title)
        await _set(cid, val, title)
        ans = "🟢 ON kar diya" if val else "🔴 OFF rakha"
        result = ((query.message.text.html if getattr(query.message.text, "html", None) else str(query.message.text))
                  + f"\n\n✅ <b>{'ON' if val else 'OFF'} kar diya</b>", Markup([[Btn("⚙️ Panel kholo", callback_data="rajg|p|0")]]))
    elif act == "al":                                    # new-group alert: reject & leave
        cid = int(p[2])
        ok = await _leave(client, cid)
        await db.delete_chat(cid)
        KNOWN.discard(cid)
        STATE.pop(cid, None)
        ans = "Reject kiya" if ok else "Leave nahi ho paya"
        result = ((query.message.text.html if getattr(query.message.text, "html", None) else str(query.message.text))
                  + "\n\n🚪 <b>Reject kiya, bot group se nikal gaya</b>", None)

    elif act == "c":                                     # broadcast confirmation
        yes, token = p[2] == "y", p[3]
        data = CAST.pop(token, None)
        if not yes or not data:
            ans = "Cancel"
            result = ("❌ Cancel ho gaya." if not data or not yes else "", None)
        else:
            ans = "Bhej raha hoon..."
            await query.message.edit_text("📢 Shuru ho raha hai...")
            _spawn(_do_cast(client, query.message, data[0], data[1]))
            await _safe_answer(query, ans)
            return

    await _safe_answer(query, ans)
    if result:
        text, markup = result
        try:
            await query.message.edit_text(text, reply_markup=markup, disable_web_page_preview=True)
        except MessageNotModified:
            pass


# --------------------------------------------------------------------------- #
# quick switch inside a group:  /raj on | /raj off | /raj status
# --------------------------------------------------------------------------- #
@Client.on_message(filters.group & filters.command("raj") & filters.user(ADMINS))
async def raj_group_cmd(client, message):
    await _load()
    _ensure_tasks(client)
    arg = message.command[1].lower() if len(message.command) > 1 else "status"
    cid = message.chat.id
    if arg in ("on", "off"):
        await _set(cid, arg == "on", message.chat.title)
        await message.reply_text("🟢 <b>Bot is ON in this group.</b>" if arg == "on"
                                 else "🔴 <b>Bot is OFF in this group.</b>")
    else:
        await message.reply_text("🟢 <b>Bot is ON in this group.</b>" if is_on(cid)
                                 else "🔴 <b>Bot is OFF in this group.</b>")


# --------------------------------------------------------------------------- #
# request tracker: remember /request and #request, tell the user when the file arrives
# --------------------------------------------------------------------------- #
REQ_RE = re.compile(r"(?is)(?:#request|/request(?:@\w+)?)\s+(.+)")


@Client.on_message(filters.group & filters.incoming & filters.text, group=3)
async def raj_request_capture(client, message):
    try:
        if not message.from_user:
            return
        m = REQ_RE.search(message.text or "")
        if not m:
            return
        text = m.group(1).strip()[:150]
        tokens = _tokens(text)
        if not tokens:
            return
        uid = message.from_user.id
        if await _reqs().find_one({"user_id": uid, "tokens": tokens, "done": False}):
            return
        await _reqs().insert_one({
            "user_id": uid, "name": message.from_user.first_name or "", "chat_id": message.chat.id,
            "text": text, "tokens": tokens, "ts": int(time.time()), "done": False,
        })
        _pend_daily["rq"] += 1
    except Exception as e:
        logger.error(f"Raj panel: request capture failed: {e}")


@Client.on_message(filters.chat(CHANNELS) & (filters.document | filters.video | filters.audio), group=5)
async def raj_new_file(client, message):
    try:
        media = message.document or message.video or message.audio
        name = getattr(media, "file_name", None) or (message.caption or "")
        file_tokens = set(re.findall(r"\w+", name.lower()))
        if not file_tokens:
            return
        _ensure_tasks(client)
        cutoff = int(time.time()) - 60 * 86400
        cursor = _reqs().find({"done": False, "ts": {"$gt": cutoff}}).limit(3000)
        matched = []
        async for req in cursor:
            toks = req.get("tokens") or []
            if toks and set(toks) <= file_tokens:
                matched.append(req)
        for req in matched[:40]:
            await _fulfil(client, req, name)
            await asyncio.sleep(0.2)
    except Exception as e:
        logger.error(f"Raj panel: request matching failed: {e}")


async def _fulfil(client, req, file_name):
    text = (
        "✅ <b>Tumhari request wali movie aa gayi!</b>\n\n"
        f"📝 Request : <i>{_e(req.get('text', ''))}</i>\n"
        f"🎬 File : <code>{_e(file_name[:120])}</code>\n\n"
        "Group mein jaake naam search karo 👇"
    )
    markup = Markup([[Btn("🔍 Search karo", url=GRP_LNK)]]) if GRP_LNK else None
    sent = False
    try:
        await client.send_message(req["user_id"], text, reply_markup=markup)
        sent = True
    except FloodWait as fw:
        await asyncio.sleep(getattr(fw, "value", 5) + 1)
    except Exception:
        pass
    if not sent and is_on(req["chat_id"]):  # user never started the bot -> tell them in the group
        try:
            mention = f'<a href="tg://user?id={req["user_id"]}">{_e(req.get("name") or "User")}</a>'
            await client.send_message(req["chat_id"], f"{mention}\n\n{text}", reply_markup=markup)
            sent = True
        except Exception:
            pass
    try:
        await _reqs().update_one({"_id": req["_id"]}, {"$set": {"done": True, "done_ts": int(time.time())}})
        if sent:
            _pend_daily["rf"] += 1
    except Exception as e:
        logger.error(f"Raj panel: could not close request: {e}")


# --------------------------------------------------------------------------- #
# TMDB posters in search results
# --------------------------------------------------------------------------- #
# The bot normally takes the search-result poster from IMDb only (and only when
# the group's "IMDB Poster" switch is ON). TMDB_API_KEY was used just for the
# update channel. This part makes search results use the TMDB poster too.
#   * IMDb data (cast, director ...) is kept for the caption.
#   * If IMDb finds nothing, a caption is built from TMDB.
#   * If TMDB finds nothing / is down, the normal IMDb poster is used.
POSTER_SOURCE = os.environ.get("RAJ_POSTER_SOURCE", "tmdb").strip().lower()
TMDB_IMG = "https://image.tmdb.org/t/p/w500"
_tmdb_cache = {}
_orig_poster = None
_wrapped_poster = None
_poster_late_done = False


async def _tmdb_get(path, params):
    import aiohttp  # already a dependency of the bot
    timeout = aiohttp.ClientTimeout(total=8)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.get(f"https://api.themoviedb.org/3{path}", params=params) as resp:
            if resp.status != 200:
                raise RuntimeError(f"TMDB status {resp.status}")
            return await resp.json()


def _title_year(query, file=None):
    q = (query or "").strip().lower()
    title, year = q, None
    m_ = re.search(r"[1-2]\d{3}$", q)
    if m_:
        year = m_.group(0)
        title = q[:m_.start()].strip()
    elif file:
        m2 = re.search(r"[1-2]\d{3}", file)
        year = m2.group(0) if m2 else None
    return (title or q), year


async def _tmdb_find(title, year=None):
    key = (title, year)
    if key in _tmdb_cache:
        return _tmdb_cache[key]
    try:
        data = await _tmdb_get("/search/multi", {"api_key": TMDB_API_KEY, "query": title, "include_adult": "false"})
    except Exception as e:  # network / bad key: do not cache, just fall back
        logger.warning(f"Raj panel: TMDB lookup failed for '{title}': {e}")
        return None
    cands = [r for r in data.get("results", []) if r.get("media_type") in ("movie", "tv") and r.get("poster_path")]
    if year:
        same = [r for r in cands if str(r.get("release_date") or r.get("first_air_date") or "").startswith(str(year))]
        cands = same or cands
    result = cands[0] if cands else None
    if len(_tmdb_cache) > 500:
        _tmdb_cache.clear()
    _tmdb_cache[key] = result
    return result


def _tmdb_to_imdb_dict(r):
    """Same keys the search-result template expects, filled from TMDB."""
    na = "N/A"
    media = r.get("media_type", "movie")
    date = r.get("release_date") or r.get("first_air_date") or na
    rating = r.get("vote_average")
    return {
        "title": r.get("title") or r.get("name") or na, "votes": r.get("vote_count") or na, "aka": na,
        "seasons": na, "box_office": na, "localized_title": r.get("original_title") or r.get("original_name") or na,
        "kind": "tv series" if media == "tv" else "movie", "imdb_id": na, "cast": na, "runtime": na,
        "countries": na, "certificates": na, "languages": (r.get("original_language") or na).upper(),
        "director": na, "writer": na, "producer": na, "composer": na, "cinematographer": na,
        "music_team": na, "distributors": na, "release_date": date, "year": date[:4] if date != na else None,
        "genres": na, "poster": TMDB_IMG + r["poster_path"], "plot": (r.get("overview") or "")[:800],
        "rating": str(round(rating, 1)) if rating else na,
        "url": f"https://www.themoviedb.org/{'tv' if media == 'tv' else 'movie'}/{r.get('id')}",
    }


def _make_poster_wrapper(orig):
    async def get_poster(query, bulk=False, id=False, file=None):
        imdb = None
        try:
            imdb = await orig(query, bulk=bulk, id=id, file=file)
        except Exception as e:
            logger.warning(f"Raj panel: IMDb lookup failed for '{query}': {e}")
        if bulk or id or not TMDB_API_KEY or POSTER_SOURCE != "tmdb":
            return imdb
        title, year = _title_year(query, file)
        found = await _tmdb_find(title, year)
        if not found:
            return imdb
        if imdb:
            imdb["poster"] = TMDB_IMG + found["poster_path"]
            return imdb
        return _tmdb_to_imdb_dict(found)

    get_poster._raj_wrapped = True
    return get_poster


def _install_poster_patch():
    """Swap utils.get_poster, and every plugin that already imported it, for the TMDB-aware version."""
    global _orig_poster, _wrapped_poster
    try:
        import utils as _u
    except Exception:
        return
    if _orig_poster is None:
        current = getattr(_u, "get_poster", None)
        if current is None or getattr(current, "_raj_wrapped", False):
            return
        _orig_poster = current
        _wrapped_poster = _make_poster_wrapper(current)
        _u.get_poster = _wrapped_poster
    for name, mod in list(sys.modules.items()):
        if mod is not None and name.startswith(("plugins", "utils")) and getattr(mod, "get_poster", None) is _orig_poster:
            mod.get_poster = _wrapped_poster


def _late_poster_patch():
    """Plugins that were imported before this file still hold the old function; fix them once."""
    global _poster_late_done
    if not _poster_late_done:
        _poster_late_done = True
        _install_poster_patch()
        _install_react_patch()
        _install_seconds_patch()
        _install_activity_patch()
        _alog("🟢 Bot online. Patches: " + ", ".join(f"{k} ✅" for k in _PATCHES) + ("" if _PATCHES else "none")
              + (" | bot's own EMOJI_MODE is ON (it reacts, mine stays off)" if getattr(sys.modules.get("info"), "EMOJI_MODE", False) else ""))


_install_poster_patch()


# --------------------------------------------------------------------------- #
# Reaction on the user's movie message (big animated reaction, like a double tap)
# --------------------------------------------------------------------------- #
REACT_ON = os.environ.get("RAJ_REACT", "1").strip() not in ("0", "false", "False", "no")
REACT_EMOJIS = [e.strip() for e in os.environ.get("RAJ_REACT_EMOJIS", "👍,🔥,🎉,😍,🤩,⚡️,🏆,👏").split(",") if e.strip()]
_reacted = set()
_react_warned = False
_PATCHES = {}


async def _react(message):
    """Big animated reaction (the double-tap style one). Tries a few emojis, logs once if all fail."""
    global _react_warned
    last = None
    for emoji in random.sample(REACT_EMOJIS, min(3, len(REACT_EMOJIS))) + ["👍"]:
        try:
            await message.react(emoji=emoji, big=True)
            _alog(f"{emoji} REACTION sent")
            return True
        except FloodWait as e:
            await asyncio.sleep(min(e.value, 5))
        except Exception as e:
            last = e
    _alog(f"⚠️ REACTION failed: <code>{html.escape(str(last))[:120]}</code>")
    if not _react_warned:
        _react_warned = True
        logger.warning(f"Raj panel: reaction failed ({last}). Check: reactions enabled in the group, bot not restricted.")
    return False


def _find_pmfilter():
    for name, mod in list(sys.modules.items()):
        if mod is not None and (name == "pmfilter" or name.endswith(".pmfilter")) and hasattr(mod, "auto_filter"):
            return mod
    return None


def _install_react_patch():
    if not REACT_ON or not REACT_EMOJIS:
        return
    try:
        import info as _info
        if getattr(_info, "EMOJI_MODE", False):
            return          # the bot's own EMOJI_MODE already reacts, do not double up
    except Exception:
        pass
    mod = _find_pmfilter()
    orig = getattr(mod, "auto_filter", None) if mod else None
    if orig is None:
        logger.warning("Raj panel: pmfilter module not found, reaction patch not installed")
        return
    if getattr(orig, "_raj_react", False):
        return

    async def auto_filter(client, msg, spoll=False, *a, **kw):
        try:
            if not spoll and getattr(msg, "text", None):
                t = msg.text
                key = (msg.chat.id, msg.id)
                chat = getattr(msg.chat, "type", None)
                is_group = chat is not None and "group" in str(chat).lower()
                if (is_group and REACT_ON and not getattr(sys.modules.get("info"), "EMOJI_MODE", False)
                        and key not in _reacted and not t.startswith(("/", ",", "!", "."))
                        and 2 < len(t) < 100
                        and (await get_settings(msg.chat.id)).get("raj_react", True)):
                    if len(_reacted) > 2000:
                        _reacted.clear()
                    _reacted.add(key)
                    await _react(msg)
        except Exception as e:
            logger.debug(f"Raj panel: react hook error: {e}")
        return await orig(client, msg, spoll, *a, **kw)

    auto_filter._raj_react = True
    mod.auto_filter = auto_filter
    _PATCHES["reaction"] = True
    logger.info("Raj panel: reaction patch installed")


# --------------------------------------------------------------------------- #
# /promo : posts (text / link / photo) sent after every movie file
# --------------------------------------------------------------------------- #
PROMO_COOLDOWN = _env_int("RAJ_PROMO_COOLDOWN", 60)
_promo_wait = {}      # admin id -> True while the bot waits for the post
_promo_last = {}      # user id -> last time promos were sent
_promo_cache = None   # (loaded_at, enabled, [docs])


def _promo_col():
    return db.db["raj_promos"]


def _promo_cfg_col():
    return db.db["raj_promo_cfg"]


async def _promo_load(force=False):
    global _promo_cache
    if not force and _promo_cache and time.time() - _promo_cache[0] < 30:
        return _promo_cache[1], _promo_cache[2]
    cfg = await _promo_cfg_col().find_one({"_id": "cfg"}) or {}
    enabled = cfg.get("enabled", True)
    docs = [d async for d in _promo_col().find({}).sort("created", 1)]
    _promo_cache = (time.time(), enabled, docs)
    return enabled, docs


async def _promo_screen():
    enabled, docs = await _promo_load(force=True)
    lines = [f"📣 <b>Promo posts</b>  ({'🟢 ON' if enabled else '🔴 OFF'})",
             "Movie file dene ke baad ye sab user ko bheje jaate hain.", ""]
    rows = []
    for i, d in enumerate(docs, 1):
        preview = html.escape((d.get("text") or "")[:40].replace("\n", " ")) or "(no text)"
        lines.append(f"{i}. {'🖼' if d.get('kind') == 'photo' else '📝'} {preview}")
        rows.append([Btn(f"👁 {i}", callback_data=f"rajp|v|{d['_id']}"),
                     Btn(f"🗑 Delete {i}", callback_data=f"rajp|d|{d['_id']}")])
    if not docs:
        lines.append("Abhi koi post nahi hai.")
    rows.append([Btn("➕ Naya post add karo", callback_data="rajp|a")])
    rows.append([Btn("🔴 Sab OFF karo" if enabled else "🟢 Sab ON karo", callback_data="rajp|t")])
    return "\n".join(lines), Markup(rows)


@Client.on_message(filters.private & filters.command("promo") & filters.user(ADMINS))
async def promo_cmd(client, message):
    _promo_wait.pop(message.from_user.id, None)
    text, kb = await _promo_screen()
    await message.reply_text(text, reply_markup=kb, disable_web_page_preview=True)


@Client.on_message(filters.private & filters.user(ADMINS) & ~filters.command(["promo", "cancel"]), group=-3)
async def promo_capture(client, message):
    if not _promo_wait.get(message.from_user.id):
        return
    text = message.text or message.caption
    if message.photo:
        doc = {"kind": "photo", "photo": message.photo.file_id, "text": text or ""}
    elif message.text:
        doc = {"kind": "text", "text": message.text}
    else:
        await message.reply_text("❌ Sirf text/link ya photo bhejo. Cancel ke liye /cancel")
        raise StopPropagation
    doc["_id"] = uuid.uuid4().hex[:10]
    doc["created"] = time.time()
    try:
        await _promo_col().insert_one(doc)
    except Exception as e:
        await message.reply_text(f"❌ Save nahi hua: {e}")
        raise StopPropagation
    _promo_wait.pop(message.from_user.id, None)
    t, kb = await _promo_screen()
    await message.reply_text("✅ Post save ho gaya.\n\n" + t, reply_markup=kb, disable_web_page_preview=True)
    raise StopPropagation


@Client.on_message(filters.private & filters.command("cancel") & filters.user(ADMINS), group=-3)
async def promo_cancel(client, message):
    if _promo_wait.pop(message.from_user.id, None):
        await message.reply_text("Cancel ho gaya.")
        raise StopPropagation


async def _promo_cb_impl(client, query):
    p = query.data.split("|")
    act = p[1]
    ans = None
    if act == "a":
        _promo_wait[query.from_user.id] = True
        await query.message.reply_text("➕ Ab wo text / link bhejo ya photo (caption ke saath). Cancel: /cancel")
        return await query.answer()
    if act == "v":
        d = await _promo_col().find_one({"_id": p[2]})
        if d:
            await _send_promo(client, query.from_user.id, d)
        return await query.answer("Preview bheja")
    if act == "d":
        await _promo_col().delete_one({"_id": p[2]})
        ans = "Delete ho gaya"
    elif act == "t":
        enabled, _ = await _promo_load(force=True)
        await _promo_cfg_col().update_one({"_id": "cfg"}, {"$set": {"enabled": not enabled}}, upsert=True)
        ans = "ON" if not enabled else "OFF"
    text, kb = await _promo_screen()
    try:
        await query.message.edit_text(text, reply_markup=kb, disable_web_page_preview=True)
    except MessageNotModified:
        pass
    await _safe_answer(query, ans)


async def _send_promo(client, chat_id, d):
    try:
        if d.get("kind") == "photo":
            await client.send_photo(chat_id, d["photo"], caption=d.get("text") or None)
        else:
            await client.send_message(chat_id, d.get("text") or ".")
    except FloodWait as e:
        await asyncio.sleep(e.value + 1)
    except Exception as e:
        logger.debug(f"Raj panel: promo send failed: {e}")


async def _send_all_promos(client, user_id):
    try:
        enabled, docs = await _promo_load()
        if not enabled or not docs:
            return
        for d in docs:
            await _send_promo(client, user_id, d)
            await asyncio.sleep(0.5)
    except Exception as e:
        logger.debug(f"Raj panel: promos failed: {e}")


PROTECT_FREE = os.environ.get("RAJ_PROTECT_FREE", "1").strip() not in ("0", "false", "False", "no")
_DEL_FAST = 25


def _delete_secs():
    try:
        import info as _i
        return int(getattr(_i, "DELETE_TIME", 900))
    except Exception:
        return 900


def _del_col():
    return db.db["raj_deletes"]


async def _schedule_delete(chat_id, message_id, secs=None, bot=None):
    """Remember a message to delete later. Stored in the DB, so a restart does not lose it."""
    if not message_id:
        return
    try:
        await _del_col().insert_one({"chat": chat_id, "mid": message_id, "bot": bot, "at": time.time() + (secs or _delete_secs())})
    except Exception as e:
        logger.debug(f"Raj panel: schedule delete failed: {e}")


async def _delete_due():
    if _main_client() is None:
        return
    due = [d async for d in _del_col().find({"at": {"$lte": time.time()}}).limit(60)]
    for d in due:
        try:
            bot = d.get("bot")
            cl = CLIENT if (not bot or bot == temp.ME) else _clones.get(bot)
            if cl is None:
                await _del_col().delete_one({"_id": d["_id"]})
                continue
            await cl.delete_messages(d["chat"], d["mid"])
        except FloodWait as e:
            await asyncio.sleep(min(e.value, 10))
            continue
        except Exception:
            pass    # already deleted / cannot delete: drop it from the queue anyway
        await _del_col().delete_one({"_id": d["_id"]})


def _is_results_markup(markup):
    try:
        for row in markup.inline_keyboard:
            for b in row:
                if str(getattr(b, "callback_data", "") or "").startswith(("qualities#", "sendfiles#", "file#")):
                    return True
    except Exception:
        pass
    return False


_relay_lock = None


def _fid_key(bot_id, fid):
    return f"{bot_id}:{hashlib.md5(str(fid).encode()).hexdigest()}"


async def _send_cached(orig, self, chat_id, a, kw):
    """Main bot: normal. Clone bot: cached copy -> direct try -> relay through the main bot."""
    bot = _bot_of(self)
    if bot is None or bot == temp.ME or not (isinstance(chat_id, int) and chat_id > 0):
        return await orig(self, chat_id, *a, **kw)
    fid = kw.get("file_id") or (a[0] if a else None)
    if not fid:
        return await orig(self, chat_id, *a, **kw)
    key = _fid_key(bot, fid)
    try:
        doc = await db.db["raj_clone_files"].find_one({"_id": key})
    except Exception:
        doc = None
    if doc:
        kw2, a2 = dict(kw), a
        if "file_id" in kw2:
            kw2["file_id"] = doc["fid"]
        else:
            a2 = (doc["fid"],) + tuple(a[1:])
        return await orig(self, chat_id, *a2, **kw2)
    try:
        return await orig(self, chat_id, *a, **kw)
    except FloodWait:
        raise
    except Exception as e:
        logger.info(f"Raj panel: clone {bot} cannot use the main file_id ({type(e).__name__}), relaying")
    return await _relay(orig, self, chat_id, a, fid, kw, key, bot)


async def _relay(orig, self, chat_id, a, fid, kw, key, bot):
    if _shared["relay_lock"] is None:
        _shared["relay_lock"] = asyncio.Lock()
    _relay_lock = _shared["relay_lock"]
    notice = None
    try:
        notice = await self.send_message(chat_id, "⏳ File tayyar ho rahi hai, thoda wait karo (pehli baar mein der lagti hai)...")
    except Exception:
        pass
    path = None
    try:
        if _main_client() is None:
            raise RuntimeError("main bot not ready")
        async with _relay_lock:                       # one at a time: RAM and disk are small
            try:                                      # same file was relayed while we waited? just send it
                doc = await db.db["raj_clone_files"].find_one({"_id": key})
            except Exception:
                doc = None
            if doc:
                kw2, a2 = dict(kw), a
                if "file_id" in kw2:
                    kw2["file_id"] = doc["fid"]
                else:
                    a2 = (doc["fid"],) + tuple(a[1:])
                return await orig(self, chat_id, *a2, **kw2)
            d = tempfile.mkdtemp(prefix="rajrelay_")
            path = await CLIENT.download_media(fid, file_name=d + os.sep)
            if not path or not os.path.exists(path):
                raise RuntimeError("download failed")
            if os.path.getsize(path) > _env_int("RAJ_RELAY_MAX_MB", 1900) * 1024 * 1024:
                raise RuntimeError("file too big for relay")
            args = {k: kw[k] for k in ("caption", "parse_mode", "protect_content", "reply_markup", "reply_to_message_id") if k in kw}
            mime = (mimetypes.guess_type(path)[0] or "")
            if mime.startswith("video/"):
                res = await self.send_video(chat_id, path, supports_streaming=True, **args)
                media = getattr(res, "video", None) or getattr(res, "document", None)
            elif mime.startswith("audio/"):
                res = await self.send_audio(chat_id, path, **args)
                media = getattr(res, "audio", None) or getattr(res, "document", None)
            else:
                res = await self.send_document(chat_id, path, **args)
                media = getattr(res, "document", None)
            new_fid = getattr(media, "file_id", None)
            if new_fid:
                await db.db["raj_clone_files"].update_one({"_id": key}, {"$set": {"fid": new_fid, "bot": bot, "at": time.time()}}, upsert=True)
            _alog(f"🔁 Relay done for clone <code>{bot}</code> ({os.path.getsize(path) // 1048576} MB), cached")
            return res
    except Exception as e:
        _alog(f"❌ Relay failed (clone <code>{bot}</code>): <code>{html.escape(str(e)[:100])}</code>")
        try:
            await self.send_message(chat_id, "❌ File abhi nahi bhej paaye. Thodi der baad dobara try karo.")
        except Exception:
            pass
        raise
    finally:
        if path:
            try:
                os.remove(path)
                os.rmdir(os.path.dirname(path))
            except Exception:
                pass
        if notice is not None:
            try:
                await notice.delete()
            except Exception:
                pass


def _install_promo_patch():
    orig = getattr(Client, "send_cached_media", None)
    if orig is None or getattr(orig, "_raj_promo", False):
        return

    async def send_cached_media(self, chat_id, *a, **kw):
        user_chat = isinstance(chat_id, int) and chat_id > 0
        if user_chat and (PROTECT_FREE or PROTECT_ALL):
            try:
                premium = chat_id in ADMINS or await db.has_premium_access(chat_id)
                kw["protect_content"] = not premium     # free: no forward/save, premium: can forward
                if PROTECT_ALL and chat_id not in ADMINS:
                    kw["protect_content"] = True        # owner's master switch: nobody forwards
            except Exception as e:
                logger.debug(f"Raj panel: protect check failed: {e}")
        res = await _send_cached(orig, self, chat_id, a, kw)
        try:
            # only real user chats (positive id), never log/bin channels
            if user_chat:
                _ensure_tasks(self)
                _alog(f"📤 FILE → <code>{chat_id}</code> {_file_name(res)}" + (" 🔓" if kw.get("protect_content") is False else " 🔒"))
                asyncio.create_task(_schedule_delete(chat_id, getattr(res, "id", None), bot=_bot_of(self)))
                now = time.time()
                if now - _promo_last.get(chat_id, 0) > PROMO_COOLDOWN:
                    _promo_last[chat_id] = now
                    if len(_promo_last) > 5000:
                        _promo_last.clear()
                    asyncio.create_task(_send_all_promos(self, chat_id))
        except Exception:
            pass
        return res

    send_cached_media._raj_promo = True
    Client.send_cached_media = send_cached_media

    # group search results (photo or text) + the user's search message
    for meth in ("send_photo", "send_message"):
        o = getattr(Client, meth, None)
        if o is None or getattr(o, "_raj_del", False):
            continue

        def make(o):
            async def sender(self, chat_id, *a, **kw):
                res = await o(self, chat_id, *a, **kw)
                try:
                    if isinstance(chat_id, int) and chat_id < 0 and _is_results_markup(kw.get("reply_markup")):
                        if (await get_settings(chat_id)).get("auto_delete", True):
                            asyncio.create_task(_schedule_delete(chat_id, getattr(res, "id", None), bot=_bot_of(self)))
                            asyncio.create_task(_schedule_delete(chat_id, kw.get("reply_to_message_id"), bot=_bot_of(self)))
                except Exception:
                    pass
                return res
            sender._raj_del = True
            return sender
        setattr(Client, meth, make(o))


_install_promo_patch()


# --------------------------------------------------------------------------- #
# tapped button turns green (shown for a moment), then the page opens
# --------------------------------------------------------------------------- #
def _clear_clicked():
    global _clicked
    _clicked = None


@Client.on_callback_query(filters.regex(r"^raj[gp]\|") & filters.user(ADMINS), group=-5)
async def _green_flash(client, query):
    global _clicked
    _clicked = query.data
    asyncio.get_running_loop().call_later(4, _clear_clicked)
    if not COLOR_BTNS:
        return
    try:
        kb = query.message.reply_markup
        if not kb:
            return
        rows, changed = [], False
        for row in kb.inline_keyboard:
            new = []
            for b in row:
                if getattr(b, "callback_data", None) == query.data:
                    t = b.text
                    for d in _ALLDOTS:
                        if t.startswith(d):
                            t = t[len(d):].lstrip()
                            break
                    b = _RawBtn("🟢 " + t, callback_data=b.callback_data)
                    changed = True
                new.append(b)
            rows.append(new)
        if changed:
            await query.message.edit_reply_markup(Markup(rows))
    except Exception as e:
        logger.debug(f"Raj panel: green flash failed: {e}")


# --------------------------------------------------------------------------- #
# stream / download link only for premium users (when PREMIUM_STREAM_MODE is on)
# --------------------------------------------------------------------------- #
@Client.on_callback_query(filters.regex(r"^generate_stream_link"), group=-2)
async def premium_stream_gate(client, query):
    if not PREMIUM_STREAM_MODE:
        return
    uid = query.from_user.id
    if uid in ADMINS:
        return
    try:
        if await db.has_premium_access(uid):
            return
    except Exception as e:
        logger.warning(f"Raj panel: premium check failed: {e}")
    _alog(f"🚫 STREAM blocked (free) → <code>{uid}</code>")
    try:
        await query.answer("🔒 Stream / Download sirf Premium users ke liye hai.\nPremium lene ke liye /plan dabao.", show_alert=True)
    except Exception:
        pass
    raise StopPropagation


# --------------------------------------------------------------------------- #
# forgiving time words  (1d / 1day / 1days / 1 day / 1h / 1hour / 1min / 1month ...)
# --------------------------------------------------------------------------- #
_UNIT_SECONDS = (
    (("s", "sec", "secs", "second", "seconds"), 1),
    (("m", "min", "mins", "minute", "minutes"), 60),
    (("h", "hr", "hrs", "hour", "hours"), 3600),
    (("d", "day", "days"), 86400),
    (("w", "week", "weeks"), 86400 * 7),
    (("mo", "month", "months"), 86400 * 30),
    (("y", "yr", "yrs", "year", "years"), 86400 * 365),
)


async def _tolerant_seconds(time_string):
    m_ = re.fullmatch(r"\s*(\d+)\s*([A-Za-z]+)\s*", str(time_string or ""))
    if m_:
        value, unit = int(m_.group(1)), m_.group(2).lower()
        for names, mult in _UNIT_SECONDS:
            if unit in names:
                return value * mult
    return 0


_tolerant_seconds._raj_secs = True


def _install_seconds_patch():
    try:
        import utils as _u
    except Exception:
        return
    cur = getattr(_u, "get_seconds", None)
    if cur is None or getattr(cur, "_raj_secs", False):
        return
    for name, mod in list(sys.modules.items()):
        if mod is not None and getattr(mod, "get_seconds", None) is cur:
            mod.get_seconds = _tolerant_seconds
    _u.get_seconds = _tolerant_seconds


# --------------------------------------------------------------------------- #
# Panel buttons run BEFORE everything else.
# Plugin load order is not fixed, and pmfilter.py has a catch-all button handler:
# if it loaded first, it would swallow every /raj and /promo button. An early
# group makes the order irrelevant.
# --------------------------------------------------------------------------- #
@Client.on_callback_query(filters.regex(r"^rajg\|") & filters.user(ADMINS), group=-4)
async def raj_panel_cb(client, query):
    try:
        await _raj_panel_cb_impl(client, query)
    except StopPropagation:
        raise
    except Exception as e:
        logger.exception(f"Raj panel: button error: {e}")
        try:
            await query.answer("⚠️ Error aaya, logs dekho", show_alert=True)
        except Exception:
            pass
    raise StopPropagation


@Client.on_callback_query(filters.regex(r"^rajp\|") & filters.user(ADMINS), group=-4)
async def promo_cb(client, query):
    try:
        await _promo_cb_impl(client, query)
    except StopPropagation:
        raise
    except Exception as e:
        logger.exception(f"Raj panel: promo button error: {e}")
        try:
            await query.answer("⚠️ Error aaya, logs dekho", show_alert=True)
        except Exception:
            pass
    raise StopPropagation


# --------------------------------------------------------------------------- #
# Live activity log: console + Telegram PM
# --------------------------------------------------------------------------- #
ACTIVITY_LOG = os.environ.get("RAJ_ACTIVITY_LOG", "1").strip() not in ("0", "false", "False", "no")
_alog_q = deque(maxlen=400)
_ALOG_MAX_LINES = 60


def _alog_target():
    raw = os.environ.get("RAJ_LOG_CHAT", "").strip()
    try:
        if raw:
            return int(raw)
        return int(ADMINS[0])
    except Exception:
        return None


LOG_MASK = os.environ.get("RAJ_LOG_HIDE_NAMES", "1").strip() not in ("0", "false", "False", "no")
MASK_TEXT = "astratoonix"


def _file_name(msg):
    if LOG_MASK:
        return MASK_TEXT        # movie / file names never appear in the log
    try:
        for attr in ("document", "video", "audio"):
            media = getattr(msg, attr, None)
            if media is not None and getattr(media, "file_name", None):
                return html.escape(str(media.file_name))[:70]
    except Exception:
        pass
    return ""


def _alog(text):
    """Record one event: printed in the console log now, sent to PM in the next batch."""
    if not ACTIVITY_LOG:
        return
    stamp = datetime.now(IST).strftime("%I:%M:%S %p")
    plain = re.sub(r"<[^>]+>", "", text)
    logger.info(f"ACTIVITY | {plain}")
    _alog_q.append(f"<code>{stamp}</code> {text}")


async def _flush_alog():
    if not _alog_q or _main_client() is None:
        return
    target = _alog_target()
    if target is None:
        _alog_q.clear()
        return
    lines = []
    while _alog_q and len(lines) < _ALOG_MAX_LINES:
        lines.append(_alog_q.popleft())
    extra = len(_alog_q)
    _alog_q.clear()
    text = "\n".join(lines)
    if extra:
        text += f"\n… +{extra} aur events"
    for i in range(0, len(text), 3900):
        try:
            await CLIENT.send_message(target, "📡 <b>Live log</b>\n" + text[i:i + 3900], disable_web_page_preview=True)
        except FloodWait as e:
            await asyncio.sleep(min(e.value, 10))
        except Exception as e:
            logger.debug(f"Raj panel: log send failed: {e}")
            break


class _ErrToAlog(logging.Handler):
    """Errors from the whole bot also land in the live log."""
    def emit(self, record):
        try:
            if record.levelno >= logging.ERROR and not record.name.startswith("pyrogram"):
                msg = html.escape(record.getMessage())[:300]
                key = (record.name, msg)
                if key == getattr(self, "_last", None) and time.time() - getattr(self, "_last_t", 0) < 2:
                    return      # same record reached us through two loggers
                self._last, self._last_t = key, time.time()
                _alog(f"❌ ERROR <i>{html.escape(record.name)}</i>: {msg}")
        except Exception:
            pass


def _install_log_handler():
    root = logging.getLogger()
    if not any(isinstance(h, _ErrToAlog) for h in root.handlers):
        h = _ErrToAlog()
        h.setLevel(logging.ERROR)
        root.addHandler(h)
        for name in ("plugins", "database"):     # these loggers do not pass records up
            logging.getLogger(name).addHandler(h)


_install_log_handler()


def _install_activity_patch():
    mod = _find_pmfilter()
    orig = getattr(mod, "auto_filter", None) if mod else None
    if orig is None or getattr(orig, "_raj_act", False):
        return

    async def auto_filter(client, msg, spoll=False, *a, **kw):
        try:
            if not spoll and getattr(msg, "text", None) and msg.from_user:
                chat = msg.chat
                where = (f"grp <b>{html.escape((chat.title or '')[:30])}</b>" if chat.id < 0 else "PM")
                _alog(f"🔎 SEARCH {where} | {html.escape(msg.from_user.first_name or '')[:20]} "
                      f"(<code>{msg.from_user.id}</code>): <code>{MASK_TEXT if LOG_MASK else html.escape(msg.text[:60])}</code>")
        except Exception:
            pass
        return await orig(client, msg, spoll, *a, **kw)

    auto_filter._raj_act = True
    mod.auto_filter = auto_filter
    _PATCHES["search log"] = True


@Client.on_message(filters.private & filters.incoming & filters.command(["start", "plan", "myplan", "redeem", "request"]), group=-6)
async def _log_pm_commands(client, message):
    _ensure_tasks(client)
    u = message.from_user
    if u and u.id not in ADMINS:
        parts = (message.text or "").split(maxsplit=1)
        cmd = parts[0][:30]
        if len(parts) > 1:
            kind = parts[1].split("_", 1)[0][:12]       # file / allfiles / notcopy ... only the type, never the ids
            cmd += f" {kind}_…"
        _alog(f"▶️ PM cmd | {html.escape(u.first_name or '')[:20]} (<code>{u.id}</code>): <code>{html.escape(cmd)}</code>")


# --------------------------------------------------------------------------- #
# Clone bots  (/dev form  ->  runs inside this same server)
# --------------------------------------------------------------------------- #
# A clone is another bot token started as an extra client in this process. It
# answers searches in the owner's group with the shared movie database. File
# delivery stays with the MAIN bot (links point to it), because a Telegram
# file_id only works for the bot that received it. Owners of clones do NOT get
# admin rights: only the ADMINS of the main bot do.
CLONE_LIMIT = _env_int("RAJ_CLONE_LIMIT", 3)
CLONE_PER_USER = _env_int("RAJ_CLONE_PER_USER", 1)
CLONE_OPEN = os.environ.get("RAJ_CLONE_OPEN", "1").strip() not in ("0", "false", "False", "no")
TOKEN_RE = re.compile(r"^\d{6,12}:[A-Za-z0-9_-]{30,50}$")
import builtins as _bi
_shared = getattr(_bi, "_raj_shared", None)
if _shared is None:      # the plugin can be imported twice (bot.py + Pyrogram): share clone state
    _shared = _bi._raj_shared = {"clones": {}, "booted": False, "relay_lock": None}
_clones = _shared["clones"]   # bot id -> running Client
_dev_state = {}      # user id -> {"step", "token", "link", "t"}


def _clone_col():
    return db.db["raj_clones"]


def _is_main(client):
    me = getattr(client, "me", None)
    return me is None or temp.ME is None or me.id == temp.ME


def _bot_of(client):
    me = getattr(client, "me", None)
    return getattr(me, "id", None)


_ctx_bot = contextvars.ContextVar("raj_bot_info", default=None)


class _CtxAttr:
    """temp.U_NAME / B_NAME / B_LINK: inside a clone's tasks they are the clone's own, elsewhere the main bot's."""
    def __init__(self, name, base):
        self.name, self.base = name, base

    def __get__(self, obj, owner=None):
        info = _ctx_bot.get()
        return info.get(self.name, self.base) if info else self.base


def _install_temp_ctx():
    for name in ("U_NAME", "B_NAME", "B_LINK"):
        cur = temp.__dict__.get(name)
        if not isinstance(cur, _CtxAttr):
            setattr(temp, name, _CtxAttr(name, cur))


async def _start_in_ctx(c, info):
    _ctx_bot.set(info)
    await c.start()


def _new_client(token):
    import info as _i
    return Client(name=f"rajclone_{token.split(':')[0]}", api_id=_i.API_ID, api_hash=_i.API_HASH,
                  bot_token=token, in_memory=True, plugins={"root": "plugins"},
                  workers=int(getattr(_i, "WORKERS", 4) or 4), sleep_threshold=int(getattr(_i, "SLEEP_THRESHOLD", 60) or 60))


async def _clone_run(token):
    """Start one clone; returns (client, me). Raises on a bad token."""
    _install_temp_ctx()
    c = _new_client(token)
    info = {}
    task = asyncio.create_task(_start_in_ctx(c, info))      # its worker tasks inherit "I am the clone"
    await asyncio.wait_for(task, 45)
    me = c.me if getattr(c, "me", None) else await c.get_me()
    info.update(U_NAME=me.username, B_NAME=getattr(me, "first_name", None) or me.username, B_LINK=getattr(me, "mention", None) or f"@{me.username}")
    _clones[me.id] = c
    return c, me


async def _clone_halt(bot_id):
    c = _clones.pop(bot_id, None)
    if c is not None:
        try:
            await c.stop()
        except Exception as e:
            logger.debug(f"Raj panel: clone stop: {e}")


async def _clones_boot():
    try:
        async for d in _clone_col().find({"active": True}):
            if d["_id"] in _clones:
                continue
            try:
                await _clone_run(d["token"])
                logger.info(f"Raj panel: clone @{d.get('username')} started")
            except Exception as e:
                await _clone_col().update_one({"_id": d["_id"]}, {"$set": {"error": str(e)[:120]}})
                _alog(f"⚠️ Clone @{html.escape(str(d.get('username')))} start failed: <code>{html.escape(str(e)[:100])}</code>")
    except Exception as e:
        logger.warning(f"Raj panel: clone boot failed: {e}")


def _clones_boot_once():
    if not _shared["booted"]:
        _shared["booted"] = True
        asyncio.get_running_loop().create_task(_clones_boot())


async def _render_clones():
    docs = [d async for d in _clone_col().find({}).sort("at", 1)]
    running = len(_clones)
    lines = [f"🧬 <b>Clone bots</b>  (chal rahe: {running}/{CLONE_LIMIT})",
             f"/dev form: {'🟢 khula' if CLONE_OPEN else '🔴 band'}", ""]
    rows = []
    for i, d in enumerate(docs, 1):
        on = d["_id"] in _clones
        exp = d.get("expires")
        left = (f"\n   ⏳ {max(0, int((exp - time.time()) / 86400))} din baaki" if exp else "\n   ♾ bina expiry")
        lines.append(f"{i}. {'🟢' if on else '🔴'} @{html.escape(str(d.get('username')))} — owner <code>{d.get('owner')}</code>" + left
                     + (f"\n   🔗 {html.escape(str(d.get('link') or ''))}" if d.get("link") else "")
                     + (f"\n   ⚠️ {html.escape(str(d.get('error')))}" if d.get("error") and not on else ""))
        rows.append([
            Btn(f"⛔ Disconnect {i}" if on else f"🔌 Connect {i}", callback_data=f"rajg|{'cd' if on else 'cc'}|{d['_id']}"),
            Btn(f"➕30d {i}", callback_data=f"rajg|ce|{d['_id']}"),
            Btn(f"🗑 Remove {i}", callback_data=f"rajg|cr|{d['_id']}"),
        ])
    if not docs:
        lines.append("Abhi koi clone nahi hai. Log /dev se connect karte hain.")
    rows.append([Btn("🔄 Refresh", callback_data="rajg|cn"), Btn("⬅️ Panel", callback_data="rajg|p|0")])
    return "\n".join(lines), Markup(rows)


async def _tell(user_id, text):
    try:
        if CLIENT is not None:
            await CLIENT.send_message(user_id, text)
    except Exception:
        pass


async def _clone_action(act, bot_id):
    d = await _clone_col().find_one({"_id": bot_id})
    if not d:
        return "Nahi mila"
    if act == "cd":
        await _clone_halt(bot_id)
        await _clone_col().update_one({"_id": bot_id}, {"$set": {"active": False}})
        await _tell(d["owner"], f"🔌 Tumhara bot @{d.get('username')} disconnect kar diya gaya hai.")
        _alog(f"🔌 Clone @{html.escape(str(d.get('username')))} disconnected")
        return "Disconnect ho gaya"
    if act == "ce":
        base = max(time.time(), d.get("expires") or time.time())
        await _clone_col().update_one({"_id": bot_id}, {"$set": {"expires": base + 30 * 86400, "reminded": False}})
        await _tell(d["owner"], f"🎁 Tumhare bot @{d.get('username')} ko 30 din aur mile.")
        return "+30 din"
    if act == "cc":
        if d.get("expires") and d["expires"] <= time.time():
            return "Plan khatam hai, pehle ➕30d dabao"
        if len(_clones) >= CLONE_LIMIT:
            return f"Limit {CLONE_LIMIT} bhar gayi"
        try:
            await _clone_run(d["token"])
        except Exception as e:
            await _clone_col().update_one({"_id": bot_id}, {"$set": {"error": str(e)[:120]}})
            return "Connect nahi hua (token?)"
        await _clone_col().update_one({"_id": bot_id}, {"$set": {"active": True, "error": ""}})
        await _tell(d["owner"], f"✅ Tumhara bot @{d.get('username')} wapas connect ho gaya.")
        _alog(f"🔗 Clone @{html.escape(str(d.get('username')))} connected")
        return "Connect ho gaya"
    await _clone_halt(bot_id)
    await _clone_col().delete_one({"_id": bot_id})      # token is erased with the record
    await _tell(d["owner"], f"🗑 Tumhara bot @{d.get('username')} hata diya gaya hai.")
    _alog(f"🗑 Clone @{html.escape(str(d.get('username')))} removed")
    return "Remove ho gaya"


# ---- the /dev form (main bot only) ----
async def _get_cfg(key, default=""):
    try:
        doc = await db.db["raj_cfg"].find_one({"_id": key})
        if doc and doc.get("raw"):
            return doc["raw"]
    except Exception:
        pass
    return default


async def _dev_plan_screen(uid, renewing=False):
    plans = await _get_plans()
    lines = ["🧬 <b>Apna bot connect karo</b>" if not renewing else "🔁 <b>Plan renew karo</b>",
             "Kitne din ke liye chahiye? Plan chuno 👇", ""]
    rows, row = [], []
    for d, price in plans:
        lines.append(f"⭐ {_days_label(d)} — <b>₹{price}</b>")
        row.append(Btn(f"{d} din ₹{price}", callback_data=f"rajd|p|{d}"))
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    rows.append([Btn("❌ Cancel", callback_data="rajd|no")])
    return "\n".join(lines), Markup(rows)


@Client.on_message(filters.private & filters.command("dev"))
async def dev_cmd(client, message):
    if not _is_main(client) or not message.from_user:
        return
    uid = message.from_user.id
    if not CLONE_OPEN and uid not in ADMINS:
        return await message.reply_text("🔒 Abhi naye bot connect karna band hai.")
    mine = [d async for d in _clone_col().find({"owner": uid})]
    renewing = bool(mine)
    if renewing and len(mine) >= CLONE_PER_USER and uid not in ADMINS:
        d = mine[0]
        left = ""
        if d.get("expires"):
            left = f"\n⏳ {max(0, int((d['expires'] - time.time()) / 86400))} din baaki"
        await message.reply_text(f"ℹ️ Tumhara bot @{d.get('username')}: "
                                 f"{'🟢 chal raha hai' if d['_id'] in _clones else '🔴 band hai'}.{left}\n\nRenew karna hai?")
    elif len(_clones) >= CLONE_LIMIT and uid not in ADMINS:
        return await message.reply_text("⚠️ Abhi saari slots bhar gayi hain. Baad mein try karo.")
    _dev_state[uid] = {"step": "plan", "t": time.time(), "renew": renewing and len(mine) >= CLONE_PER_USER}
    text, kb = await _dev_plan_screen(uid, _dev_state[uid]["renew"])
    await message.reply_text(text, reply_markup=kb)


def _in_dev(_, __, m):
    st = _dev_state.get(getattr(getattr(m, "from_user", None), "id", None))
    return bool(st) and time.time() - st["t"] < 1800


@Client.on_message(filters.private & (filters.text | filters.photo) & filters.create(_in_dev), group=-7)
async def dev_capture(client, message):
    if not _is_main(client):
        return
    uid = message.from_user.id
    st = _dev_state[uid]
    text = (message.text or "").strip()
    if text.lower().startswith("/cancel"):
        _dev_state.pop(uid, None)
        await message.reply_text("Cancel ho gaya.")
        raise StopPropagation
    if text.startswith("/"):
        await message.reply_text("Form chal raha hai. Jawab bhejo ya /cancel.")
        raise StopPropagation
    step = st["step"]
    if step == "plan":
        await message.reply_text("👆 Upar se plan ke button dabao (ya /cancel).")
        raise StopPropagation
    if step == "token":
        try:
            await message.delete()          # do not leave the token in the chat
        except Exception:
            pass
        if not TOKEN_RE.match(text):
            await client.send_message(uid, "❌ Ye token jaisa nahi lag raha. @BotFather wala poora token bhejo.")
            raise StopPropagation
        st.update(step="link", token=text, t=time.time())
        await client.send_message(uid, "✅ Token mil gaya.\n\n<b>Step 2/3:</b> Apne movie/content group ka link bhejo "
                                       "(jaise <code>https://t.me/mygroup</code> ya <code>@mygroup</code>).")
        raise StopPropagation
    if step == "link":
        if not re.search(r"(t\.me/|telegram\.me/|^@)[A-Za-z0-9_+/-]{4,}", text):
            await message.reply_text("❌ Link sahi nahi hai. https://t.me/... ya @naam bhejo.")
            raise StopPropagation
        st.update(step="pay", link=text[:120], t=time.time())
        pay = await _get_cfg("pay", os.environ.get("RAJ_PAY_INFO", "")) or f"Payment details ke liye @{OWNER_USERNAME} se baat karo."
        await message.reply_text(
            f"💳 <b>Step 3/3: Payment</b>\n\nPlan: <b>{_days_label(st['days'])} — ₹{st['price']}</b>\n\n{html.escape(pay)}\n\n"
            "Payment karke uska <b>screenshot (photo)</b> yahan bhejo.", disable_web_page_preview=True)
        raise StopPropagation
    if step == "pay":
        if not message.photo:
            await message.reply_text("📸 Payment ka screenshot photo ki tarah bhejo (ya /cancel).")
            raise StopPropagation
        rid = uuid.uuid4().hex[:8]
        doc = {"_id": rid, "owner": uid, "name": (message.from_user.first_name or "")[:30], "token": st["token"],
               "link": st["link"], "days": st["days"], "price": st["price"], "renew": st.get("renew", False),
               "photo": message.photo.file_id, "at": time.time()}
        await db.db["raj_clone_req"].insert_one(doc)
        _dev_state.pop(uid, None)
        await message.reply_text("✅ Request bhej di gayi hai.\nOwner payment dekhke approve karega, phir tumhe message aayega. 🙏")
        caption = (f"🧬 <b>Clone request</b>\n👤 {html.escape(doc['name'])} (<code>{uid}</code>)\n"
                   f"⭐ {_days_label(doc['days'])} — ₹{doc['price']}{' (renew)' if doc['renew'] else ''}\n🔗 {html.escape(doc['link'])}")
        kb = Markup([[Btn("✅ Approve", callback_data=f"rajd|ap|{rid}"), Btn("❌ Reject", callback_data=f"rajd|rj|{rid}")]])
        for a in ADMINS:
            try:
                await client.send_photo(a, doc["photo"], caption=caption, reply_markup=kb)
            except Exception as e:
                logger.debug(f"Raj panel: could not notify admin {a}: {e}")
        _alog(f"🧬 Clone request <code>{uid}</code> {doc['days']}d ₹{doc['price']}")
        raise StopPropagation


async def _approve_request(client, rid):
    req = await db.db["raj_clone_req"].find_one({"_id": rid})
    if not req:
        return "Ye request pehle hi ho chuki hai"
    days = req["days"]
    old = await _clone_col().find_one({"owner": req["owner"]})
    if req.get("renew") and old:
        bot_id = old["_id"]
        base = max(time.time(), old.get("expires") or 0)
        await _clone_col().update_one({"_id": bot_id}, {"$set": {"expires": base + days * 86400, "reminded": False, "active": True, "error": ""}})
        if bot_id not in _clones:
            try:
                await _clone_run(old["token"])
            except Exception as e:
                return f"Renew hua par bot start nahi hua: {str(e)[:80]}"
        await _tell(req["owner"], f"✅ Plan renew ho gaya: +{_days_label(days)}. Shukriya! 🙏")
    else:
        if len(_clones) >= CLONE_LIMIT:
            return f"Slots full ({CLONE_LIMIT}). Pehle kisi clone ko hatao."
        try:
            bot_id = int(req["token"].split(":")[0])
            if bot_id == temp.ME or bot_id in _clones:
                return "Ye bot pehle se connected hai"
            _, me = await _clone_run(req["token"])
        except Exception as e:
            await _tell(req["owner"], "❌ Tumhara token kaam nahi kar raha. /dev se dobara try karo.")
            return f"Token fail: {str(e)[:80]}"
        await _clone_col().update_one(
            {"_id": me.id},
            {"$set": {"token": req["token"], "username": me.username, "owner": req["owner"], "link": req["link"],
                      "active": True, "error": "", "at": time.time(), "expires": time.time() + days * 86400,
                      "reminded": False}}, upsert=True)
        await _tell(req["owner"], f"✅ <b>@{me.username}</b> connect ho gaya! ({_days_label(days)})\n\n"
                                  "Ab apne group mein bot ko <b>Admin</b> banao aur search karke dekho.\n"
                                  "📥 File main bot se milegi.")
    await db.db["raj_clone_req"].delete_one({"_id": rid})
    _alog(f"💰 Clone approved <code>{req['owner']}</code> {days}d ₹{req['price']}")
    return "✅ Approve ho gaya"


@Client.on_callback_query(filters.regex(r"^rajd\|"), group=-4)
async def dev_cb(client, query):
    if not _is_main(client):
        return
    uid = query.from_user.id
    parts = query.data.split("|")
    act = parts[1]
    # --- admin buttons on a request ---
    if act in ("ap", "rj"):
        if uid not in ADMINS:
            await query.answer("Sirf owner ke liye", show_alert=True)
            raise StopPropagation
        if act == "ap":
            result = await _approve_request(client, parts[2])
        else:
            req = await db.db["raj_clone_req"].find_one({"_id": parts[2]})
            result = "❌ Reject ho gaya"
            if req:
                await db.db["raj_clone_req"].delete_one({"_id": parts[2]})      # token is erased too
                await _tell(req["owner"], "❌ Tumhari request reject ho gayi. Payment galat ho to owner se baat karo.")
        try:
            await query.message.edit_caption((query.message.caption or "") + f"\n\n<b>{result}</b>")
        except Exception:
            pass
        await query.answer(result, show_alert=True)
        raise StopPropagation
    # --- buyer buttons ---
    st = _dev_state.get(uid)
    if act == "no":
        _dev_state.pop(uid, None)
        await query.message.edit_text("Cancel ho gaya.")
        await query.answer()
        raise StopPropagation
    if act == "p" and st and st.get("step") == "plan":
        days = int(parts[2])
        plans = dict(await _get_plans())
        if days not in plans:
            await query.answer("Plan nahi mila", show_alert=True)
            raise StopPropagation
        st.update(days=days, price=plans[days], t=time.time())
        await query.answer()
        if st.get("renew"):
            st["step"] = "pay"
            pay = await _get_cfg("pay", os.environ.get("RAJ_PAY_INFO", "")) or f"Payment details ke liye @{OWNER_USERNAME} se baat karo."
            await query.message.edit_text(
                f"💳 <b>Renew payment</b>\n\nPlan: <b>{_days_label(days)} — ₹{plans[days]}</b>\n\n{html.escape(pay)}\n\n"
                "Payment karke <b>screenshot (photo)</b> yahan bhejo.")
        else:
            st["step"] = "token"
            await query.message.edit_text(
                f"✅ Plan: <b>{_days_label(days)} — ₹{plans[days]}</b>\n\n<b>Step 1/3:</b> @BotFather se apne bot ka <b>Token</b> bhejo "
                "(jaise <code>123456789:AAH...</code>).\n🔐 Tumhara message turant delete ho jayega.\n\nCancel: /cancel")
        raise StopPropagation
    await query.answer("Form expire ho gaya, /dev dobara bhejo.", show_alert=True)
    raise StopPropagation



# --------------------------------------------------------------------------- #
# Premium plan list (shown by clone bots before search) + master "protect all"
# --------------------------------------------------------------------------- #
PROTECT_ALL = os.environ.get("RAJ_PROTECT_ALL", "0").strip() in ("1", "true", "True", "yes")
DEFAULT_PLANS = "3:5,5:10,10:12,15:20,30:35,60:65,90:90"


def _parse_plans(raw):
    plans = []
    for part in str(raw).split(","):
        d, _, pr = part.strip().partition(":")
        if d.strip().isdigit() and pr.strip().isdigit() and int(d) > 0:
            plans.append((int(d), int(pr)))
    return sorted(set(plans))


async def _get_plans():
    try:
        doc = await db.db["raj_cfg"].find_one({"_id": "plans"})
        if doc and _parse_plans(doc.get("raw", "")):
            return _parse_plans(doc["raw"])
    except Exception:
        pass
    return _parse_plans(os.environ.get("RAJ_PLANS", DEFAULT_PLANS)) or _parse_plans(DEFAULT_PLANS)


def _days_label(d):
    if d % 30 == 0:
        return f"{d // 30} mahine ({d} din)"
    return f"{d} din"


@Client.on_message(filters.private & filters.command("setplans") & filters.user(ADMINS))
async def setplans_cmd(client, message):
    if not _is_main(client):
        return
    arg = message.text.split(maxsplit=1)[1] if len(message.command) > 1 else ""
    if not arg:
        plans = await _get_plans()
        return await message.reply_text(
            "📋 <b>Abhi ke plans:</b>\n" + "\n".join(f"• {_days_label(d)} — ₹{p}" for d, p in plans) +
            "\n\nBadalne ke liye:\n<code>/setplans 3:5,5:10,10:12,15:20,30:35,60:65,90:90</code>\n(din:price, comma se)")
    plans = _parse_plans(arg)
    if not plans:
        return await message.reply_text("❌ Format galat hai. Aise likho: <code>/setplans 3:5,15:20,30:35</code>")
    await db.db["raj_cfg"].update_one({"_id": "plans"}, {"$set": {"raw": ",".join(f"{d}:{p}" for d, p in plans)}}, upsert=True)
    await message.reply_text("✅ Plans save ho gaye:\n" + "\n".join(f"• {_days_label(d)} — ₹{p}" for d, p in plans))


async def _clone_expiry_tick():
    now = time.time()
    async for d in _clone_col().find({"active": True}):
        exp = d.get("expires")
        if not exp:
            continue
        if exp <= now:
            await _clone_halt(d["_id"])
            await _clone_col().update_one({"_id": d["_id"]}, {"$set": {"active": False, "error": "plan khatam"}})
            await _tell(d["owner"], f"⌛ Tumhare bot @{d.get('username')} ka plan khatam ho gaya, bot band kar diya gaya.\n"
                                    "Wapas chalane ke liye /dev bhejo aur renew karo.")
            _alog(f"⌛ Clone @{html.escape(str(d.get('username')))} expired")
        elif exp - now <= 86400 and not d.get("reminded"):
            await _clone_col().update_one({"_id": d["_id"]}, {"$set": {"reminded": True}})
            await _tell(d["owner"], f"⏰ Tumhare bot @{d.get('username')} ka plan kal khatam ho raha hai. Renew ke liye /dev bhejo.")


@Client.on_message(filters.private & filters.command("setpay") & filters.user(ADMINS))
async def setpay_cmd(client, message):
    if not _is_main(client):
        return
    arg = message.text.split(maxsplit=1)[1].strip() if len(message.command) > 1 else ""
    if not arg:
        cur = await _get_cfg("pay", os.environ.get("RAJ_PAY_INFO", ""))
        return await message.reply_text("💳 Abhi ka payment text:\n" + (html.escape(cur) or "(khali)") +
                                        "\n\nBadalne ke liye: <code>/setpay UPI: raj@upi (Raj Dev)</code>")
    await db.db["raj_cfg"].update_one({"_id": "pay"}, {"$set": {"raw": arg[:500]}}, upsert=True)
    await message.reply_text("✅ Payment text save ho gaya.")


# start watching for the main bot at import time (so clones, live log and delete queue start without any user action)
try:
    asyncio.get_running_loop().create_task(_boot_watch())
except RuntimeError:
    try:
        asyncio.get_event_loop().create_task(_boot_watch())
    except Exception:
        pass
