import os, json, random, string, time, threading, re, ast, operator, io
from datetime import datetime, timezone
from flask import Flask
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup, InputMediaPhoto, InputFile
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, filters

BOT_TOKEN = os.getenv("BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN")
ADMIN_ID = int(os.getenv("BOT_ADMIN_CHAT_ID", "5355266537"))
DATA_FILE = os.getenv("DATA_FILE", "items.json")
DIRECT_SITE = os.getenv("DIRECT_SITE_URL", "")
app = Flask(__name__)

@app.route("/")
def home(): return "YAB Bot is running"
@app.route("/api/healthz")
def healthz(): return "ok"

def load():
    try:
        with open(DATA_FILE) as f: d = json.load(f)
    except:
        d = {}
    d.setdefault("counter", 0); d.setdefault("items", {}); d.setdefault("relay", {})
    d.setdefault("pending_location", {}); d.setdefault("pending_action", {})
    d.setdefault("pending_flow", {}); d.setdefault("users", {}); d.setdefault("admins", [])
    d.setdefault("trash", {}); d.setdefault("log", []); d.setdefault("attempts", {})
    d.setdefault("blocked", {}); d.setdefault("rate_usd_ghs", 12.0); d.setdefault("admin_replies", {})
    return d

def save(d):
    with open(DATA_FILE, "w") as f: json.dump(d, f)

def register(d, user):
    u = d["users"].setdefault(str(user.id), {"name": user.first_name, "username": user.username,
        "lang": "en", "points": 0, "trusted_id": None, "alert_area": None, "qr_color": "000000"})
    u["name"] = user.first_name; u["username"] = user.username
    return u

def is_admin(d, uid): return uid == ADMIN_ID or uid in d["admins"]
def log(d, text): d["log"] = (d["log"] + [f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M} {text}"])[-200:]
def make_code(): return "".join(random.choices(string.ascii_uppercase + string.digits, k=6))

def qr_url(yab, color="000000"):
    return f"https://api.qrserver.com/v1/create-qr-code/?size=600x600&margin=20&color={color}&data=https%3A%2F%2Ft.me%2FLOSTANDF0UND111bot%3Fstart%3D{yab}"

def main_menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("Lost", callback_data="lost_btn"), InlineKeyboardButton("Found", callback_data="found_btn")],
        [InlineKeyboardButton("My Items", callback_data="myitems"), InlineKeyboardButton("Public Missing", callback_data="public")],
        [InlineKeyboardButton("My Profile", callback_data="profile"), InlineKeyboardButton("Help", callback_data="help_btn")],
    ])

def owner_buttons(yab):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("Ask to share usernames", callback_data=f"share:{yab}")],
        [InlineKeyboardButton("Start a private chat", callback_data=f"chat:{yab}")],
        [InlineKeyboardButton("Ask for their location", callback_data=f"loc:{yab}")],
        [InlineKeyboardButton("I Got It Back", callback_data=f"returned:{yab}")],
        [InlineKeyboardButton("Safe Meetup Places", callback_data=f"meetup:{yab}")],
    ])

def finder_buttons(yab):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📍 Share my location", callback_data=f"finder_loc:{yab}")],
        [InlineKeyboardButton("Private chat", callback_data=f"finder_chat:{yab}")],
        [InlineKeyboardButton("Share my username", callback_data=f"finder_share:{yab}")],
        [InlineKeyboardButton("Send photo of item", callback_data=f"finder_photo:{yab}")],
        [InlineKeyboardButton("Safe Meetup Places", callback_data=f"meetup:{yab}")],
    ])

KNOWLEDGE = [
    (["science"], "Science is learning about the world by observing, asking questions and testing ideas."),
    (["technology"], "Technology is using science to make tools that help people."),
    (["photosynthesis"], "Photosynthesis is how plants make food using sunlight, water and carbon dioxide. It releases oxygen."),
    (["gravity"], "Gravity is the force that pulls objects toward each other. Earth's gravity pulls things down."),
    (["atom"], "An atom is the smallest unit of an element. It has protons, neutrons and electrons."),
    (["cell"], "A cell is the smallest living unit. All living things are made of cells."),
    (["dna"], "DNA carries genetic instructions for how a living thing grows and works."),
    (["evolution"], "Evolution is change in living things over many generations."),
    (["water cycle"], "Water cycle: evaporation, condensation, precipitation (rain), collection. It repeats."),
    (["electricity"], "Electricity is flow of electric charge, usually electrons through a wire."),
    (["force"], "Force is a push or pull. Force = mass x acceleration (F = ma)."),
    (["energy"], "Energy is ability to do work. Types: kinetic, potential, heat, light, electrical."),
    (["profit"], "Profit = money earned minus money spent. Revenue - Cost = Profit."),
    (["revenue"], "Revenue is total money a business receives from sales, before costs."),
    (["marketing"], "Marketing is how a business attracts customers and makes them want to buy."),
    (["demand"], "Demand is how much people want. Supply is how much is available. Price changes with both."),
    (["entrepreneur"], "An entrepreneur starts a business and takes risk to make profit."),
    (["budget"], "A budget is a plan for how money will be earned and spent."),
    (["invest"], "Investment is putting money into something hoping it grows in value."),
    (["customer"], "A customer is a person who buys goods or services from a business."),
    (["capital"], "Capital is money or assets used to start or run a business."),
    (["business plan"], "A business plan explains what the business will do, customers, costs and how it will make money."),
    (["cpu"], "CPU is the brain of the computer. It processes instructions."),
    (["ram"], "RAM is short-term memory. It holds what computer is using now. It clears when power off."),
    (["software"], "Software is programs/apps. Hardware is physical parts you can touch."),
    (["hardware"], "Hardware is physical computer parts: keyboard, screen, CPU, mouse."),
    (["internet"], "Internet is a global network connecting computers so they can share information."),
    (["website"], "A website is pages on the internet, opened with a browser using a URL."),
    (["python"], "Python is a programming language. Example: print('Hello')"),
    (["malware", "virus"], "Malware is harmful software. Don't open unknown files or links."),
    (["password"], "Strong password: long, mix letters, numbers and symbols. Don't share it."),
    (["computer"], "A computer takes input, processes it, stores data and gives output."),
]
DICTIONARY = {"brave": "Brave means not afraid. Example: She was brave.",
    "honest": "Honest means telling the truth. Example: He is honest.",
    "rapid": "Rapid means very fast. Example: Rapid growth.",
    "ancient": "Ancient means very old. Example: Ancient building."}
TRANSLATE = {"thank you": "Medaase", "hello": "Maakye / Hello", "good morning": "Maakye",
    "please": "Mepa wo kyɛw", "yes": "Aane", "no": "Daabi", "friend": "Adamfo", "water": "Nsuo"}
FORMULAS = {"area of circle": "Area of circle = πr². Example r=2, area = 3.14 x 4 = 12.56",
    "area of rectangle": "Area = length x width",
    "speed formula": "Speed = distance / time",
    "force formula": "Force = mass x acceleration (F = ma)"}
JOKES = ["Why did the phone go to school? To become smart 😄", "Why did the book look sad? Too many problems 😄"]
FACTS = ["Honey never spoils.", "Octopus has 3 hearts.", "Bananas are berries, strawberries are not."]
QUIZ = [("What do plants use to make food?", ["Sunlight", "Sand", "Plastic"], 0),
        ("Profit is?", ["Revenue - Cost", "Cost - Revenue", "Only sales"], 0),
        ("CPU is?", ["Brain of computer", "Screen", "Keyboard"], 0)]

OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
       ast.Pow: operator.pow, ast.Mod: operator.mod, ast.USub: operator.neg}
def calculate(text):
    t = text.replace("x", "*").replace("×", "*").replace("÷", "/").strip()
    if not re.fullmatch(r"[0-9\.\+\-\*\/\(\)\%\s]+", t) or not any(c in t for c in "+-*/%"): return None
    def ev(n):
        if isinstance(n, ast.Expression): return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)): return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in OPS: return OPS[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.UnaryOp) and type(n.op) in OPS: return OPS[type(n.op)](ev(n.operand))
        raise ValueError
    try:
        r = ev(ast.parse(t, mode="eval")); return int(r) if float(r).is_integer() else round(r, 6)
    except: return None

async def check_reminders(context):
    d = load(); now = time.time(); changed = False
    for yab, item in d["items"].items():
        if item.get("claim_code") and not item.get("expiry_warned") and 0 < item["code_expires"] - now < 600:
            item["expiry_warned"] = True; changed = True
            kb = InlineKeyboardMarkup([[InlineKeyboardButton("New Code", callback_data=f"newcode_btn:{yab}")]])
            for uid in [item.get("issuer_id"), ADMIN_ID]:
                if uid:
                    try: await context.bot.send_message(uid, f"⚠️ Claim code for {yab} expires in 10 minutes.", reply_markup=kb)
                    except: pass
        if item.get("finder_id") and item.get("found_at") and not item.get("reminded") and now - item["found_at"] > 7200 and item["status"] == "Found":
            item["reminded"] = True; changed = True
            for uid in [item.get("owner_id"), item.get("trusted_id")]:
                if uid:
                    try: await context.bot.send_message(uid, f"Reminder: finder is waiting about {item['item']} ({yab}).", reply_markup=owner_buttons(yab))
                    except: pass
            try: await context.bot.send_message(item["finder_id"], "Owner reminded, please keep item safe.")
            except: pass
    if changed: save(d)

async def send_qr(update, context, yab, item):
    d = load(); color = register(d, update.effective_user).get("qr_color", "000000")
    await context.bot.send_photo(update.effective_chat.id, photo=qr_url(yab, color),
        caption=f"{yab}\n{item['item']}\nScan if found. Thank you!\nNFC link: https://t.me/LOSTANDF0UND111bot?start={yab}")
    if DIRECT_SITE:
        direct = f"https://api.qrserver.com/v1/create-qr-code/?size=600x600&margin=20&data={DIRECT_SITE}%3Fid%3D{yab}"
        await context.bot.send_photo(update.effective_chat.id, photo=direct, caption=f"{yab} No-Telegram QR")

async def finder_report(update, context, yab):
    user = update.effective_user; d = load(); register(d, user)
    if d["blocked"].get(str(user.id), 0) > time.time():
        await update.message.reply_text("You are blocked for a while. Contact admin."); return
    item = d["items"].get(yab)
    if not item:
        await update.message.reply_text(f"{yab} is not in my system yet. Check the sticker number."); return
    item.setdefault("scans", []).append(time.time())
    if item.get("owner_id") == user.id:
        save(d); await update.message.reply_text(f"You're already linked as the owner of {item['item']} ({yab})."); return
    if not item.get("owner_id"):
        save(d); await update.message.reply_text(f"This is {item['item']} ({yab}), but no owner is linked yet.\nIf it's yours, send:\nclaim {yab} CODE"); return
    item["finder_id"] = user.id; item["finder_name"] = user.first_name; item["finder_username"] = user.username
    item["status"] = "Found"; item["found_at"] = time.time(); item["reminded"] = False; save(d)
    reward = f"\nReward: {item['reward']}" if item.get("reward") else ""
    await update.message.reply_text(
        f"Thanks, {user.first_name} — you've reported {item['item']} ({yab}).{reward}\n"
        f"The owner has been notified. Please keep the item safe. Choose how to contact:",
        reply_markup=finder_buttons(yab))
    notify = {item.get("owner_id"), item.get("trusted_id")} | set(item.get("coowners", []))
    for uid in notify:
        if uid:
            try: await context.bot.send_message(uid,
                f"Good news — someone just reported finding your {item['item']} ({yab}). "
                f"Use buttons below. Finder details stay private unless they agree.", reply_markup=owner_buttons(yab))
            except: pass

async def start(update, context):
    d = load(); u = register(d, update.effective_user); save(d)
    if context.args: await finder_report(update, context, context.args[0].upper()); return
    greet = "Maakye" if u.get("lang") == "tw" else "Hey there"
    await update.message.reply_text(f"{greet}\nLost something or found something?", reply_markup=main_menu())

async def help_cmd(update, context):
    await update.message.reply_text(
        "Hey there\nLost something or found something?\n\nType normal: issue, claim, qr, list, my items, public, profile, search samsung, quiz, joke, fact, 2+2, what is photosynthesis",
        reply_markup=main_menu())

async def myid(update, context): await update.message.reply_text(f"Your Telegram ID: {update.effective_user.id}")

def new_item(d, item_name, user, auto_link, extra=None):
    d["counter"] += 1; yab = f"YAB-{d['counter']:03d}"; code = make_code(); extra = extra or {}
    u = register(d, user)
    d["items"][yab] = {"item": item_name, "category": extra.get("category", "Other"),
        "owner_id": user.id if auto_link else None, "owner_name": user.first_name if auto_link else None,
        "owner_username": user.username if auto_link else None, "coowners": [], "trusted_id": u.get("trusted_id"),
        "finder_id": None, "finder_name": None, "finder_username": None,
        "claim_code": None if auto_link else code, "code_expires": time.time() + 3600, "expiry_warned": False,
        "status": "Claimed" if auto_link else "Lost", "secret": extra.get("secret"), "reward": extra.get("reward"),
        "public": bool(extra.get("public")), "area": extra.get("area"), "photo_id": extra.get("photo_id"),
        "scans": [], "issuer_id": user.id}
    return yab, code

async def finish_create(update, context, flow):
    d = load(); yab, _ = new_item(d, flow["item"], update.effective_user, True, flow); save(d)
    item = d["items"][yab]
    await update.message.reply_text(f"✅ Done!\n\n🆔 {yab}\n📦 {item['item']}\nYou're linked as owner. Print this QR sticker:")
    await send_qr(update, context, yab, item)
    if item.get("public") and item.get("area"):
        for uid, u in d["users"].items():
            if u.get("alert_area") and u["alert_area"].lower() in item["area"].lower() and int(uid) != update.effective_user.id:
                try: await context.bot.send_message(int(uid), f"🔔 Lost near {item['area']}: {item['item']} ({yab})")
                except: pass

async def issue(update, context):
    if not context.args:
        d = load(); register(d, update.effective_user)
        d["pending_flow"][str(update.effective_user.id)] = {"step": "category"}; save(d)
        kb = InlineKeyboardMarkup([[InlineKeyboardButton(c, callback_data=f"cat:{c}") for c in ["📱 Phone", "🎒 Bag", "🔑 Keys"]],
                                   [InlineKeyboardButton(c, callback_data=f"cat:{c}") for c in ["🍼 Bottle", "💻 Laptop", "Other"]]])
        await update.message.reply_text("What category?", reply_markup=kb); return
    item_name = " ".join(context.args); d = load()
    yab, code = new_item(d, item_name, update.effective_user, False); save(d)
    await update.message.reply_text(
        f"✅ Item Reported!\n\n🆔 YAB ID: {yab}\n📦 Item: {item_name}\n🔑 Claim Code: {code}\n\n"
        f"⚠️ Code expires in 1 hour, works once.\nOwner sends:\nclaim {yab} {code}\n\nPrint sticker:\n{yab}")
    await send_qr(update, context, yab, d["items"][yab])

async def qr(update, context):
    if not context.args: await update.message.reply_text("Use:\nqr YAB-001"); return
    yab = context.args[0].upper(); item = load()["items"].get(yab)
    if not item: await update.message.reply_text(f"{yab} not found."); return
    await send_qr(update, context, yab, item)

async def claim(update, context):
    if len(context.args) != 2: await update.message.reply_text("Use:\nclaim YAB-001 CODE"); return
    yab, code = context.args[0].upper(), context.args[1].upper(); d = load(); register(d, update.effective_user)
    uid = str(update.effective_user.id)
    if d["blocked"].get(uid, 0) > time.time(): await update.message.reply_text("Blocked for a while."); return
    item = d["items"].get(yab); user = update.effective_user
    if not item: await update.message.reply_text(f"{yab} not found."); return
    if item.get("owner_id"): await update.message.reply_text(f"{yab} is already claimed."); return
    if code != item["claim_code"]:
        d["attempts"][uid] = d["attempts"].get(uid, 0) + 1
        if d["attempts"][uid] >= 3:
            d["blocked"][uid] = time.time() + 1800; d["attempts"][uid] = 0
            try: await context.bot.send_message(ADMIN_ID, f"⚠️ User {user.id} blocked: wrong claim codes.")
            except: pass
        save(d); await update.message.reply_text("Wrong claim code."); return
    if time.time() > item["code_expires"]: await update.message.reply_text("Code expired. Ask admin for newcode " + yab); return
    item.update(owner_id=user.id, owner_name=user.first_name, owner_username=user.username, status="Claimed", claim_code=None)
    item["trusted_id"] = register(d, user).get("trusted_id"); save(d)
    await update.message.reply_text(f"You're all set — {item['item']} ({yab}) is now linked to your Telegram account.")

async def make_newcode(update, context, yab):
    d = load(); item = d["items"].get(yab)
    if not item or item.get("owner_id"): await update.message.reply_text("Item not found or already claimed."); return
    code = make_code(); item["claim_code"] = code; item["code_expires"] = time.time() + 3600; item["expiry_warned"] = False; save(d)
    await update.message.reply_text(f"New code for {yab}:\nclaim {yab} {code}\nValid 1 hour.")

async def newcode(update, context):
    if not is_admin(load(), update.effective_user.id): await update.message.reply_text("Admin only."); return
    if not context.args: await update.message.reply_text("Use:\nnewcode YAB-002"); return
    await make_newcode(update, context, context.args[0].upper())

async def list_items(update, context):
    d = load()
    if not is_admin(d, update.effective_user.id): await update.message.reply_text("Admin only."); return
    if not d["items"]: await update.message.reply_text("No items yet."); return
    await update.message.reply_text("📋 All Items:\n" + "\n".join(f"{y} - {i['item']} - {i['status']}" for y, i in d["items"].items()))

async def my_items(update, context):
    d = load(); uid = update.effective_user.id
    mine = [(y, i) for y, i in d["items"].items() if i.get("owner_id") == uid or uid in i.get("coowners", [])]
    if not mine: await update.message.reply_text("You have no items yet.", reply_markup=main_menu()); return
    kb = [[InlineKeyboardButton(f"{y} {i['item']} ({i['status']})", callback_data=f"item:{y}")] for y, i in mine]
    kb.append([InlineKeyboardButton("Print all my stickers", callback_data="sticker_sheet")])
    await update.message.reply_text("My Items:", reply_markup=InlineKeyboardMarkup(kb))

async def public_board(update, context, query=""):
    d = load(); rows = []
    for y, i in d["items"].items():
        if i.get("public") and i["status"] in ("Lost", "Found"):
            if query and query.lower() not in (i["item"] + " " + str(i.get("area"))).lower(): continue
            rows.append(f"{y} - {i['item']} - {i.get('area') or 'area not set'} - {i['status']}")
    await update.message.reply_text("Public Missing:\n" + ("\n".join(rows) if rows else "Nothing public right now."))

async def profile(update, context):
    d = load(); u = register(d, update.effective_user); save(d); uid = update.effective_user.id
    count = sum(1 for i in d["items"].values() if i.get("owner_id") == uid)
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("English", callback_data="lang:en"), InlineKeyboardButton("Twi", callback_data="lang:tw")],
        [InlineKeyboardButton("Set Trusted Person", callback_data="set_trusted"), InlineKeyboardButton("Area Alerts", callback_data="set_alert")],
        [InlineKeyboardButton("QR Colour", callback_data="qr_colour"), InlineKeyboardButton("Contact Admin", callback_data="contact_admin")]])
    await update.message.reply_text(
        f"Profile\nName: {u['name']}\nLanguage: {u.get('lang')}\nTrusted ID: {u.get('trusted_id')}\n"
        f"Good Guy points: {u.get('points',0)} ⭐\nMy items: {count}\nAlert area: {u.get('alert_area')}", reply_markup=kb)

async def stats(update, context):
    d = load()
    if not is_admin(d, update.effective_user.id): await update.message.reply_text("Admin only."); return
    s = {}
    for i in d["items"].values(): s[i["status"]] = s.get(i["status"], 0) + 1
    scans = sum(len(i.get("scans", [])) for i in d["items"].values())
    await update.message.reply_text(f"Stats\nTotal: {len(d['items'])}\n{s}\nTotal scans: {scans}\nUsers: {len(d['users'])}")

async def backup(update, context):
    d = load()
    if not is_admin(d, update.effective_user.id): await update.message.reply_text("Admin only."); return
    data = json.dumps(d, indent=2).encode()
    await context.bot.send_document(update.effective_chat.id, document=InputFile(io.BytesIO(data), filename="yab_backup.json"),
        caption="YAB backup. Send this file back to bot to restore.")

async def stop(update, context):
    d = load(); uid = str(update.effective_user.id); partner = d["relay"].pop(uid, None)
    if partner:
        d["relay"].pop(str(partner["partner_id"]), None); save(d)
        await update.message.reply_text("Private chat ended.")
        try: await context.bot.send_message(partner["partner_id"], "The private chat has ended.")
        except: pass
    else: await update.message.reply_text("No private chat is active.")

async def item_detail(message, yab, uid):
    d = load(); i = d["items"].get(yab)
    if not i: await message.reply_text("Item not found."); return
    scans = i.get("scans", []); last = datetime.fromtimestamp(scans[-1], timezone.utc).strftime("%Y-%m-%d %H:%M") if scans else "never"
    secret = i.get("secret") if uid in (i.get("owner_id"), ADMIN_ID) else "hidden"
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("QR", callback_data=f"qr_btn:{yab}"), InlineKeyboardButton("Rename", callback_data=f"rename:{yab}")],
        [InlineKeyboardButton("Safe/Lost", callback_data=f"toggle_safe:{yab}"), InlineKeyboardButton("Public/Private", callback_data=f"toggle_public:{yab}")],
        [InlineKeyboardButton("Transfer", callback_data=f"transfer:{yab}"), InlineKeyboardButton("Add Co-owner", callback_data=f"coowner:{yab}")],
        [InlineKeyboardButton("I Got It Back", callback_data=f"returned:{yab}"), InlineKeyboardButton("Delete", callback_data=f"delete:{yab}")]])
    await message.reply_text(
        f"{yab} {i['item']}\nCategory: {i.get('category')}\nStatus: {i['status']}\nArea: {i.get('area')}\n"
        f"Reward: {i.get('reward')}\nPublic: {i.get('public')}\nSecret detail: {secret}\nScans: {len(scans)}, last: {last}",
        reply_markup=kb)
    if i.get("photo_id") and uid in (i.get("owner_id"), ADMIN_ID):
        await message.reply_photo(i["photo_id"], caption="Owner item photo (private)")

async def buttons(update, context):
    q = update.callback_query; await q.answer(); d = load(); user = q.from_user; register(d, user); uid = str(user.id)
    data = q.data
    if data == "lost_btn":
        context.args = []; await issue(update, context); return
    if data == "found_btn":
        d["pending_action"][uid] = "found"; save(d); await q.message.reply_text("Type the YAB ID on the sticker, like YAB-001"); return
    if data == "myitems": await my_items(update, context); return
    if data == "public": await public_board(update, context); return
    if data == "profile": await profile(update, context); return
    if data == "help_btn": await help_cmd(update, context); return
    if data == "set_trusted":
        d["pending_action"][uid] = "set_trusted"; save(d); await q.message.reply_text("Type trusted person's Telegram ID. They can get it by typing myid to bot."); return
    if data == "set_alert":
        d["pending_action"][uid] = "set_alert"; save(d); await q.message.reply_text("Type area for alerts, example Ayensu"); return
    if data == "contact_admin":
        d["pending_action"][uid] = "contact_admin"; save(d); await q.message.reply_text("Type your problem for admin."); return
    if data == "qr_colour":
        kb = InlineKeyboardMarkup([[InlineKeyboardButton(n, callback_data=f"colour:{c}") for n, c in
            [("Black","000000"),("Green","008000"),("Blue","0000FF"),("Red","FF0000")]]])
        await q.message.reply_text("Choose QR colour:", reply_markup=kb); return
    if data == "sticker_sheet":
        mine = [(y,i) for y,i in d["items"].items() if i.get("owner_id") == user.id][:10]
        if mine:
            await context.bot.send_media_group(user.id, [InputMediaPhoto(qr_url(y), caption=f"{y} {i['item']}") for y,i in mine])
        return
    if data == "flow_skip":
        flow = d["pending_flow"].get(uid, {}); flow[flow.get("step","")] = None
        await advance_flow(update, context, d, flow); return
    if ":" not in data: return
    action, yab = data.split(":", 1)
    if action == "cat":
        flow = {"step": "item", "category": yab}; d["pending_flow"][uid] = flow; save(d)
        await q.message.reply_text("What did you lose?"); return
    if action == "lang":
        register(d, user)["lang"] = yab; save(d); await q.message.reply_text("Language saved."); return
    if action == "colour":
        register(d, user)["qr_color"] = yab; save(d); await q.message.reply_text("QR colour saved."); return
    if action == "quiz":
        qi, choice = map(int, yab.split(":")); correct = QUIZ[qi][2] == choice
        if correct: register(d, user)["points"] = register(d, user).get("points",0) + 1
        save(d); await q.message.reply_text("Correct ⭐" if correct else "Wrong. Try quiz again."); return
    if action == "dup_old":
        item = d["items"].get(yab); d["pending_flow"].pop(uid, None); save(d)
        await q.message.reply_text("Use old QR:"); await send_qr(update, context, yab, item); return
    if action == "dup_new":
        flow = d["pending_flow"].get(uid, {}); flow["step"] = "secret"; save(d)
        await ask_skip(q.message, "Secret detail only owner knows? Example scratch on back. Type it or Skip."); return
    if action == "public_yes" or action == "public_no":
        flow = d["pending_flow"].get(uid, {}); flow["public"] = action == "public_yes"; flow["step"] = "photo"; save(d)
        await ask_skip(q.message, "Send photo of item (private) or Skip."); return

    item = d["items"].get(yab)
    if action == "item": await item_detail(q.message, yab, user.id); return
    if not item and action != "undo": await q.message.reply_text("Item not found."); return
    if action == "qr_btn": await send_qr(update, context, yab, item); return
    if action == "rename":
        d["pending_action"][uid] = f"rename:{yab}"; save(d); await q.message.reply_text("Type new item name."); return
    if action == "transfer":
        d["pending_action"][uid] = f"transfer:{yab}"; save(d); await q.message.reply_text("Type new owner's Telegram ID."); return
    if action == "coowner":
        d["pending_action"][uid] = f"coowner:{yab}"; save(d); await q.message.reply_text("Type co-owner Telegram ID."); return
    if action == "toggle_safe":
        item["status"] = "Safe" if item["status"] != "Safe" else "Lost"; save(d); await q.message.reply_text(f"{yab} now {item['status']}"); return
    if action == "toggle_public":
        item["public"] = not item.get("public"); save(d); await q.message.reply_text(f"{yab} public = {item['public']}"); return
    if action == "delete":
        d["trash"][yab] = {**item, "deleted_at": time.time()}; del d["items"][yab]; log(d, f"{user.id} deleted {yab}"); save(d)
        kb = InlineKeyboardMarkup([[InlineKeyboardButton("Undo", callback_data=f"undo:{yab}")]])
        await q.message.reply_text(f"{yab} deleted. In trash 7 days.", reply_markup=kb); return
    if action == "undo":
        if yab in d["trash"]:
            d["items"][yab] = d["trash"].pop(yab); save(d); await q.message.reply_text(f"{yab} restored.")
        return
    if action == "newcode_btn": await make_newcode(update, context, yab); return
    if action == "meetup":
        await q.message.reply_text("Safe meetup: security post, reception, busy public place. Don't meet alone in hidden place."); return
    if action == "returned":
        finder = item.get("finder_id"); item["status"] = "Returned"
        if finder:
            fu = d["users"].setdefault(str(finder), {"points":0}); fu["points"] = fu.get("points",0) + 1
        for x in [str(item.get("owner_id")), str(finder)]: d["relay"].pop(x, None)
        save(d); await q.message.reply_text(f"{yab} marked Returned. Thank you!")
        if finder:
            try: await context.bot.send_message(finder, f"Thank you! {item['item']} ({yab}) returned. You earned 1 Good Guy point ⭐")
            except: pass
        return

    finder_id, owner_id = item.get("finder_id"), item.get("owner_id")
    if action == "finder_loc":
        d["pending_location"][uid] = yab; save(d)
        kb = ReplyKeyboardMarkup([[KeyboardButton("📍 Share My Location", request_location=True)]], resize_keyboard=True, one_time_keyboard=True)
        await q.message.reply_text("Tap Share My Location, or type nearby landmark.", reply_markup=kb); return
    if action in ("finder_chat", "finder_share"):
        label = "a private chat" if action == "finder_chat" else "share usernames"
        kb = InlineKeyboardMarkup([[InlineKeyboardButton("Approve", callback_data=f"approve_{'chat' if action=='finder_chat' else 'share'}:{yab}"),
                                    InlineKeyboardButton("Decline", callback_data=f"decline:{yab}")]])
        await context.bot.send_message(owner_id, f"Finder of {item['item']} ({yab}) wants {label}. Approve?", reply_markup=kb)
        await q.message.reply_text("Owner asked. Wait for approval."); return
    if action == "finder_photo":
        d["pending_action"][uid] = f"finder_photo:{yab}"; save(d); await q.message.reply_text("Send photo of found item now."); return

    if action in ("share", "chat", "loc"):
        if not finder_id: await q.message.reply_text("No finder yet."); return
        if action == "loc":
            d["pending_location"][str(finder_id)] = yab; save(d)
            kb = ReplyKeyboardMarkup([[KeyboardButton("📍 Share My Location", request_location=True)]], resize_keyboard=True, one_time_keyboard=True)
            await context.bot.send_message(finder_id,
                f"The owner of {item['item']} ({yab}) would like to know where the item is. Share location pin or type landmark; I'll send it only to owner.",
                reply_markup=kb)
            await q.message.reply_text("I've asked finder for location.")
        else:
            label = "share usernames" if action == "share" else "a private chat"
            kb = InlineKeyboardMarkup([[InlineKeyboardButton("Approve", callback_data=f"approve_{action}:{yab}"),
                                        InlineKeyboardButton("Decline", callback_data=f"decline:{yab}")]])
            await context.bot.send_message(finder_id, f"The owner of {item['item']} ({yab}) is asking for {label}. Approve?", reply_markup=kb)
            await q.message.reply_text(f"I've asked finder to approve {label}.")
        return
    if action == "decline":
        await q.message.reply_text("Okay, declined.")
        other = owner_id if user.id == finder_id else finder_id
        if other: await context.bot.send_message(other, "The other person declined that request.")
        return
    if action == "approve_share":
        await q.message.reply_text("Done — usernames shared.")
        ou = "@"+item["owner_username"] if item.get("owner_username") else item.get("owner_name","Owner")
        fu = "@"+item["finder_username"] if item.get("finder_username") else item.get("finder_name","Finder")
        await context.bot.send_message(owner_id, f"Finder username: {fu}")
        await context.bot.send_message(finder_id, f"Owner username: {ou}"); return
    if action == "approve_chat":
        expires = time.time() + 86400
        d["relay"][str(owner_id)] = {"partner_id": finder_id, "yab": yab, "expires": expires}
        d["relay"][str(finder_id)] = {"partner_id": owner_id, "yab": yab, "expires": expires}; save(d)
        msg = (f"✅ Private relay is on for {yab} for 24 hours. Send text, photo or voice here. "
               f"Only one relay per person. Use /stop to end.")
        await context.bot.send_message(owner_id, msg); await context.bot.send_message(finder_id, msg)

async def ask_skip(message, text):
    kb = InlineKeyboardMarkup([[InlineKeyboardButton("Skip", callback_data="flow_skip")]])
    await message.reply_text(text, reply_markup=kb)

async def advance_flow(update, context, d, flow):
    uid = str(update.effective_user.id); step = flow.get("step")
    order = ["secret", "reward", "area", "public", "photo"]
    if step in order:
        nxt = order[order.index(step)+1] if order.index(step)+1 < len(order) else None
        flow["step"] = nxt; d["pending_flow"][uid] = flow; save(d)
        if nxt == "reward": await ask_skip(update.message, "Reward? Example GH₵20. Type it or Skip."); return
        if nxt == "area": await ask_skip(update.message, "General area? Example Ayensu. Type it or Skip."); return
        if nxt == "public":
            kb = InlineKeyboardMarkup([[InlineKeyboardButton("Make Public", callback_data="public_yes"),
                                        InlineKeyboardButton("Keep Private", callback_data="public_no")]])
            await update.message.reply_text("Public missing board? Only item + area + YAB ID shown. No name/phone.", reply_markup=kb); return
        if nxt == "photo": await ask_skip(update.message, "Send photo of item (private) or Skip."); return
    d["pending_flow"].pop(uid, None); save(d)
    await finish_create(update, context, flow)

async def normal_text(update, context):
    await check_reminders(context)
    text = update.message.text.strip(); low = text.lower(); d = load(); user = update.effective_user
    register(d, user); uid = str(user.id)

    if user.id == ADMIN_ID and update.message.reply_to_message:
        target = d["admin_replies"].get(str(update.message.reply_to_message.message_id))
        if target:
            await context.bot.send_message(int(target), f"Admin reply:\n{text}")
            await update.message.reply_text("Sent to user."); return

    flow = d["pending_flow"].get(uid)
    if flow and flow.get("step") == "item":
        flow["item"] = text
        dup = next((y for y,i in d["items"].items() if i.get("owner_id")==user.id and i["item"].lower()==text.lower()), None)
        if dup:
            flow["step"] = "duplicate"; d["pending_flow"][uid] = flow; save(d)
            kb = InlineKeyboardMarkup([[InlineKeyboardButton("Use old QR", callback_data=f"dup_old:{dup}"),
                                        InlineKeyboardButton("Create different", callback_data=f"dup_new:{dup}")]])
            await update.message.reply_text(
                f"You already have {text} ({dup}). Replacing it won't help old sticker. Create a different one instead?", reply_markup=kb); return
        flow["step"] = "secret"; d["pending_flow"][uid] = flow; save(d)
        await ask_skip(update.message, "Secret detail only owner knows? Example scratch on back. Type it or Skip."); return
    if flow and flow.get("step") in ("secret", "reward", "area"):
        flow[flow["step"]] = text; await advance_flow(update, context, d, flow); return
    if flow and flow.get("step") == "photo":
        await update.message.reply_text("Send photo or tap Skip."); return

    action = d["pending_action"].pop(uid, None)
    if action:
        save(d)
        if action == "found": await finder_report(update, context, text.upper()); return
        if action == "set_trusted":
            try: register(d, user)["trusted_id"] = int(text); save(d); await update.message.reply_text("Trusted person saved.")
            except: await update.message.reply_text("Type ID number only.")
            return
        if action == "set_alert":
            register(d, user)["alert_area"] = text; save(d); await update.message.reply_text(f"Area alerts on for {text}"); return
        if action == "contact_admin":
            msg = await context.bot.send_message(ADMIN_ID, f"📩 Contact Admin from {user.first_name} ({user.id}):\n{text}\nReply to this message to answer.")
            d = load(); d["admin_replies"][str(msg.message_id)] = uid; save(d)
            await update.message.reply_text("Sent to admin."); return
        if ":" in action:
            kind, yab = action.split(":",1); d = load(); item = d["items"].get(yab)
            if item and kind == "rename": item["item"] = text; save(d); await update.message.reply_text("Renamed.")
            elif item and kind in ("transfer", "coowner"):
                try:
                    tid = int(text)
                    if kind == "transfer": item["owner_id"] = tid
                    else: item.setdefault("coowners", []).append(tid)
                    save(d); await update.message.reply_text("Done. Same QR still works.")
                except: await update.message.reply_text("Type ID number only.")
            return

    parts = text.split(); cmd = parts[0].lower() if parts else ""; context.args = parts[1:]
    if low in ("hi","hello","hey","start"): await start(update, context); return
    if cmd == "help": await help_cmd(update, context); return
    if cmd == "issue": await issue(update, context); return
    if cmd == "claim": await claim(update, context); return
    if cmd == "qr": await qr(update, context); return
    if cmd == "nfc":
        yab = parts[1].upper() if len(parts)>1 else "YAB-001"
        await update.message.reply_text(f"Write this link inside NFC tag:\nhttps://t.me/LOSTANDF0UND111bot?start={yab}"); return
    if cmd == "list": await list_items(update, context); return
    if low == "my items": await my_items(update, context); return
    if cmd == "public": await public_board(update, context, " ".join(parts[1:])); return
    if cmd == "profile": await profile(update, context); return
    if cmd == "search":
        q = " ".join(parts[1:]).lower()
        rows = [f"{y} {i['item']} {i['status']}" for y,i in d["items"].items()
                if i.get("owner_id")==user.id and q in i["item"].lower()]
        await update.message.reply_text("\n".join(rows) if rows else "Not found in your items."); return
    if cmd == "myid": await myid(update, context); return
    if cmd == "stop": await stop(update, context); return
    if cmd == "stats": await stats(update, context); return
    if cmd == "backup": await backup(update, context); return
    if cmd == "newcode": await newcode(update, context); return
    if cmd == "log" and is_admin(d, user.id):
        await update.message.reply_text("\n".join(d["log"][-30:]) or "Log empty."); return
    if cmd in ("addadmin","removeadmin") and user.id == ADMIN_ID and len(parts)>1:
        try:
            tid = int(parts[1])
            if cmd == "addadmin" and tid not in d["admins"]: d["admins"].append(tid)
            if cmd == "removeadmin" and tid in d["admins"]: d["admins"].remove(tid)
            log(d, f"{user.id} {cmd} {tid}"); save(d); await update.message.reply_text("Done.")
        except: await update.message.reply_text("Type ID number.")
        return
    if cmd == "announce" and is_admin(d, user.id):
        msg = " ".join(parts[1:])
        for x in list(d["users"].keys()):
            try: await context.bot.send_message(int(x), f"📢 Announcement:\n{msg}")
            except: pass
        await update.message.reply_text("Announcement sent."); return
    if cmd == "rate" and is_admin(d, user.id) and len(parts)>1:
        try: d["rate_usd_ghs"] = float(parts[-1]); save(d); await update.message.reply_text(f"Rate saved: 1 dollar = {d['rate_usd_ghs']} cedis")
        except: pass
        return
    if re.fullmatch(r"YAB-\d+", text.upper()): await finder_report(update, context, text.upper()); return

    if uid in d["pending_location"]:
        yab = d["pending_location"].pop(uid); item = d["items"].get(yab); save(d)
        if item and item.get("owner_id"):
            await context.bot.send_message(item["owner_id"], f"📍 Finder location for {item['item']} ({yab}):\n{text}")
            await update.message.reply_text("Done — location sent only to owner.")
        return

    relay = d["relay"].get(uid)
    if relay and time.time() < relay["expires"]:
        item = d["items"].get(relay["yab"], {})
        await context.bot.send_message(relay["partner_id"], f"📩 Message about {item.get('item','item')} ({relay['yab']}) via YAB:\n{text}")
        await update.message.reply_text("✅ Message sent privately through YAB."); return

    if low == "time": await update.message.reply_text(datetime.now(timezone.utc).strftime("Ghana time: %I:%M %p")); return
    if low == "date": await update.message.reply_text(datetime.now(timezone.utc).strftime("Today: %A, %d %B %Y")); return
    if low == "joke": await update.message.reply_text(random.choice(JOKES)); return
    if low == "fact": await update.message.reply_text(random.choice(FACTS)); return
    if low == "coin": await update.message.reply_text(random.choice(["Heads 🪙","Tails 🪙"])); return
    if low == "dice": await update.message.reply_text(f"🎲 {random.randint(1,6)}"); return
    if low == "password":
        await update.message.reply_text("".join(random.choices(string.ascii_letters+string.digits+"!@#$", k=14))); return
    if low == "quiz":
        qi = random.randrange(len(QUIZ)); q, opts, _ = QUIZ[qi]
        kb = InlineKeyboardMarkup([[InlineKeyboardButton(o, callback_data=f"quiz:{qi}:{n}")] for n,o in enumerate(opts)])
        await update.message.reply_text(q, reply_markup=kb); return
    if low.startswith("meaning of "):
        w = low.replace("meaning of ","").strip()
        await update.message.reply_text(DICTIONARY.get(w, "I don't know that word yet.")); return
    if low.startswith("translate "):
        w = low.replace("translate ","").strip()
        await update.message.reply_text(TRANSLATE.get(w, "I don't know that translation yet.")); return
    for k,v in FORMULAS.items():
        if k in low: await update.message.reply_text(v); return
    m = re.match(r"([\d\.]+)\s*(km|miles|kg|pounds)\s+to\s+(km|miles|kg|pounds)", low)
    if m:
        n, a, b = float(m.group(1)), m.group(2), m.group(3)
        conv = {("km","miles"):0.621371, ("miles","km"):1.60934, ("kg","pounds"):2.20462, ("pounds","kg"):0.453592}
        await update.message.reply_text(f"{n} {a} = {round(n*conv.get((a,b),1),4)} {b}"); return
    m = re.match(r"([\d\.]+)\s*(dollars|usd)\s+to\s+(cedis|ghs)", low)
    if m:
        await update.message.reply_text(f"{m.group(1)} dollars = {round(float(m.group(1))*d['rate_usd_ghs'],2)} cedis"); return
    m = re.match(r"([\d\.]+)\s*(cedis|ghs)\s+to\s+(dollars|usd)", low)
    if m:
        await update.message.reply_text(f"{m.group(1)} cedis = {round(float(m.group(1))/d['rate_usd_ghs'],2)} dollars"); return

    maths_text = low.replace("what is", "").replace("calculate", "").replace("?", "").strip()
    result = calculate(maths_text)
    if result is not None: await update.message.reply_text(f"{maths_text} = {result}"); return
    for keywords, answer in KNOWLEDGE:
        if any(k in low for k in keywords): await update.message.reply_text(answer); return

    # --- Simple message understanding ---
    def last_item():
        mine = [(y, i) for y, i in d["items"].items()
                if i.get("owner_id") == user.id or i.get("issuer_id") == user.id]
        if mine: return mine[-1]
        if d["items"] and user.id == ADMIN_ID: return list(d["items"].items())[-1]
        return (None, None)

    if any(p in low for p in ["how are you", "how far", "what's up", "whats up"]):
        await update.message.reply_text("I'm fine 😄 Lost something or found something?", reply_markup=main_menu()); return
    if any(p in low for p in ["thank you", "thanks", "medaase"]):
        await update.message.reply_text("You're welcome 😄"); return
    if any(p in low for p in ["who are you", "your name", "what are you"]):
        await update.message.reply_text("I'm YAB, the Lost and Found bot. I help owners and finders connect safely."); return
    if low in ("bye", "goodbye", "see you"):
        await update.message.reply_text("Bye 👋"); return

    if any(p in low for p in ["give it to my friend", "give to my friend", "give it to friend",
                              "transfer", "send it to my friend", "for my friend", "my friend should claim"]):
        yab, item = last_item()
        if not yab:
            await update.message.reply_text("Which item? Type the YAB ID first, like YAB-001"); return
        if item.get("owner_id") == user.id:
            d["pending_action"][uid] = f"transfer:{yab}"; save(d)
            await update.message.reply_text(
                f"Okay, transfer {item['item']} ({yab}) to your friend.\n"
                f"Tell your friend to open me and type: myid\nThen type his ID number here."); return
        if not item.get("owner_id"):
            code = make_code()
            item["claim_code"] = code; item["code_expires"] = time.time() + 3600; item["expiry_warned"] = False; save(d)
            await update.message.reply_text(
                f"Okay. {item['item']} ({yab}) has no owner yet, so your friend should claim it himself.\n\n"
                f"Forward only this to your friend privately:\n"
                f"Open https://t.me/LOSTANDF0UND111bot then send:\nclaim {yab} {code}\n\n"
                f"Code works 1 hour. Don't post it public."); return
        await update.message.reply_text(f"{yab} already has an owner."); return

    if low.startswith("i lost ") or low.startswith("lost my "):
        name = text[7:].strip() if low.startswith("i lost ") else text[8:].strip()
        context.args = name.split(); await issue(update, context); return
    if any(p in low for p in ["i found something", "i found an item", "found something"]):
        d["pending_action"][uid] = "found"; save(d)
        await update.message.reply_text("Type the YAB ID on the sticker, like YAB-001"); return
    if any(p in low for p in ["show my items", "my things", "what did i register", "show my item"]):
        await my_items(update, context); return
    if any(p in low for p in ["qr code", "sticker", "show qr", "send qr"]):
        yab, item = last_item()
        if yab: await send_qr(update, context, yab, item)
        else: await update.message.reply_text("Type: qr YAB-001")
        return
    if any(p in low for p in ["delete it", "remove it", "delete my item"]):
        yab, item = last_item()
        if yab:
            kb = InlineKeyboardMarkup([[InlineKeyboardButton("Yes, delete", callback_data=f"delete:{yab}")]])
            await update.message.reply_text(f"Delete {item['item']} ({yab})?", reply_markup=kb)
        return
    if any(p in low for p in ["i got it back", "i have it back", "item returned"]):
        yab, item = last_item()
        if yab:
            kb = InlineKeyboardMarkup([[InlineKeyboardButton("I Got It Back", callback_data=f"returned:{yab}")]])
            await update.message.reply_text(f"Mark {item['item']} ({yab}) as returned?", reply_markup=kb)
        return
    if "make it public" in low or "make public" in low:
        yab, item = last_item()
        if yab: item["public"] = True; save(d); await update.message.reply_text(f"{yab} is now public. Only item + area shown.")
        return
    if "make it private" in low or "keep private" in low:
        yab, item = last_item()
        if yab: item["public"] = False; save(d); await update.message.reply_text(f"{yab} is now private.")
        return

    await update.message.reply_text("Hey there\nLost something or found something?\nAsk me science, business, IT, maths, quiz, joke or fact.",
        reply_markup=main_menu())

async def relay_location(update, context):
    d = load(); uid = str(update.effective_user.id); loc = update.message.location
    if uid in d["pending_location"]:
        yab = d["pending_location"].pop(uid); item = d["items"].get(yab); save(d)
        if item and item.get("owner_id"):
            await context.bot.send_location(item["owner_id"], loc.latitude, loc.longitude)
            await update.message.reply_text("Done — location sent only to owner.")
        return
    relay = d["relay"].get(uid)
    if relay and time.time() < relay["expires"]:
        await context.bot.send_location(relay["partner_id"], loc.latitude, loc.longitude)
        await update.message.reply_text("✅ Location sent privately through YAB.")

async def photo_handler(update, context):
    d = load(); uid = str(update.effective_user.id); photo_id = update.message.photo[-1].file_id
    flow = d["pending_flow"].get(uid)
    if flow and flow.get("step") == "photo":
        flow["photo_id"] = photo_id; d["pending_flow"].pop(uid, None); save(d)
        await finish_create(update, context, flow); return
    action = d["pending_action"].pop(uid, None)
    if action and action.startswith("finder_photo:"):
        yab = action.split(":",1)[1]; item = d["items"].get(yab); save(d)
        if item and item.get("owner_id"):
            await context.bot.send_photo(item["owner_id"], photo_id, caption=f"Finder photo of {item['item']} ({yab})")
            await update.message.reply_text("Photo sent privately to owner.")
        return
    relay = d["relay"].get(uid)
    if relay and time.time() < relay["expires"]:
        await context.bot.copy_message(relay["partner_id"], update.effective_chat.id, update.message.message_id)
        await update.message.reply_text("✅ Photo sent privately through YAB.")

async def voice_handler(update, context):
    d = load(); relay = d["relay"].get(str(update.effective_user.id))
    if relay and time.time() < relay["expires"]:
        await context.bot.copy_message(relay["partner_id"], update.effective_chat.id, update.message.message_id)
        await update.message.reply_text("✅ Voice sent privately through YAB.")

async def document_handler(update, context):
    d = load()
    if not is_admin(d, update.effective_user.id):
        await update.message.reply_text("Admin only restore."); return
    f = await context.bot.get_file(update.message.document.file_id)
    raw = await f.download_as_bytearray()
    try:
        restored = json.loads(bytes(raw).decode())
        if "items" not in restored: raise ValueError
        save(restored); log(restored, f"{update.effective_user.id} restored backup"); save(restored)
        await update.message.reply_text("✅ Backup restored. YAB numbers same.")
    except:
        await update.message.reply_text("That file is not a YAB backup.")

def main():
    if not BOT_TOKEN: print("ERROR: BOT_TOKEN not set!"); return
    print("YAB Bot starting...")
    threading.Thread(target=lambda: app.run(host="0.0.0.0", port=int(os.getenv("PORT","8080"))), daemon=True).start()
    application = ApplicationBuilder().token(BOT_TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_cmd))
    application.add_handler(CommandHandler("myid", myid))
    application.add_handler(CommandHandler("issue", issue))
    application.add_handler(CommandHandler("qr", qr))
    application.add_handler(CommandHandler("claim", claim))
    application.add_handler(CommandHandler("newcode", newcode))
    application.add_handler(CommandHandler("list", list_items))
    application.add_handler(CommandHandler("stats", stats))
    application.add_handler(CommandHandler("backup", backup))
    application.add_handler(CommandHandler("stop", stop))
    application.add_handler(CallbackQueryHandler(buttons))
    application.add_handler(MessageHandler(filters.LOCATION, relay_location))
    application.add_handler(MessageHandler(filters.PHOTO, photo_handler))
    application.add_handler(MessageHandler(filters.VOICE, voice_handler))
    application.add_handler(MessageHandler(filters.Document.ALL, document_handler))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, normal_text))
    application.run_polling()

if __name__ == "__main__":
    main()
