import os
import time
import threading
import secrets
import string
from flask import Flask, jsonify
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters

BOT_TOKEN = os.environ.get("BOT_TOKEN")
ADMIN_ID = int(os.environ.get("BOT_ADMIN_CHAT_ID", "5355266537"))

app = Flask(__name__)

@app.route("/")
def home():
    return "YAB Bot is running"

@app.route("/api/healthz")
def health():
    return jsonify({"status": "ok", "bot": "YAB Lost and Found"})

def run_flask():
    app.run(host="0.0.0.0", port=8080)

threading.Thread(target=run_flask, daemon=True).start()

items = {}
claim_codes = {}
counter = 0

def gen_code():
    alphabet = string.ascii_uppercase + string.digits
    return ''.join(secrets.choice(alphabet) for _ in range(6))

def gen_item_id():
    global counter
    counter += 1
    return f"YAB-{counter:03d}"

def is_expired(code_info):
    return time.time() > code_info["expires"]

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 Welcome to YAB Lost & Found!\n\n"
        "Lost something? /issue\n"
        "Found something? Send me the YAB ID\n"
        "Claim your item? /claim YAB-001 CODE\n"
        "Your Telegram ID? /myid\n"
        "Unclaim? /unclaim YAB-001\n\n"
        "Example:\n"
        "/issue iPhone XR - Science Lecture Hall"
    )

async def myid(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    await update.message.reply_text(f"Your Telegram ID is:\n{uid}\n\nSend this to the admin if needed.")

async def issue(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text(
            "How to use:\n"
            "/issue iPhone XR - Science Lecture Hall\n\n"
            "Type the item name and where you lost it."
        )
        return
    text = " ".join(context.args)
    item_id = gen_item_id()
    code = gen_code()
    claim_codes[code] = {
        "item_id": item_id,
        "expires": time.time() + 3600
    }
    items[item_id] = {
        "name": text,
        "owner_id": update.effective_user.id,
        "owner_name": update.effective_user.first_name,
        "status": "Lost",
        "code": code
    }
    await update.message.reply_text(
        f"✅ Item Reported!\n\n"
        f"🆔 YAB ID: {item_id}\n"
        f"📦 Item: {text}\n"
        f"🔑 Claim Code: {code}\n\n"
        f"⚠️ Keep this code safe. It expires in 1 hour and can only be used once.\n"
        f"Print this on your sticker:\n"
        f"{item_id}\n\n"
        f"Finder should message this bot with {item_id}"
    )

async def claim(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) < 2:
        await update.message.reply_text(
            "How to claim:\n"
            "/claim YAB-001 CODE\n\n"
            "Example:\n"
            "/claim YAB-001 A1B2C3"
        )
        return
    item_id = context.args[0].upper()
    code = context.args[1].upper()
    if item_id not in items:
        await update.message.reply_text("❌ That YAB ID was not found.")
        return
    if code not in claim_codes:
        await update.message.reply_text("❌ Wrong code or code already used.")
        return
    info = claim_codes[code]
    if info["item_id"] != item_id:
        await update.message.reply_text("❌ That code is not for this YAB ID.")
        return
    if is_expired(info):
        del claim_codes[code]
        await update.message.reply_text("❌ This code has expired (1 hour). Report again with /issue to get a new code.")
        return
    del claim_codes[code]
    items[item_id]["status"] = "Claimed"
    items[item_id]["claimed_by"] = update.effective_user.id
    await update.message.reply_text(
        f"🎉 Claimed!\n\n"
        f"🆔 {item_id}\n"
        f"📦 {items[item_id]['name']}\n\n"
        f"Contact the owner to arrange pickup."
    )
    owner_id = items[item_id]["owner_id"]
    if owner_id != update.effective_user.id:
        try:
            await context.bot.send_message(
                chat_id=owner_id,
                text=f"📢 Someone claimed your item!\n\n🆔 {item_id}\n📦 {items[item_id]['name']}\n👤 Claimed by: {update.effective_user.first_name}"
            )
        except:
            pass

async def unclaim(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Use: /unclaim YAB-001")
        return
    item_id = context.args[0].upper()
    if item_id not in items:
        await update.message.reply_text("❌ Not found.")
        return
    user_id = update.effective_user.id
    if user_id != items[item_id]["owner_id"] and user_id != ADMIN_ID:
        await update.message.reply_text("❌ Only the owner can unclaim this.")
        return
    items[item_id]["status"] = "Lost"
    await update.message.reply_text(f"↩️ {item_id} is now unclaimed / back to Lost.")

async def handle_found(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip().upper()
    if text in items:
        item = items[text]
        await update.message.reply_text(
            f"🔍 Found Item:\n\n"
            f"🆔 {text}\n"
            f"📦 {item['name']}\n"
            f"📌 Status: {item['status']}\n\n"
            f"Please contact the owner through this bot. Send /claim {text} CODE if it is yours."
        )
    else:
        await update.message.reply_text(
            "I didn't understand that.\n\n"
            "Try:\n"
            "/issue iPhone XR - Lecture Hall\n"
            "/claim YAB-001 CODE\n"
            "/myid"
        )

async def list_items(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("❌ Only admin can use /list")
        return
    if not items:
        await update.message.reply_text("No items yet.")
        return
    msg = "📋 All Items:\n\n"
    for iid, it in items.items():
        msg += f"{iid} - {it['name']} - {it['status']}\n"
    await update.message.reply_text(msg)

def main():
    if not BOT_TOKEN:
        print("ERROR: BOT_TOKEN not in Secrets!")
        return
    print("YAB Bot starting...")
    application = ApplicationBuilder().token(BOT_TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("myid", myid))
    application.add_handler(CommandHandler("issue", issue))
    application.add_handler(CommandHandler("claim", claim))
    application.add_handler(CommandHandler("unclaim", unclaim))
    application.add_handler(CommandHandler("list", list_items))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_found))
    application.run_polling()

if __name__ == "__main__":
    main()
