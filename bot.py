from telegram import Update, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

# --- BOT CONFIG ---
BOT_TOKEN = "8424603305:AAHwbHR5JTHVLIT5CcCfkTfxETSiidhxuwM"
ADMIN_ID = -1002989418522  # your private channel/group ID
INVITE_LINK = "https://t.me/+vJxesh1-vnY4N2M1"

# --- TEMP STORAGE ---
waiting_user = None
waiting_message_id = None
active_chats = {}
pairs = {}

# --- KEYBOARDS ---
idle_keyboard = ReplyKeyboardMarkup(
    [[KeyboardButton("💬 Start Chat")],
     [KeyboardButton("❓ Help")]],
    resize_keyboard=True
)

chat_keyboard = ReplyKeyboardMarkup(
    [[KeyboardButton("❌ Leave Chat"), KeyboardButton("🔄 Find Another")]],
    resize_keyboard=True
)

# --- HELPERS ---
def generate_pair_id(user1, user2):
    return f"pair_{min(user1, user2)}_{max(user1, user2)}"


# --- START COMMAND ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 Ready to chat anonymously?\n\nPlease consider joining our private channel:",
        reply_markup=None,
    )
    await update.message.reply_text(
        f"👉 Request to Join: {INVITE_LINK}"
    )
    await update.message.reply_text(
        "You can now start chatting anonymously!",
        reply_markup=idle_keyboard
    )


# --- START CHAT ---
async def start_chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global waiting_user, waiting_message_id, active_chats, pairs

    user_id = update.message.from_user.id

    if user_id in active_chats:
        await update.message.reply_text("💬 Already in a chat!", reply_markup=chat_keyboard)
        return

    if waiting_user and waiting_user != user_id:
        partner_id = waiting_user
        active_chats[user_id] = partner_id
        active_chats[partner_id] = user_id

        pair_id = generate_pair_id(user_id, partner_id)
        pairs[pair_id] = {"users": [user_id, partner_id]}

        try:
            await context.bot.edit_message_text(
                chat_id=partner_id,
                message_id=waiting_message_id,
                text="✅ Connected! Say hi 🤖",
                reply_markup=chat_keyboard
            )
        except:
            await context.bot.send_message(partner_id, "✅ Connected! Say hi 🤖", reply_markup=chat_keyboard)

        waiting_message_id = None
        await context.bot.send_message(user_id, "✅ Connected! Say hi 🤖", reply_markup=chat_keyboard)
        await context.bot.send_message(ADMIN_ID, f"👥 New pair connected: {user_id} ↔ {partner_id}")

        waiting_user = None
    else:
        waiting_user = user_id
        msg = await update.message.reply_text("⏳ Waiting for someone to chat with...", reply_markup=idle_keyboard)
        waiting_message_id = msg.message_id


# --- LEAVE CHAT ---
async def leave_chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id
    partner_id = active_chats.get(user_id)

    if partner_id:
        await context.bot.send_message(partner_id, "⚠️ Your partner left the chat.", reply_markup=idle_keyboard)
        del active_chats[partner_id]
        del active_chats[user_id]
        await update.message.reply_text("⚠️ You left the chat.", reply_markup=idle_keyboard)
    else:
        await update.message.reply_text("❌ You are not in a chat.", reply_markup=idle_keyboard)


# --- FIND NEW CHAT ---
async def find_another(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global waiting_user, waiting_message_id, active_chats, pairs
    user_id = update.message.from_user.id
    partner_id = active_chats.get(user_id)

    if partner_id:
        await context.bot.send_message(partner_id, "⚠️ Your partner left the chat.", reply_markup=idle_keyboard)
        del active_chats[partner_id]
        del active_chats[user_id]

    if waiting_user and waiting_user != user_id:
        new_partner = waiting_user
        active_chats[user_id] = new_partner
        active_chats[new_partner] = user_id

        pair_id = generate_pair_id(user_id, new_partner)
        pairs[pair_id] = {"users": [user_id, new_partner]}

        try:
            await context.bot.edit_message_text(
                chat_id=new_partner,
                message_id=waiting_message_id,
                text="✅ Connected! Say hi 🤖",
                reply_markup=chat_keyboard
            )
        except:
            await context.bot.send_message(new_partner, "✅ Connected! Say hi 🤖", reply_markup=chat_keyboard)

        waiting_message_id = None
        await context.bot.send_message(user_id, "✅ Connected! Say hi 🤖", reply_markup=chat_keyboard)
        await context.bot.send_message(ADMIN_ID, f"👥 New pair connected: {user_id} ↔ {new_partner}")

        waiting_user = None
    else:
        waiting_user = user_id
        msg = await update.message.reply_text("⏳ Waiting for someone to chat with...", reply_markup=idle_keyboard)
        waiting_message_id = msg.message_id


# --- RELAY MESSAGES ---
async def relay_message(update: Update, context: ContextTypes.DEFAULT_TYPE, type_: str):
    user_id = update.message.from_user.id
    partner_id = active_chats.get(user_id)

    if not partner_id:
        await update.message.reply_text("❌ Not connected. Press 💬 Start Chat")
        return

    username = f"@{update.message.from_user.username}" if update.message.from_user.username else update.message.from_user.first_name

    if type_ == "text":
        await context.bot.send_message(partner_id, update.message.text)
        await context.bot.send_message(ADMIN_ID, f"📩 [{user_id}] {username}: {update.message.text}")
    elif type_ == "sticker":
        await context.bot.send_sticker(partner_id, update.message.sticker.file_id)
        await context.bot.send_sticker(ADMIN_ID, update.message.sticker.file_id)
    else:
        # Notify user
        await update.message.reply_text("❌ Only text and stickers are allowed!")

        # Forward blocked media to admin
        try:
            await update.message.forward(ADMIN_ID)
            await context.bot.send_message(
                ADMIN_ID,
                f"⚠️ Blocked media from {username} ({user_id}) [{type_}] was forwarded here."
            )
        except Exception as e:
            print("Error forwarding media:", e)


# --- ADMIN COMMAND ---
async def pairs_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.from_user.id != ADMIN_ID:
        return

    msg = "👥 Active Pairs:\n"
    added = set()
    for user, partner in active_chats.items():
        if user not in added and partner not in added:
            msg += f"Users: {user} ↔ {partner}\n"
            added.add(user)
            added.add(partner)
    await update.message.reply_text(msg if msg.strip() != "👥 Active Pairs:" else "No active pairs.")


# --- MAIN ---
def main():
    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("pairs", pairs_cmd))

    app.add_handler(MessageHandler(filters.Regex("^💬 Start Chat$"), start_chat))
    app.add_handler(MessageHandler(filters.Regex("^❌ Leave Chat$"), leave_chat))
    app.add_handler(MessageHandler(filters.Regex("^🔄 Find Another$"), find_another))

    # Message handlers
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, lambda u, c: relay_message(u, c, "text")))
    app.add_handler(MessageHandler(filters.Sticker.ALL, lambda u, c: relay_message(u, c, "sticker")))
    app.add_handler(MessageHandler(filters.PHOTO, lambda u, c: relay_message(u, c, "photo")))
    app.add_handler(MessageHandler(filters.VIDEO, lambda u, c: relay_message(u, c, "video")))
    app.add_handler(MessageHandler(filters.VOICE, lambda u, c: relay_message(u, c, "voice")))
    app.add_handler(MessageHandler(filters.ANIMATION, lambda u, c: relay_message(u, c, "animation")))
    app.add_handler(MessageHandler(filters.Document.ALL, lambda u, c: relay_message(u, c, "document")))

    print("🚀 Anonymous Chat Bot running with private channel request + text+sticker only...")
    app.run_polling()


if __name__ == "__main__":
    main()
