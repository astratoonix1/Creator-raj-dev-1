# ==================================================================
#  Raj Dev  |  Telegram: @raj_dev_01  |  GitHub: rajdev9101
#  Updates: t.me/raj_update_channel  |  Support: t.me/raj_support_group
# ==================================================================
#
#  RAJ GROUP CONTROL PANEL
#  -----------------------
#  Owner (ADMINS) sees EVERY group the bot works in, with its link, and can
#  switch the bot ON / OFF for each group.
#
#    * /raj           (in bot PM)      -> panel: all groups, tap to toggle,
#                                         tap 🔗 for group link + details
#    * /raj on|off    (inside a group) -> switch that group directly
#    * /raj status    (inside a group) -> show state of that group
#
#  ON  : bot works normally in the group.
#  OFF : bot stays in the group but stays completely silent
#        (no search, no commands, no button clicks) for everyone
#        except the owners listed in ADMINS.
#
#  Every group where the bot receives a message is saved automatically,
#  so it shows up in /raj without any extra work.
#
#  Optional env variable:
#    NEW_GROUP_DEFAULT = on | off     (default: on)
#    -> state of groups you never touched. Set it to "off" if you want
#       every NEW group to stay OFF until you turn it ON from /raj.
#
#  NOTE: this file name starts with a capital letter on purpose. Pyrogram
#  loads plugins alphabetically and this file must load BEFORE pmfilter.py.

import os
import math
import html
import asyncio
import logging

from pyrogram import Client, filters, enums, StopPropagation
from pyrogram.errors import MessageNotModified
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from info import ADMINS
from database.users_chats_db import db

logger = logging.getLogger(__name__)

PAGE_SIZE = 8
NEW_GROUP_ON = os.environ.get("NEW_GROUP_DEFAULT", "on").strip().lower() not in ("off", "false", "0", "no")

STATE = {}      # chat_id -> True / False   (only groups switched explicitly)
KNOWN = set()   # chat ids already saved in the database
_loaded = False


# --------------------------------------------------------------------------- #
# state helpers
# --------------------------------------------------------------------------- #
async def _load():
    """Read saved groups and their ON/OFF states from the database once."""
    global _loaded
    if _loaded:
        return
    try:
        cursor = await db.get_all_chats()
        async for doc in cursor:
            KNOWN.add(int(doc["id"]))
            if "raj_on" in doc:
                STATE[int(doc["id"])] = bool(doc["raj_on"])
        _loaded = True
    except Exception as e:
        logger.error(f"Raj panel: could not load group states: {e}")


def is_on(chat_id: int) -> bool:
    return STATE.get(int(chat_id), NEW_GROUP_ON)


async def _set(chat_id: int, value: bool, title: str = "") -> None:
    chat_id = int(chat_id)
    STATE[chat_id] = value
    res = await db.grp.update_one({"id": chat_id}, {"$set": {"raj_on": value}})
    if res.matched_count == 0:  # group was not saved in the database yet
        await db.add_chat(chat_id, title or str(chat_id))
        KNOWN.add(chat_id)
        await db.grp.update_one({"id": chat_id}, {"$set": {"raj_on": value}})


# --------------------------------------------------------------------------- #
# gates: silence the bot in OFF groups (run before every other plugin)
# --------------------------------------------------------------------------- #
@Client.on_message(filters.group & filters.incoming & ~filters.service, group=-1)
async def raj_message_gate(client, message):
    await _load()
    cid = message.chat.id

    # auto-save every group the bot sees, so it appears in /raj
    if _loaded and cid not in KNOWN:
        KNOWN.add(cid)
        try:
            await db.add_chat(cid, message.chat.title or str(cid))
        except Exception as e:
            logger.error(f"Raj panel: could not save group {cid}: {e}")

    if is_on(cid):
        return
    if message.from_user and message.from_user.id in ADMINS:
        return  # owners can still use the bot
    raise StopPropagation


@Client.on_callback_query(group=-1)
async def raj_callback_gate(client, query):
    msg = query.message
    if not msg or msg.chat.type not in (enums.ChatType.GROUP, enums.ChatType.SUPERGROUP):
        return
    await _load()
    if is_on(msg.chat.id) or query.from_user.id in ADMINS:
        return
    try:
        await query.answer("🚫 Bot is OFF in this group.", show_alert=True)
    except Exception:
        pass
    raise StopPropagation


# --------------------------------------------------------------------------- #
# group info + link
# --------------------------------------------------------------------------- #
async def _group_info(client, chat_id: int):
    """Return (link, members) for a group. link is None if it cannot be found."""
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
        if not link:                            # private group -> make ONE extra invite link
            created = await client.create_chat_invite_link(chat_id, name="Raj Panel")
            link = created.invite_link
        if link and link != doc.get("raj_link"):
            await db.grp.update_one({"id": chat_id}, {"$set": {"raj_link": link}})
    except Exception as e:
        logger.warning(f"Raj panel: could not read group {chat_id}: {e}")
    return link, members


# --------------------------------------------------------------------------- #
# panel (private chat)
# --------------------------------------------------------------------------- #
async def _all_groups():
    cursor = await db.get_all_chats()
    groups = []
    async for doc in cursor:
        groups.append({"id": int(doc["id"]), "title": doc.get("title") or str(doc["id"])})
    groups.sort(key=lambda g: g["title"].casefold())
    return groups


async def _render(page: int):
    groups = await _all_groups()
    total = len(groups)
    on_count = sum(1 for g in groups if is_on(g["id"]))
    pages = max(1, math.ceil(total / PAGE_SIZE))
    page = min(max(page, 0), pages - 1)
    chunk = groups[page * PAGE_SIZE:(page + 1) * PAGE_SIZE]

    text = (
        "<b>⚙️ Raj Group Control</b>\n\n"
        f"👥 Total groups : <code>{total}</code>\n"
        f"🟢 ON : <code>{on_count}</code>    🔴 OFF : <code>{total - on_count}</code>\n"
        f"🆕 New groups default : <b>{'ON' if NEW_GROUP_ON else 'OFF'}</b>\n\n"
        "👇 Group ke naam pe tap = ON/OFF\n"
        "🔗 pe tap = group ka link aur details\n"
        f"📄 Page {page + 1}/{pages}"
    )
    if not total:
        text += "\n\n<i>Abhi koi group nahi mila. Jab kisi group mein bot ko pehla message milega, wo yahan aa jayega.</i>"

    rows = []
    for g in chunk:
        icon = "🟢" if is_on(g["id"]) else "🔴"
        rows.append([
            InlineKeyboardButton(f"{icon} {g['title'][:26]}", callback_data=f"rajg|t|{g['id']}|{page}"),
            InlineKeyboardButton("🔗", callback_data=f"rajg|i|{g['id']}|{page}"),
        ])

    if chunk:
        rows.append([InlineKeyboardButton("📋 Is page ke saare links", callback_data=f"rajg|l|{page}")])
    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton("◀️ Prev", callback_data=f"rajg|p|{page - 1}"))
    nav.append(InlineKeyboardButton("🔄 Refresh", callback_data=f"rajg|p|{page}"))
    if page < pages - 1:
        nav.append(InlineKeyboardButton("Next ▶️", callback_data=f"rajg|p|{page + 1}"))
    rows.append(nav)
    rows.append([InlineKeyboardButton("❌ Close", callback_data="close_data")])
    return text, InlineKeyboardMarkup(rows)


async def _render_detail(client, chat_id: int, page: int):
    groups = {g["id"]: g for g in await _all_groups()}
    title = groups.get(chat_id, {}).get("title", str(chat_id))
    link, members = await _group_info(client, chat_id)
    on = is_on(chat_id)
    text = (
        f"<b>{'🟢' if on else '🔴'} {html.escape(title)}</b>\n\n"
        f"🆔 ID : <code>{chat_id}</code>\n"
        f"👥 Members : <code>{members if members is not None else 'N/A'}</code>\n"
        f"⚙️ Bot : <b>{'ON' if on else 'OFF'}</b>\n"
        f"🔗 Link : {html.escape(link) if link else '<i>nahi mila (bot admin nahi ya group se hata diya gaya)</i>'}"
    )
    rows = []
    if link:
        rows.append([InlineKeyboardButton("🔗 Group kholo", url=link)])
    rows.append([InlineKeyboardButton("🔴 OFF karo" if on else "🟢 ON karo", callback_data=f"rajg|d|{chat_id}|{page}")])
    rows.append([InlineKeyboardButton("⬅️ Back", callback_data=f"rajg|p|{page}")])
    return text, InlineKeyboardMarkup(rows)


async def _render_links(client, page: int):
    groups = await _all_groups()
    pages = max(1, math.ceil(len(groups) / PAGE_SIZE))
    page = min(max(page, 0), pages - 1)
    chunk = groups[page * PAGE_SIZE:(page + 1) * PAGE_SIZE]
    infos = await asyncio.gather(*[_group_info(client, g["id"]) for g in chunk])
    lines = [f"<b>📋 Group links  (page {page + 1}/{pages})</b>\n"]
    for g, (link, members) in zip(chunk, infos):
        icon = "🟢" if is_on(g["id"]) else "🔴"
        lines.append(
            f"{icon} <b>{html.escape(g['title'])}</b>\n"
            f"🆔 <code>{g['id']}</code>  👥 {members if members is not None else 'N/A'}\n"
            f"🔗 {html.escape(link) if link else '<i>link nahi mila</i>'}\n"
        )
    markup = InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Back", callback_data=f"rajg|p|{page}")]])
    return "\n".join(lines), markup


@Client.on_message(filters.private & filters.command("raj") & filters.user(ADMINS))
async def raj_panel(client, message):
    await _load()
    text, markup = await _render(0)
    await message.reply_text(text, reply_markup=markup, disable_web_page_preview=True)


@Client.on_callback_query(filters.regex(r"^rajg\|") & filters.user(ADMINS))
async def raj_panel_cb(client, query):
    await _load()
    parts = query.data.split("|")
    action = parts[1]
    if action == "t":                          # toggle from the list
        chat_id, page = int(parts[2]), int(parts[3])
        new_value = not is_on(chat_id)
        await _set(chat_id, new_value)
        await query.answer("🟢 ON kar diya" if new_value else "🔴 OFF kar diya")
        text, markup = await _render(page)
    elif action == "d":                        # toggle from the detail card
        chat_id, page = int(parts[2]), int(parts[3])
        new_value = not is_on(chat_id)
        await _set(chat_id, new_value)
        await query.answer("🟢 ON kar diya" if new_value else "🔴 OFF kar diya")
        text, markup = await _render_detail(client, chat_id, page)
    elif action == "i":                        # open detail card
        await query.answer()
        text, markup = await _render_detail(client, int(parts[2]), int(parts[3]))
    elif action == "l":                        # links of the whole page
        await query.answer("Links la raha hoon...")
        text, markup = await _render_links(client, int(parts[2]))
    else:                                      # change page / refresh
        await query.answer()
        text, markup = await _render(int(parts[2]))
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
    arg = message.command[1].lower() if len(message.command) > 1 else "status"
    chat_id = message.chat.id
    if arg in ("on", "off"):
        await _set(chat_id, arg == "on", message.chat.title)
        await message.reply_text("🟢 <b>Bot is ON in this group.</b>" if arg == "on"
                                 else "🔴 <b>Bot is OFF in this group.</b>")
    else:
        await message.reply_text(
            "🟢 <b>Bot is ON in this group.</b>" if is_on(chat_id) else "🔴 <b>Bot is OFF in this group.</b>"
        )
