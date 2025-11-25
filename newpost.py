import asyncio
import time
import sqlite3
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters
)

# 👤 ADMIN CONFIGURATION
OWNER_ID = 7194433458  # Öz owner ID-ňizi goýuň
BOT_TOKEN = "8426456227:AAEBvo_hEsGuuDO3RiY4PnpOwKW9vVh3CeI"  # Öz bot tokeniňizi goýuň

# 🗂️ Session & Scheduling Data
user_sessions = {}
waiting_for = {}
scheduled_posts = []
previous_messages = {}
last_start_message = {}  # Son /start habaryny ýatda saklamak üçin

# 🗄️ Maýlumat bazasy taýýarlamak
def init_db():
    conn = sqlite3.connect('bot_data.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS admins (user_id INTEGER PRIMARY KEY)''')
    c.execute('''CREATE TABLE IF NOT EXISTS assistants (user_id INTEGER PRIMARY KEY)''')
    conn.commit()
    conn.close()

# 👤 Admin barlagy
def is_admin(user_id):
    conn = sqlite3.connect('bot_data.db')
    c = conn.cursor()
    c.execute("SELECT user_id FROM admins WHERE user_id = ?", (user_id,))
    result = c.fetchone()
    conn.close()
    return result is not None or user_id == OWNER_ID

# 👥 Kömekçi barlagy
def is_assistant(user_id):
    conn = sqlite3.connect('bot_data.db')
    c = conn.cursor()
    c.execute("SELECT user_id FROM assistants WHERE user_id = ?", (user_id,))
    result = c.fetchone()
    conn.close()
    return result is not None or user_id == OWNER_ID

# 🔧 Utility: Main Menu Keyboard
def main_menu_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📤 Reklama Goýmаk", callback_data='reklama')],
        [InlineKeyboardButton("📊 Statistika", callback_data='statistika')],
        [InlineKeyboardButton("📂 Postlarym", callback_data='postlarym')]
    ])

# 🚀 START Handler
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    chat_id = update.effective_chat.id

    # Öňki /start habaryny pozmak
    if user_id in last_start_message and last_start_message[user_id].get('chat_id') == chat_id:
        try:
            await context.bot.delete_message(
                chat_id=chat_id,
                message_id=last_start_message[user_id]['message_id']
            )
        except:
            pass

    if is_admin(user_id):
        message = await update.message.reply_text(
            "👋 Hoş geldiňiz! Aşakdaky menýulardan birini saýlaň:",
            reply_markup=main_menu_keyboard()
        )
    else:
        keyboard = [
            [InlineKeyboardButton("ADMIN 🛒", url="https://t.me/stone_tm"),
             InlineKeyboardButton("ADMIN 🛍", url="https://t.me/Old_Supra77")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        message = await update.message.reply_text(
            "❌ Bu boty ulanmak üçin rugsat ýok.\nVIP alyn 💸",
            reply_markup=reply_markup
        )

    # Täze habaryň ID-sini we chat_id-ni ýatda saklamak
    last_start_message[user_id] = {
        'chat_id': chat_id,
        'message_id': message.message_id
    }

# 👑 OVNER Handler
async def adminpanel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if not is_assistant(user_id):
        await update.message.reply_text("❌ Bu panel diňe owner we kömekçiler üçin!")
        return

    keyboard = [
        [InlineKeyboardButton("Komekçi goş", callback_data='add_assistant'),
         InlineKeyboardButton("Komekçi aýyr", callback_data='remove_assistant')],
        [InlineKeyboardButton("Admin goş", callback_data='add_admin'),
         InlineKeyboardButton("Admin aýyr", callback_data='remove_admin')],
        [InlineKeyboardButton("Esasy menýu", callback_data='main_menu')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text("👑 Ovner paneline hoş geldiňiz!", reply_markup=reply_markup)

# 🤖 BUTTON Handler
async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    chat_id = query.message.chat_id

    data = query.data

    if data == 'main_menu':
        if is_admin(user_id):
            await query.edit_message_text(
                "👋 Hoş geldiňiz! Aşakdaky menýulardan birini saýlaň:",
                reply_markup=main_menu_keyboard()
            )
            # Esasy menýu üçin öňki /start habaryny pozmak
            if user_id in last_start_message and last_start_message[user_id].get('chat_id') == chat_id:
                try:
                    await context.bot.delete_message(
                        chat_id=chat_id,
                        message_id=last_start_message[user_id]['message_id']
                    )
                    last_start_message.pop(user_id, None)
                except:
                    pass
        else:
            keyboard = [
                [InlineKeyboardButton("ADMIN 🛒", url="https://t.me/stone_tm"),
                 InlineKeyboardButton("ADMIN 🛍", url="https://t.me/Old_Supra77")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            await query.edit_message_text(
                "❌ Bu boty ulanmak üçin rugsat ýok.\nVIP alyn 💸",
                reply_markup=reply_markup
            )
        return

    if not is_admin(user_id) and data not in ['add_assistant', 'remove_assistant', 'add_admin', 'remove_admin']:
        await query.edit_message_text("❌ Rugsat ýok.")
        return

    if data == 'reklama':
        await query.edit_message_text(
            "📌 Post görnüşini saýlaň:",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("🖼 Surat", callback_data='surat'),
                InlineKeyboardButton("✏ Tekst", callback_data='tekst')
            ]])
        )

    elif data in ['surat', 'tekst']:
        user_sessions[user_id] = {'type': data}
        waiting_for[user_id] = 'photo' if data == 'surat' else 'text'
        prompt = "🖼 Surat ugradyň:" if data == 'surat' else "✍ Tekst giriziň:"
        await query.edit_message_text(prompt)

    elif data == 'statistika':
        kanal_sany = len({p['channel'] for p in scheduled_posts})
        post_sany = len(scheduled_posts)
        await query.edit_message_text(f"📊 Statistika:\n📢 Kanallar: {kanal_sany}\n📬 Postlar: {post_sany}")

    elif data == 'postlarym':
        user_posts = [p for p in scheduled_posts if p['user_id'] == user_id]
        if not user_posts:
            await query.edit_message_text("📭 Siziň postlaryňyz ýok.")
            return
        buttons = [
            [InlineKeyboardButton(
                f"{i+1}) {p['channel']} ({'⏸' if p.get('paused') else '▶'})",
                callback_data=f"post_{i}"
            )] for i, p in enumerate(user_posts)
        ]
        await query.edit_message_text("📂 Postlaryňyz:", reply_markup=InlineKeyboardMarkup(buttons))

    elif data.startswith('post_'):
        idx = int(data.split('_')[1])
        user_posts = [p for p in scheduled_posts if p['user_id'] == user_id]
        if idx >= len(user_posts):
            return
        post = user_posts[idx]
        real_idx = scheduled_posts.index(post)
        ctrl = [
            InlineKeyboardButton("🗑 Poz", callback_data=f"delete_{real_idx}"),
            InlineKeyboardButton(
                "▶ Dowam" if post.get('paused') else "⏸ Duruz",
                callback_data=f"toggle_{real_idx}"
            )
        ]
        await query.edit_message_text(
            f"📤 Kanal: {post['channel']}\n🕒 Minut: {post['minute']}\n📆 Gün: {post['day']}\n📮 Ugradylan: {post['sent_count']}\n🔁 Galyan: {post['max_count']-post['sent_count']}",
            reply_markup=InlineKeyboardMarkup([ctrl])
        )

    elif data.startswith('delete_'):
        idx = int(data.split('_')[1])
        if idx < len(scheduled_posts):
            scheduled_posts.pop(idx)
        await query.edit_message_text("✅ Post pozuldy.")

    elif data.startswith('toggle_'):
        idx = int(data.split('_')[1])
        if idx < len(scheduled_posts):
            scheduled_posts[idx]['paused'] = not scheduled_posts[idx].get('paused', False)
        await query.edit_message_text("🔄 Status üýtgedildi.")

    elif data == 'add_assistant' and user_id == OWNER_ID:
        waiting_for[user_id] = 'add_assistant'
        await query.edit_message_text("👤 Täze kömekçi ID giriziň:")

    elif data == 'remove_assistant' and user_id == OWNER_ID:
        waiting_for[user_id] = 'remove_assistant'
        await query.edit_message_text("🥲 Aýyryljak kömekçi ID giriziň:")

    elif data == 'add_admin':
        waiting_for[user_id] = 'add_admin'
        await query.edit_message_text("👤 Täze admin ID giriziň:")

    elif data == 'remove_admin':
        waiting_for[user_id] = 'remove_admin'
        await query.edit_message_text("🥲 Aýyryljak admin ID giriziň:")

# 💬 MESSAGE Handler
async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id
    if user_id not in waiting_for and not is_admin(user_id):
        return

    step = waiting_for.get(user_id)
    sess = user_sessions.get(user_id, {})

    if step == 'add_assistant' and user_id == OWNER_ID:
        try:
            assistant_id = int(update.message.text)
            conn = sqlite3.connect('bot_data.db')
            c = conn.cursor()
            c.execute("INSERT OR IGNORE INTO assistants (user_id) VALUES (?)", (assistant_id,))
            conn.commit()
            conn.close()
            waiting_for.pop(user_id, None)
            await update.message.reply_text("✅ Kömekçi goşuldy!")
            await adminpanel(update, context)
        except:
            await update.message.reply_text("⚠️ Dogry ID giriziň!")
        return

    elif step == 'remove_assistant' and user_id == OWNER_ID:
        try:
            assistant_id = int(update.message.text)
            conn = sqlite3.connect('bot_data.db')
            c = conn.cursor()
            c.execute("DELETE FROM assistants WHERE user_id = ?", (assistant_id,))
            conn.commit()
            conn.close()
            waiting_for.pop(user_id, None)
            await update.message.reply_text("✅ Kömekçi aýyryldy!")
            await adminpanel(update, context)
        except:
            await update.message.reply_text("⚠️ Dogry ID giriziň!")
        return

    elif step == 'add_admin':
        try:
            admin_id = int(update.message.text)
            conn = sqlite3.connect('bot_data.db')
            c = conn.cursor()
            c.execute("INSERT OR IGNORE INTO admins (user_id) VALUES (?)", (admin_id,))
            conn.commit()
            conn.close()
            waiting_for.pop(user_id, None)
            await update.message.reply_text("✅ Admin goşuldy!")
            await adminpanel(update, context)
        except:
            await update.message.reply_text("⚠️ Dogry ID giriziň!")
        return

    elif step == 'remove_admin':
        try:
            admin_id = int(update.message.text)
            conn = sqlite3.connect('bot_data.db')
            c = conn.cursor()
            c.execute("DELETE FROM admins WHERE user_id = ?", (admin_id,))
            conn.commit()
            conn.close()
            waiting_for.pop(user_id, None)
            await update.message.reply_text("✅ Admin aýyryldy!")
            await adminpanel(update, context)
        except:
            await update.message.reply_text("⚠️ Dogry ID giriziň!")
        return

    elif step == 'photo' and update.message.photo:
        sess['photo'] = update.message.photo[-1].file_id
        waiting_for[user_id] = 'caption'
        await update.message.reply_text("📝 Surata caption giriziň:")

    elif step == 'text':
        sess['text'] = update.message.text
        waiting_for[user_id] = 'minute'
        await update.message.reply_text("🕒 Her näçe minutda ugradylsyn? (mysal: 10)")

    elif step == 'caption':
        sess['caption'] = update.message.text
        waiting_for[user_id] = 'minute'
        await update.message.reply_text("🕒 Her näçe minutda ugradylsyn? (mysal: 10)")

    elif step == 'minute':
        try:
            sess['minute'] = int(update.message.text)
            waiting_for[user_id] = 'day'
            await update.message.reply_text("📅 Näçe gün dowam etsin? (mysal: 2)")
        except:
            await update.message.reply_text("⚠️ Minuty san bilen giriziň!")

    elif step == 'day':
        try:
            sess['day'] = int(update.message.text)
            waiting_for[user_id] = 'channel'
            await update.message.reply_text("📢 Haýsy kanal? (@username görnüşinde)")
        except:
            await update.message.reply_text("⚠️ Günü san bilen giriziň!")

    elif step == 'channel':
        sess['channel'] = update.message.text.strip()
        waiting_for.pop(user_id)

        # Post döretmek
        post = {
            'user_id': user_id,
            'type': sess['type'],
            'minute': sess['minute'],
            'day': sess['day'],
            'channel': sess['channel'],
            'next_time': time.time(),
            'sent_count': 0,
            'max_count': (sess['day'] * 24 * 60) // sess['minute']
        }
        if sess['type'] == 'surat':
            post['photo'], post['caption'] = sess['photo'], sess['caption']
        else:
            post['text'] = sess['text']
        scheduled_posts.append(post)
        await update.message.reply_text("✅ Post goşuldy, awtomat goýulýar.")

# ⏰ SCHEDULER
async def scheduler(app):
    while True:
        now = time.time()
        for post in scheduled_posts:
            if post.get('paused') or post['sent_count'] >= post['max_count']:
                continue
            if now >= post['next_time']:
                try:
                    if post['channel'] in previous_messages:
                        try:
                            await app.bot.delete_message(post['channel'], previous_messages[post['channel']])
                        except:
                            pass

                    if post['type'] == 'surat':
                        msg = await app.bot.send_photo(post['channel'], post['photo'], caption=post['caption'])
                    else:
                        msg = await app.bot.send_message(post['channel'], post['text'])

                    previous_messages[post['channel']] = msg.message_id
                    post['sent_count'] += 1
                    post['next_time'] = now + post['minute'] * 60
                except Exception as e:
                    print(f"Ugradyp bolmady: {e}")
        await asyncio.sleep(30)

# ✅ MAIN START
async def main():
    init_db()
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("adminpanel", adminpanel))
    app.add_handler(CallbackQueryHandler(button_handler))
    app.add_handler(MessageHandler(filters.TEXT | filters.PHOTO, message_handler))
    asyncio.create_task(scheduler(app))
    print("🤖 Bot işläp başlady...")
    await app.run_polling()

if __name__ == "__main__":
    import asyncio
    import nest_asyncio
    nest_asyncio.apply()
    asyncio.get_event_loop().run_until_complete(main())