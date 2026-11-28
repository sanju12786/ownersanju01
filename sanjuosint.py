# -*- coding: utf-8 -*-
"""
⚡ CYBERXPER OSINT BOT — single file
pip install -U pyTelegramBotAPI requests
"""

import json
import sqlite3
import threading
import time
from html import escape

import requests
import telebot
from telebot import types

# ═══════════════════════════════════════════════
BOT_TOKEN = "8874023188:AAHPAqJEwGzM9JKJgP8TbwsJJwmMpVixxMY"
OWNER_ID  = 5574675470
DB_PATH   = "ftosint.db"
COOLDOWN  = 2.5
DEFAULT_KEY = "cyb3rwala"
BRAND = "@thehiddenreserve"
AUTO_DELETE = 30

DEFAULT_URLS = {
    "number": "https://ftosint.world/api/number",
    "aadhar": "https://ftosint.world/api/aadhar",
    "tg":     "https://ftosint.world/api/tg",
}
PARAM_NAME = {"number": "num", "aadhar": "num", "tg": "info"}
KIND_TITLE = {"number": "📞 NUMBER INFO", "aadhar": "🪪 AADHAAR INFO", "tg": "📱 TG ➜ NUM"}

bot = telebot.TeleBot(BOT_TOKEN, parse_mode="HTML", disable_web_page_preview=True)

# ═══════════════════ DATABASE ═══════════════════
_lock = threading.Lock()
_conn = sqlite3.connect(DB_PATH, check_same_thread=False)
_conn.row_factory = sqlite3.Row


def q(sql, args=(), one=False):
    with _lock:
        cur = _conn.execute(sql, args)
        _conn.commit()
        rows = cur.fetchall()
    return (rows[0] if rows else None) if one else rows


def init_db():
    _conn.executescript("""
    CREATE TABLE IF NOT EXISTS users(
        uid INTEGER PRIMARY KEY, username TEXT, first_name TEXT,
        joined TEXT, banned INTEGER DEFAULT 0, searches INTEGER DEFAULT 0);
    CREATE TABLE IF NOT EXISTS admins(uid INTEGER PRIMARY KEY);
    CREATE TABLE IF NOT EXISTS channels(chat_id TEXT PRIMARY KEY, title TEXT, link TEXT);
    CREATE TABLE IF NOT EXISTS buttons(id INTEGER PRIMARY KEY AUTOINCREMENT,
        text TEXT, kind TEXT, value TEXT);
    CREATE TABLE IF NOT EXISTS searches(id INTEGER PRIMARY KEY AUTOINCREMENT,
        uid INTEGER, kind TEXT, query TEXT, ts TEXT);
    CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY, v TEXT);
    """)
    for k, v in DEFAULT_URLS.items():
        q("INSERT OR IGNORE INTO settings(k,v) VALUES(?,?)", (f"url_{k}", v))
    q("INSERT OR IGNORE INTO settings(k,v) VALUES(?,?)", ("api_key", DEFAULT_KEY))
    q("INSERT OR IGNORE INTO admins(uid) VALUES(?)", (OWNER_ID,))


def setting(k, default=""):
    r = q("SELECT v FROM settings WHERE k=?", (k,), one=True)
    return r["v"] if r else default


def set_setting(k, v):
    q("INSERT INTO settings(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (k, v))


def del_setting(k):
    q("DELETE FROM settings WHERE k=?", (k,))


def touch_user(m):
    u = m.from_user
    if not u:
        return
    q("""INSERT INTO users(uid,username,first_name,joined) VALUES(?,?,?,?)
         ON CONFLICT(uid) DO UPDATE SET username=excluded.username,
         first_name=excluded.first_name""",
      (u.id, u.username or "", u.first_name or "", time.strftime("%d-%m-%Y %H:%M")))


def is_admin(uid):
    return uid == OWNER_ID or bool(q("SELECT 1 FROM admins WHERE uid=?", (uid,), one=True))


def is_banned(uid):
    r = q("SELECT banned FROM users WHERE uid=?", (uid,), one=True)
    return bool(r and r["banned"])


init_db()

# ═══════════════════ STATE ═══════════════════
STATE = {}

def set_state(uid, name, data=None):
    STATE[uid] = (name, data or {})

def clear_state(uid):
    STATE.pop(uid, None)

def get_state(uid):
    return STATE.get(uid, (None, {}))[0]

RATE = {}

# ═══════════════════ UI HELPERS ═══════════════════
def btn(text, cb=None, url=None, style=None):
    d = {"text": text}
    if cb:  d["callback_data"] = cb
    if url: d["url"] = url
    if style: d["style"] = style
    return d


def mk(*rows):
    return json.dumps({"inline_keyboard": [list(r) for r in rows if r]})


CANCEL = [btn("✖️  CANCEL", "cancel", style="danger")]


def head(text):
    return f"<b>{text}</b>\n"


def hr():
    return "──────────────────────"


def clip(text, limit=3900):
    if len(text) <= limit:
        return text
    cut = text[:limit]
    if "\n" in cut:
        cut = cut[:cut.rfind("\n")]
    return cut + "\n…"


def ui(c, text, markup=None):
    chat, mid = c.message.chat.id, c.message.message_id
    try:
        bot.edit_message_text(text, chat, mid, reply_markup=markup)
        return
    except Exception:
        pass
    try:
        bot.delete_message(chat, mid)
    except Exception:
        pass
    bot.send_message(chat, text, reply_markup=markup)


FOOTER = ("<pre>╭───────────────────────────╮\n"
          f"│ ⚡ CYBERXPER ▸ {BRAND}\n"
          "╰───────────────────────────╯</pre>")


def auto_delete(chat_id, mid, secs=AUTO_DELETE):
    def job():
        try:
            bot.delete_message(chat_id, mid)
        except Exception:
            pass
    threading.Timer(secs, job).start()


def big_react(chat_id, message_id, emoji="🔥"):
    try:
        bot.set_message_reaction(chat_id, message_id,
                                 [types.ReactionTypeEmoji(emoji=emoji)], is_big=True)
    except Exception:
        pass

# ═══════════════════ WELCOME ═══════════════════
def main_menu():
    rows = [
        [btn("📞  NUMBER  INFO", "s:number", style="primary"),
         btn("🪪  AADHAAR  INFO", "s:aadhar", style="primary")],
        [btn("📱  TG ➜ NUMBER", "s:tg", style="success")],
    ]
    pair = []
    for b in q("SELECT * FROM buttons ORDER BY id"):
        if b["kind"] == "url":
            pair.append(btn(f"🔗  {b['text']}", url=b["value"], style="primary"))
        else:
            pair.append(btn(f"⚡  {b['text']}", f"s:{b['value']}", style="success"))
        if len(pair) == 2:
            rows.append(pair); pair = []
    if pair:
        rows.append(pair)
    rows.append([btn("ℹ️  HELP", "help", style="primary")])
    return mk(*rows)


WELCOME = """⚡ <b>CYBERXPER OSINT TERMINAL</b>
{hr}
👋 <b>Welcome {name}</b>
<code>@{username}</code>  •  <code>ID: {uid}</code>

<b>MODULES</b>
├ 📞 Number → Name / Address / Circle
├ 🪪 Aadhaar → Linked Mobile / Name
└ 📱 Telegram ID → Mobile Number

<i>Neeche se module choose karo aur input bhejo.</i>
{hr}
🌸 <i>Auto-delete: result 30s me gayab</i>"""


def welcome_text(u):
    return WELCOME.format(name=escape(u.first_name or "Hacker"),
                          username=escape(u.username or "none"),
                          uid=u.id, hr=hr())


def send_welcome(chat_id, user):
    photo = setting("welcome_photo")
    if photo:
        try:
            bot.send_photo(chat_id, photo, caption=welcome_text(user), reply_markup=main_menu())
            return
        except Exception:
            pass
    bot.send_message(chat_id, welcome_text(user), reply_markup=main_menu())

# ═══════════════════ FORCE JOIN ═══════════════════
def missing_channels(uid):
    out = []
    for ch in q("SELECT * FROM channels"):
        try:
            m = bot.get_chat_member(ch["chat_id"], uid)
            if m.status in ("left", "kicked"):
                out.append(ch)
        except Exception:
            out.append(ch)
    return out


def join_keyboard(chs):
    rows = []
    for c in chs:
        link = c["link"] or (f"https://t.me/{c['chat_id'].lstrip('@')}"
                             if c["chat_id"].startswith("@") else None)
        if link:
            rows.append([btn(f"📡  JOIN {c['title'] or c['chat_id']}", url=link, style="success")])
    rows.append([btn("✅  VERIFY", "verify", style="primary")])
    return mk(*rows)


def gate(uid, chat_id):
    if is_admin(uid):
        return True
    chs = missing_channels(uid)
    if chs:
        bot.send_message(chat_id, head("🔒 JOIN REQUIRED") +
                         "<i>Bot use karne ke liye pehle channel join karo.</i>",
                         reply_markup=join_keyboard(chs))
        return False
    return True

# ═══════════════════ API ═══════════════════
def api_call(kind, query):
    url = setting(f"url_{kind}")
    params = {"key": setting("api_key"), PARAM_NAME[kind]: query}
    r = requests.get(url, params=params, timeout=30)
    return r.json()


def esc(v):
    return escape(str(v)) if v not in (None, "", "N/A", "null") else "—"


def num_card(i, d):
    return ("<blockquote><pre>"
            f"📋 RECORD #{i}\n\n"
            f"   👤 Name:        {esc(d.get('name'))}\n"
            f"   👨 Father:      {esc(d.get('fname'))}\n"
            f"   📱 Mobile:      {esc(d.get('mobile'))}\n"
            f"   🔄 Alt Mobile:  {esc(d.get('alt'))}\n"
            f"   🆔 Aadhaar:     {esc(d.get('id'))}\n"
            f"   ✉️ Email:       {esc(d.get('email'))}\n"
            f"   🌐 Circle:      {esc(d.get('circle'))}\n"
            f"   🏠 Address:     {esc(d.get('address'))}\n"
            "   ─────────────────────"
            "</pre></blockquote>")


def aad_card(i, d):
    return ("<blockquote><pre>"
            f"📋 RECORD #{i}\n\n"
            f"   👤 Name:        {esc(d.get('name'))}\n"
            f"   👨 Father:      {esc(d.get('father_name'))}\n"
            f"   📱 Mobile:      {esc(d.get('mobile'))}\n"
            f"   🔄 Alt Mobile:  {esc(d.get('alternate'))}\n"
            f"   🆔 Aadhaar:     {esc(d.get('aadhar'))}\n"
            f"   🌐 Circle:      {esc(d.get('circle'))}\n"
            f"   🏠 Address:     {esc(d.get('address'))}\n"
            "   ─────────────────────"
            "</pre></blockquote>")


def tg_card(d):
    return ("<blockquote><pre>"
            "📋 RESULT\n\n"
            f"   🆔 TG ID:       {esc(d.get('telegram_id'))}\n"
            f"   📱 Mobile:      {esc(d.get('mobile'))}\n"
            f"   🌍 Country:     {esc(d.get('country'))} {esc(d.get('country_code'))}"
            "</pre></blockquote>")


DISCLAIMER = """──────────────────────
  ⚠️ <b>DISCLAIMER</b>
  🎓 Educational use only
  🚫 Misuse is illegal
  📜 User is responsible
──────────────────────

🔍 <b>BY</b> » 𝐎𝐖𝐍𝐄𝐑
⚡ {brand}

━━━━━━━━━━━━━━━━━━━━━━━━━━
⏳ <b>AUTO-DELETE ACTIVE</b>
├ This message deletes in <b>{secs} seconds</b>
├ 💾 <i>Save to Saved Messages before it's gone</i>
└ 📤 <i>Or forward it somewhere safe</i>
━━━━━━━━━━━━━━━━━━━━━━━━━━"""


def tail():
    return DISCLAIMER.format(brand=BRAND, secs=AUTO_DELETE)


def run_search(m, kind, query):
    uid = m.from_user.id
    now = time.time()
    if now - RATE.get(uid, 0) < COOLDOWN:
        bot.reply_to(m, f"⏳ <i>Thoda ruko... {COOLDOWN:.0f}s cooldown.</i>")
        return
    RATE[uid] = now

    wait = bot.reply_to(m, head(f"⏳ SCANNING <code>{escape(query)}</code>") +
                        "<i>Databases se cross-check ho raha hai...</i>")
    try:
        data = api_call(kind, query)
    except Exception as ex:
        try:
            bot.edit_message_text(head("💀 CONNECTION ERROR") +
                                  f"<code>{escape(str(ex))[:200]}</code>", m.chat.id, wait.message_id)
        except Exception:
            pass
        return

    q("UPDATE users SET searches = searches + 1 WHERE uid=?", (uid,))
    q("INSERT INTO searches(uid,kind,query,ts) VALUES(?,?,?,?)",
      (uid, kind, query, time.strftime("%d-%m-%Y %H:%M:%S")))

    results = data.get("results") or []
    if not data.get("success") or not results:
        txt = (head("💀 NO HIT") + f"🔎 <code>{escape(query)}</code>\n{hr()}\n"
               "<i>Dusra input try karo.</i>\n\n" + tail())
        try:
            bot.edit_message_text(clip(txt), m.chat.id, wait.message_id,
                                  reply_markup=mk([btn("🔁  RETRY", f"s:{kind}", style="primary"),
                                                   btn("🏠  HOME", "home", style="primary")]))
        except Exception:
            pass
        big_react(m.chat.id, wait.message_id, "🤯")
        auto_delete(m.chat.id, wait.message_id)
        return

    if kind == "number":
        body = ["📱 <b>NUM FULL BREACH</b>", "",
                f"📞 Number        : <code>{escape(query)}</code>",
                f"📊 Total Records : <b>{len(results)}</b>"]
    elif kind == "aadhar":
        body = ["🪪 <b>AADHAAR FULL BREACH</b>", "",
                f"🆔 Aadhaar       : <code>{escape(query)}</code>",
                f"📊 Total Records : <b>{len(results)}</b>"]
    else:
        body = ["📱 <b>TG ➜ NUM LOOKUP</b>", "",
                f"🆔 TG ID         : <code>{escape(query)}</code>"]

    tc = data.get("truecaller_name")
    if tc and str(tc).strip() not in ("", "null", "N/A"):
        body.append(f"🌸 Truecaller    : <b>{escape(str(tc)).upper()}</b>")

    body.append(hr())
    body.append("")
    for i, d in enumerate(results[:10], 1):
        if kind == "number":
            body.append(num_card(i, d))
        elif kind == "aadhar":
            body.append(aad_card(i, d))
        else:
            body.append(tg_card(d))
        body.append("")
    body.append(tail())

    text = clip("\n".join(body))
    markup = mk([btn("🔁  SEARCH AGAIN", f"s:{kind}", style="success"),
                 btn("🏠  HOME", "home", style="primary")])
    try:
        bot.edit_message_text(text, m.chat.id, wait.message_id, reply_markup=markup)
    except Exception:
        bot.send_message(m.chat.id, text, reply_markup=markup)
    big_react(m.chat.id, wait.message_id, "🔥")
    auto_delete(m.chat.id, wait.message_id)

# ═══════════════════ START ═══════════════════
@bot.message_handler(commands=["start"])
def cmd_start(m):
    touch_user(m)
    clear_state(m.from_user.id)
    if is_banned(m.from_user.id) and not is_admin(m.from_user.id):
        bot.reply_to(m, head("🚫 YOU ARE BANNED") + "<i>Admin se contact karo.</i>")
        return
    if not gate(m.from_user.id, m.chat.id):
        return
    send_welcome(m.chat.id, m.from_user)


@bot.message_handler(commands=["id", "myid"])
def cmd_id(m):
    bot.reply_to(m, f"🆔 <code>{m.from_user.id}</code>\n👤 @{m.from_user.username or 'none'}")


@bot.message_handler(commands=["channels"])
def cmd_channels(m):
    chs = q("SELECT * FROM channels")
    if not chs:
        bot.reply_to(m, "📡 Koi channel nahi hai."); return
    bot.reply_to(m, head("📡 OUR CHANNELS"), reply_markup=join_keyboard(chs))


@bot.message_handler(commands=["help"])
def cmd_help(m):
    bot.reply_to(m, head("ℹ️ HELP") +
                 "<b>Modules</b>\n├ 📞 Number Info → 10 digit mobile\n"
                 "├ 🪪 Aadhaar Info → 12 digit aadhaar\n└ 📱 TG ➜ Num → telegram user id\n\n"
                 "<b>Admin</b>\n└ /admin → control panel\n" + hr() + "\n" + FOOTER,
                 reply_markup=main_menu())

# ═══════════════════ CALLBACKS (user) ═══════════════════
@bot.callback_query_handler(func=lambda c: True)
def cb_router(c):
    uid = c.from_user.id
    touch_user(c)
    d = c.data

    if d == "cancel":
        clear_state(uid)
        ui(c, "✖️ <i>Cancelled.</i>", main_menu())
        return
    if d == "home":
        clear_state(uid)
        ui(c, welcome_text(c.from_user), main_menu())
        return
    if d == "help":
        ui(c, head("ℹ️ HELP") + "Number / Aadhaar / TG ID teeno modules available hain.\n"
           "Button dabao → input bhejo → result.\n" + hr() + FOOTER, main_menu())
        return
    if d == "verify":
        chs = missing_channels(uid)
        if chs:
            bot.answer_callback_query(c.id, "❌ Abhi join nahi kiya!", show_alert=True)
        else:
            bot.answer_callback_query(c.id, "✅ Verified!", show_alert=True)
            ui(c, welcome_text(c.from_user), main_menu())
        return

    if d.startswith("s:"):
        kind = d.split(":", 1)[1]
        if is_banned(uid) and not is_admin(uid):
            bot.answer_callback_query(c.id, "🚫 Banned", show_alert=True); return
        if not gate(uid, c.message.chat.id):
            bot.answer_callback_query(c.id); return
        set_state(uid, f"input:{kind}")
        hint = {"number": "📞 <b>10 digit mobile number</b> bhejo",
                "aadhar": "🪪 <b>12 digit aadhaar number</b> bhejo",
                "tg": "📱 <b>Telegram user ID</b> bhejo"}[kind]
        ui(c, head(KIND_TITLE[kind]) + f"{hint}\n{hr()}", mk(CANCEL))
        bot.answer_callback_query(c.id)
        return

    if d.startswith("adm:") or d.startswith("a_"):
        admin_cb(c, d)


def admin_cb(c, d):
    if not is_admin(c.from_user.id):
        bot.answer_callback_query(c.id, "⛔ Admin only", show_alert=True); return
    uid = c.from_user.id

    if d == "adm:panel":
        clear_state(uid)
        stats = q("SELECT (SELECT COUNT(*) FROM users) u,(SELECT COUNT(*) FROM admins) a,"
                  "(SELECT COUNT(*) FROM searches) s,(SELECT COUNT(*) FROM channels) c", one=True)
        ui(c, head("🛠 CYBERXPER ADMIN PANEL") +
           f"👥 Users <b>{stats['u']}</b>  •  🛡 Admins <b>{stats['a']}</b>\n"
           f"🔎 Searches <b>{stats['s']}</b>  •  📡 Channels <b>{stats['c']}</b>\n" + hr(), ADMIN_KB)
        return
    if d == "adm:stats":
        rows = q("SELECT kind, COUNT(*) n FROM searches GROUP BY kind")
        txt = "\n".join(f"├ {r['kind']}: <b>{r['n']}</b>" for r in rows) or "—"
        ui(c, head("📊 STATS") + txt + "\n" + hr(),
           mk([btn("🔙 BACK", "adm:panel", style="primary")]))
        return
    if d == "adm:logs":
        rows = q("""SELECT s.*, u.username FROM searches s
                    LEFT JOIN users u ON u.uid=s.uid ORDER BY s.id DESC LIMIT 25""")
        txt = ("<i>Koi search nahi hui.</i>" if not rows else
               "\n".join(f"• <code>{r['uid']}</code> @{escape(r['username'] or '-')} → "
                         f"{r['kind']} <code>{escape(r['query'])}</code>\n  <i>{r['ts']}</i>"
                         for r in rows))
        ui(c, head("🧾 SEARCH LOGS") + txt + "\n" + hr(),
           mk([btn("🔙 BACK", "adm:panel", style="primary")]))
        return
    if d == "adm:bcast":
        set_state(uid, "adm:bcast")
        ui(c, head("📢 BROADCAST") + "Jo message sabko bhejna hai wo bhejo.\n" + hr(), mk(CANCEL))
        return
    if d == "adm:addadmin":
        set_state(uid, "adm:addadmin")
        ui(c, head("👤 ADD ADMIN") + "User ID bhejo.\n" + hr(), mk(CANCEL))
        return
    if d == "adm:ban":
        set_state(uid, "adm:ban")
        ui(c, head("🚫 BAN USER") + "User ID bhejo.\n" + hr(), mk(CANCEL))
        return
    if d == "adm:unban":
        set_state(uid, "adm:unban")
        ui(c, head("✅ UNBAN USER") + "User ID bhejo.\n" + hr(), mk(CANCEL))
        return
    if d == "adm:detail":
        set_state(uid, "adm:detail")
        ui(c, head("🔍 USER DETAIL") + "User ID bhejo.\n" + hr(), mk(CANCEL))
        return
    if d == "adm:photo":
        cur = setting("welcome_photo")
        kb = [[btn("🖼 SET / REPLACE", "adm:setphoto", style="success")]]
        if cur:
            kb.append([btn("🗑 REMOVE IMAGE", "a_phdel", style="danger")])
        kb.append([btn("🔙 BACK", "adm:panel", style="primary")])
        ui(c, head("🖼 WELCOME IMAGE") +
           f"Status: <b>{'SET ✅' if cur else 'NOT SET ❌'}</b>\n"
           "<i>Ye image /start par welcome ke saath jayegi.</i>\n" + hr(), mk(*kb))
        return
    if d == "adm:setphoto":
        set_state(uid, "adm:photo")
        ui(c, head("🖼 SEND IMAGE") + "Ab welcome image photo ke roop me bhejo.\n" + hr(), mk(CANCEL))
        return
    if d == "a_phdel":
        del_setting("welcome_photo")
        bot.answer_callback_query(c.id, "🗑 Image removed")
        admin_cb(c, "adm:photo")
        return
    if d == "adm:channels":
        rows = q("SELECT * FROM channels")
        kb = [[btn(f"🗑 {ch['title'] or ch['chat_id']}", f"a_chdel:{ch['chat_id']}", style="danger")]
              for ch in rows]
        kb.append([btn("➕ ADD CHANNEL", "adm:addch", style="success")])
        kb.append([btn("🔙 BACK", "adm:panel", style="primary")])
        ui(c, head("📡 CHANNELS") +
           ("<i>Koi channel nahi.</i>" if not rows else "Tap to remove.") + "\n" + hr(), mk(*kb))
        return
    if d == "adm:addch":
        set_state(uid, "adm:addch")
        ui(c, head("📡 ADD CHANNEL") +
           "Format: <code>@username | https://t.me/username</code>\n"
           "(link optional)\nBot channel me admin hona chahiye.\n" + hr(), mk(CANCEL))
        return
    if d.startswith("a_chdel:"):
        q("DELETE FROM channels WHERE chat_id=?", (d.split(":", 1)[1],))
        bot.answer_callback_query(c.id, "🗑 Removed")
        admin_cb(c, "adm:channels")
        return
    if d == "adm:api":
        kb = [[btn(f"🔗 {KIND_TITLE[k]}", f"a_api:{k}", style="primary")] for k in DEFAULT_URLS]
        kb.append([btn("🔑 API KEY", "a_key", style="success")])
        kb.append([btn("🔙 BACK", "adm:panel", style="primary")])
        cur = "\n".join(f"<code>{escape(setting('url_' + k))}</code>" for k in DEFAULT_URLS)
        ui(c, head("🔗 API SETTINGS") + cur + "\n" + hr(), mk(*kb))
        return
    if d.startswith("a_api:"):
        kind = d.split(":", 1)[1]
        set_state(uid, f"adm:url:{kind}")
        ui(c, head(f"🔗 EDIT URL — {KIND_TITLE[kind]}") +
           f"Current:\n<code>{escape(setting('url_' + kind))}</code>\n\nNaya URL bhejo.\n" + hr(),
           mk(CANCEL))
        return
    if d == "a_key":
        set_state(uid, "adm:key")
        ui(c, head("🔑 API KEY") + f"Current: <code>{escape(setting('api_key'))}</code>\n"
           "Naya key bhejo.\n" + hr(), mk(CANCEL))
        return
    if d == "adm:addbtn":
        set_state(uid, "adm:btn_text")
        ui(c, head("➕ ADD BUTTON") + "Button ka TEXT bhejo.\n" + hr(), mk(CANCEL))
        return


ADMIN_KB = mk(
    [btn("📢 BROADCAST", "adm:bcast", style="success"), btn("🧾 LOGS", "adm:logs", style="primary")],
    [btn("👤 ADD ADMIN", "adm:addadmin", style="primary"), btn("📊 STATS", "adm:stats", style="primary")],
    [btn("🚫 BAN", "adm:ban", style="danger"), btn("✅ UNBAN", "adm:unban", style="success")],
    [btn("🔍 USER DETAIL", "adm:detail", style="primary")],
    [btn("🖼 WELCOME IMAGE", "adm:photo", style="primary"),
     btn("📡 CHANNELS", "adm:channels", style="primary")],
    [btn("🔗 API URL", "adm:api", style="primary"), btn("➕ ADD BUTTON", "adm:addbtn", style="success")],
    [btn("✖️ CLOSE", "cancel", style="danger")],
)


@bot.message_handler(commands=["admin", "panel"])
def cmd_admin(m):
    touch_user(m)
    if not is_admin(m.from_user.id):
        bot.reply_to(m, "⛔ <b>Admin only.</b>"); return
    stats = q("SELECT (SELECT COUNT(*) FROM users) u,(SELECT COUNT(*) FROM searches) s", one=True)
    bot.send_message(m.chat.id, head("🛠 CYBERXPER ADMIN PANEL") +
                     f"👥 Users <b>{stats['u']}</b>  •  🔎 Searches <b>{stats['s']}</b>\n" + hr(),
                     reply_markup=ADMIN_KB)

# ═══════════════════ WELCOME PHOTO UPLOAD ═══════════════════
@bot.message_handler(content_types=["photo"], func=lambda m: get_state(m.from_user.id) == "adm:photo")
def adm_photo(m):
    if not is_admin(m.from_user.id):
        return
    clear_state(m.from_user.id)
    set_setting("welcome_photo", m.photo[-1].file_id)
    bot.reply_to(m, "✅ <b>Welcome image set ho gayi.</b>\nAb har /start par ye image jayegi.",
                 reply_markup=ADMIN_KB)

# ═══════════════════ STATE TEXT ROUTER ═══════════════════
@bot.message_handler(func=lambda m: m.from_user.id in STATE, content_types=["text"])
def state_router(m):
    uid = m.from_user.id
    state, _ = STATE[uid]
    txt = (m.text or "").strip()
    touch_user(m)

    if state.startswith("input:"):
        kind = state.split(":", 1)[1]
        clear_state(uid)
        digits = "".join(ch for ch in txt if ch.isdigit())
        if kind in ("number", "aadhar"):
            need = 10 if kind == "number" else 12
            if len(digits) != need:
                set_state(uid, state)
                bot.reply_to(m, f"⚠️ <b>{need} digit</b> hona chahiye. Dobara bhejo.",
                             reply_markup=mk(CANCEL)); return
            run_search(m, kind, digits)
        else:
            if not digits:
                set_state(uid, state)
                bot.reply_to(m, "⚠️ Valid Telegram ID bhejo.", reply_markup=mk(CANCEL)); return
            run_search(m, "tg", digits)
        return

    if not is_admin(uid):
        clear_state(uid)
        bot.reply_to(m, "🤖 <i>Samajh nahi aaya. Neeche se module choose karo.</i>",
                     reply_markup=main_menu())
        return

    if state == "adm:bcast":
        clear_state(uid)
        users = q("SELECT uid FROM users")
        sent = fail = 0
        note = bot.reply_to(m, f"📢 <i>Sending to {len(users)} users...</i>")
        for i, r in enumerate(users, 1):
            try:
                bot.send_message(r["uid"], m.html_text or escape(txt))
                sent += 1
            except Exception:
                fail += 1
            if i % 25 == 0:
                time.sleep(1)
        try:
            bot.edit_message_text(f"✅ <b>Broadcast done</b>\n├ Sent: {sent}\n└ Failed: {fail}",
                                  m.chat.id, note.message_id, reply_markup=ADMIN_KB)
        except Exception:
            pass
        return

    if state == "adm:addadmin":
        clear_state(uid)
        if not txt.lstrip("-").isdigit():
            bot.reply_to(m, "⚠️ Numeric user ID bhejo.", reply_markup=ADMIN_KB); return
        q("INSERT OR IGNORE INTO admins(uid) VALUES(?)", (int(txt),))
        bot.reply_to(m, f"✅ <b>Admin added</b>: <code>{txt}</code>", reply_markup=ADMIN_KB); return

    if state in ("adm:ban", "adm:unban"):
        clear_state(uid)
        if not txt.lstrip("-").isdigit():
            bot.reply_to(m, "⚠️ Numeric user ID bhejo.", reply_markup=ADMIN_KB); return
        val = 1 if state == "adm:ban" else 0
        q("INSERT OR IGNORE INTO users(uid,joined) VALUES(?,?)",
          (int(txt), time.strftime("%d-%m-%Y %H:%M")))
        q("UPDATE users SET banned=? WHERE uid=?", (val, int(txt)))
        try:
            bot.send_message(int(txt), "🚫 <b>You are banned.</b>" if val else "✅ <b>You are unbanned.</b>")
        except Exception:
            pass
        bot.reply_to(m, ("🚫 Banned: " if val else "✅ Unbanned: ") + f"<code>{txt}</code>",
                     reply_markup=ADMIN_KB)
        return

    if state == "adm:detail":
        clear_state(uid)
        if not txt.lstrip("-").isdigit():
            bot.reply_to(m, "⚠️ Numeric user ID bhejo.", reply_markup=ADMIN_KB); return
        u = q("SELECT * FROM users WHERE uid=?", (int(txt),), one=True)
        if not u:
            bot.reply_to(m, "❌ User not found.", reply_markup=ADMIN_KB); return
        logs = q("SELECT * FROM searches WHERE uid=? ORDER BY id DESC LIMIT 5", (u["uid"],))
        hist = "\n".join(f"• {r['kind']} <code>{escape(r['query'])}</code> <i>{r['ts']}</i>"
                         for r in logs) or "—"
        bot.reply_to(m, head("👤 USER DETAIL") + f"""🆔 <code>{u['uid']}</code>
👤 {escape(u['first_name'] or '-')}
🔗 @{escape(u['username'] or 'none')}
📅 Joined: {escape(u['joined'] or '-')}
🚫 Banned: <b>{'YES' if u['banned'] else 'NO'}</b>
🔎 Total searches: <b>{u['searches']}</b>
🛡 Admin: <b>{'YES' if is_admin(u['uid']) else 'NO'}</b>
🧾 Last 5:
{hist}
{hr()}
<a href="tg://user?id={u['uid']}">➡️ Open Profile</a>""", reply_markup=ADMIN_KB)
        return

    if state == "adm:addch":
        clear_state(uid)
        parts = [p.strip() for p in txt.split("|")]
        ch = parts[0]
        link = parts[1] if len(parts) > 1 and parts[1] else None
        try:
            title = bot.get_chat(ch).title or ch
        except Exception:
            title = ch
        q("INSERT OR REPLACE INTO channels(chat_id,title,link) VALUES(?,?,?)", (ch, title, link))
        bot.reply_to(m, f"✅ Channel added: <b>{escape(title)}</b>", reply_markup=ADMIN_KB); return

    if state.startswith("adm:url:"):
        kind = state.split(":", 2)[2]
        clear_state(uid)
        if not txt.startswith("http"):
            bot.reply_to(m, "⚠️ Valid http URL bhejo.", reply_markup=ADMIN_KB); return
        set_setting(f"url_{kind}", txt)
        bot.reply_to(m, f"✅ URL updated for <b>{KIND_TITLE[kind]}</b>\n<code>{escape(txt)}</code>",
                     reply_markup=ADMIN_KB); return

    if state == "adm:key":
        clear_state(uid)
        set_setting("api_key", txt)
        bot.reply_to(m, f"✅ API key updated: <code>{escape(txt)}</code>", reply_markup=ADMIN_KB); return

    if state == "adm:btn_text":
        set_state(uid, "adm:btn_target", {"text": txt})
        bot.reply_to(m, "Ab <b>target</b> bhejo:\n"
                        "├ <code>number</code> / <code>aadhar</code> / <code>tg</code> → search button\n"
                        "└ ya <code>https://...</code> → link button", reply_markup=mk(CANCEL)); return

    if state == "adm:btn_target":
        data = STATE[uid][1]
        clear_state(uid)
        kind = "url" if txt.startswith("http") else "cb"
        q("INSERT INTO buttons(text,kind,value) VALUES(?,?,?)", (data["text"], kind, txt))
        bot.reply_to(m, f"✅ Button added: <b>{escape(data['text'])}</b> → <code>{escape(txt)}</code>",
                     reply_markup=ADMIN_KB); return

    clear_state(uid)
    bot.reply_to(m, "🤖 <i>Samajh nahi aaya.</i>", reply_markup=ADMIN_KB)

# ═══════════════════ FALLBACK ═══════════════════
@bot.message_handler(content_types=["text"])
def fallback(m):
    touch_user(m)
    if is_banned(m.from_user.id) and not is_admin(m.from_user.id):
        bot.reply_to(m, head("🚫 YOU ARE BANNED")); return
    if not gate(m.from_user.id, m.chat.id):
        return
    bot.send_message(m.chat.id, "🤖 <i>Samajh nahi aaya. Neeche se module choose karo.</i>",
                     reply_markup=main_menu())


if __name__ == "__main__":
    print("⚡ CYBERXPER bot starting...")
    try:
        bot.delete_webhook(drop_pending_updates=True)
    except Exception as e:
        print("webhook cleanup skipped:", e)
    while True:
        try:
            bot.infinity_polling(timeout=60, long_polling_timeout=60, skip_pending=True)
        except Exception as e:
            print("Polling crashed:", e, "→ retry in 5s")
            time.sleep(5)