import os, json, random, string, time, threading
from flask import Flask
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, filters

BOT_TOKEN = os.getenv("BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN")
ADMIN_ID = int(os.getenv("BOT_ADMIN_CHAT_ID", "5355266537"))
DATA_FILE = "items.json"

app = Flask(__name__)

@app.route("/")
def home():
    return "YAB Bot is running"

@app.route("/api/healthz")
def healthz():
    return "ok"

def load():
    try:
        with open(DATA_FILE) as f:
            return json.load(f)
    except:
        return {"counter": 0, "items": {}, "relay": {}, "pending_location": {}}

def save(data):
    with open(DATA_FILE, "w") as f:
        json.dump(data, f)

def make_code():
    return "".join(random.choices(string.ascii_uppercase + string.digits, k=6))

def owner_buttons(yab):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("Ask to share usernames", callback_data=f"share:{yab}")],
        [InlineKeyboardButton("Start a private chat", callback_data=f"chat:{yab}")],
        [InlineKeyboardButton("Ask for their location", callback_data=f"loc:{yab}")],
    ])

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    data = load()

    # QR scan: /start YAB-002
    if context.args:
        yab = context.args[0].upper()
        item = data["items"].get(yab)

        if not item:
            await update.message.reply_text(f"{yab} is not in my system yet. Check the sticker number.")
            return

        if item.get("owner_id") == user.id:
            await update.message.reply_text(
                f"You're already linked as the owner of {item['item']} ({yab})."
            )
            return

        if not item.get("owner_id"):
            await update.message.reply_text(
                f"This is {item['item']} ({yab}), but no owner is linked yet.\n"
                f"If it's yours, send:\n/claim {yab} CODE"
            )
            return

        # Finder scanned it
        item["finder_id"] = user.id
        item["finder_name"] = user.first_name
        item["finder_username"] = user.username
        item["status"] = "Found"
        save(data)

        await update.message.reply_text(
            f"Thanks, {user.first_name} — you've reported {item['item']} ({yab}). "
            f"The owner has been notified and can contact you here. Please keep the item safe."
        )

        try:
            await context.bot.send_message(
                chat_id=item["owner_id"],
                text=(
                    f"Good news — someone just reported finding your {item['item']} ({yab}). "
                    f"Use the buttons below to choose how you'd like to get in touch. "
                    f"The finder's details stay private unless they agree to share them."
                ),
                reply_markup=owner_buttons(yab),
            )
        except:
            pass
        return

    await update.message.reply_text(
        "Welcome to YAB Lost & Found.\n\n"
        "Lost something? Send:\n/issue Item Name - Where Lost\n\n"
        "Found a sticker? Scan its QR code.\n"
        "Claim your item:\n/claim YAB-001 CODE"
    )

async def myid(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(f"Your Telegram ID: {update.effective_user.id}")

async def issue(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text(
            "How to use:\n/issue iPhone XR - Science Lecture Hall\n"
            "Type the item name and where you lost it."
        )
        return

    data = load()
    data["counter"] += 1
    yab = f"YAB-{data['counter']:03d}"
    item_name = " ".join(context.args)
    code = make_code()

    data["items"][yab] = {
        "item": item_name,
        "owner_id": None,
        "owner_name": None,
        "owner_username": None,
        "finder_id": None,
        "finder_name": None,
        "finder_username": None,
        "claim_code": code,
        "code_expires": time.time() + 3600,
        "status": "Lost",
    }
    save(data)

    await update.message.reply_text(
        f"✅ Item Reported!\n\n"
        f"🆔 YAB ID: {yab}\n"
        f"📦 Item: {item_name}\n"
        f"🔑 Claim Code: {code}\n\n"
        f"⚠️ Keep this code safe. It expires in 1 hour and can only be used once.\n"
        f"Owner claims it by sending:\n/claim {yab} {code}\n\n"
        f"Print this on your sticker:\n{yab}\n"
        f"https://t.me/LOSTANDF0UND111bot?start={yab}"
    )

async def claim(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) != 2:
        await update.message.reply_text("Use:\n/claim YAB-001 CODE")
        return

    yab, code = context.args[0].upper(), context.args[1].upper()
    data = load()
    item = data["items"].get(yab)
    user = update.effective_user

    if not item:
        await update.message.reply_text(f"{yab} not found.")
        return
    if item.get("owner_id"):
        await update.message.reply_text(f"{yab} is already claimed.")
        return
    if code != item["claim_code"]:
        await update.message.reply_text("Wrong claim code.")
        return
    if time.time() > item["code_expires"]:
        await update.message.reply_text("That code has expired. Ask admin for /newcode " + yab)
        return

    item["owner_id"] = user.id
    item["owner_name"] = user.first_name
    item["owner_username"] = user.username
    item["status"] = "Claimed"
    item["claim_code"] = None
    save(data)

    await update.message.reply_text(
        f"You're all set — {item['item']} ({yab}) is now linked to your Telegram account. "
        f"I'll message you here if someone reports finding it."
    )

async def newcode(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("Admin only.")
        return
    if not context.args:
        await update.message.reply_text("Use:\n/newcode YAB-002")
        return
    yab = context.args[0].upper()
    data = load()
    item = data["items"].get(yab)
    if not item or item.get("owner_id"):
        await update.message.reply_text("Item not found or already claimed.")
        return
    code = make_code()
    item["claim_code"] = code
    item["code_expires"] = time.time() + 3600
    save(data)
    await update.message.reply_text(f"New code for {yab}:\n/claim {yab} {code}\nValid 1 hour.")

async def list_items(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("Admin only.")
        return
    data = load()
    if not data["items"]:
        await update.message.reply_text("No items yet.")
        return
    lines = ["📋 All Items:\n"]
    for yab, item in data["items"].items():
        lines.append(f"{yab} - {item['item']} - {item['status']}")
    await update.message.reply_text("\n".join(lines))

async def unclaim(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("Admin only.")
        return
    if not context.args:
        await update.message.reply_text("Use:\n/unclaim YAB-001")
        return
    yab = context.args[0].upper()
    data = load()
    item = data["items"].get(yab)
    if not item:
        await update.message.reply_text("Item not found.")
        return
    item["owner_id"] = None
    item["status"] = "Lost"
    save(data)
    await update.message.reply_text(f"{yab} put back to Lost. Use /newcode {yab} for a new claim code.")

async def stop(update: Update, context: ContextTypes.DEFAULT_TYPE):
    data = load()
    uid = str(update.effective_user.id)
    partner = data["relay"].pop(uid, None)
    if partner:
        data["relay"].pop(str(partner["partner_id"]), None)
        save(data)
        await update.message.reply_text("Private chat ended.")
        try:
            await context.bot.send_message(partner["partner_id"], "The private chat has ended.")
        except:
            pass
    else:
        await update.message.reply_text("No private chat is active.")

async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    action, yab = query.data.split(":", 1)
    data = load()
    item = data["items"].get(yab)
    if not item:
        await query.message.reply_text("Item not found.")
        return

    finder_id = item.get("finder_id")
    owner_id = item.get("owner_id")

    if action in ("share", "chat", "loc"):
        if not finder_id:
            await query.message.reply_text("No finder yet.")
            return
        if action == "loc":
            data["pending_location"][str(finder_id)] = yab
            save(data)
            await context.bot.send_message(
                finder_id,
                f"The owner of {item['item']} ({yab}) would like to know where the item is. "
                f"Share a location pin or send a nearby landmark; I'll send it only to the owner."
            )
            await query.message.reply_text("I've asked the finder for their location.")
        else:
            label = "share usernames" if action == "share" else "a private chat"
            kb = InlineKeyboardMarkup([[
                InlineKeyboardButton("Approve", callback_data=f"approve_{action}:{yab}"),
                InlineKeyboardButton("Decline", callback_data=f"decline:{yab}"),
            ]])
            await context.bot.send_message(
                finder_id,
                f"The owner of {item['item']} ({yab}) is asking for {label}. Approve?",
                reply_markup=kb,
            )
            await query.message.reply_text(f"I've asked the finder to approve {label}. I'll let you know when they respond.")
        return

    if action == "decline":
        await query.message.reply_text("Okay, declined.")
        if owner_id:
            await context.bot.send_message(owner_id, "The finder declined that request.")
        return

    if action == "approve_share":
        await query.message.reply_text("Done — usernames shared.")
        owner_user = "@" + item["owner_username"] if item.get("owner_username") else item.get("owner_name", "Owner")
        finder_user = "@" + item["finder_username"] if item.get("finder_username") else item.get("finder_name", "Finder")
        await context.bot.send_message(owner_id, f"Finder username: {finder_user}")
        await context.bot.send_message(finder_id, f"Owner username: {owner_user}")
        return

    if action == "approve_chat":
        expires = time.time() + 86400
        data["relay"][str(owner_id)] = {"partner_id": finder_id, "yab": yab, "expires": expires}
        data["relay"][str(finder_id)] = {"partner_id": owner_id, "yab": yab, "expires": expires}
        save(data)
        msg = (
            f"Your private chat for {yab} is ready for 24 hours. Send messages here and "
            f"I'll pass them along without sharing your contact details. Send /stop to end."
        )
        await context.bot.send_message(owner_id, msg)
        await context.bot.send_message(finder_id, msg)
        return

async def relay_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    data = load()
    uid = str(update.effective_user.id)

    # Finder sending landmark text after location request
    if uid in data["pending_location"]:
        yab = data["pending_location"].pop(uid)
        item = data["items"].get(yab)
        save(data)
        if item and item.get("owner_id"):
            await context.bot.send_message(
                item["owner_id"],
                f"📍 Finder location for {item['item']} ({yab}):\n{update.message.text}"
            )
            await update.message.reply_text("Done — the location was sent only to the owner.")
        return

    relay = data["relay"].get(uid)
    if relay and time.time() < relay["expires"]:
        await context.bot.send_message(relay["partner_id"], update.message.text)
        await update.message.reply_text("✅ Message sent privately through YAB.")

async def relay_location(update: Update, context: ContextTypes.DEFAULT_TYPE):
    data = load()
    uid = str(update.effective_user.id)
    loc = update.message.location

    if uid in data["pending_location"]:
        yab = data["pending_location"].pop(uid)
        item = data["items"].get(yab)
        save(data)
        if item and item.get("owner_id"):
            await context.bot.send_location(item["owner_id"], loc.latitude, loc.longitude)
            await update.message.reply_text("Done — the location was sent only to the owner.")
        return

    relay = data["relay"].get(uid)
    if relay and time.time() < relay["expires"]:
        await context.bot.send_location(relay["partner_id"], loc.latitude, loc.longitude)
        await update.message.reply_text("✅ Location sent privately through YAB.")

def main():
    if not BOT_TOKEN:
        print("ERROR: BOT_TOKEN not set!")
        return
    print("YAB Bot starting...")
    threading.Thread(
        target=lambda: app.run(host="0.0.0.0", port=int(os.getenv("PORT", "8080"))),
        daemon=True,
    ).start()

    application = ApplicationBuilder().token(BOT_TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("myid", myid))
    application.add_handler(CommandHandler("issue", issue))
    application.add_handler(CommandHandler("claim", claim))
    application.add_handler(CommandHandler("newcode", newcode))
    application.add_handler(CommandHandler("unclaim", unclaim))
    application.add_handler(CommandHandler("list", list_items))
    application.add_handler(CommandHandler("stop", stop))
    application.add_handler(CallbackQueryHandler(buttons))
    application.add_handler(MessageHandler(filters.LOCATION, relay_location))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, relay_text))
    application.run_polling()

if __name__ == "__main__":
    main()
