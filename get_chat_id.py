from telegram import Update
from telegram.ext import Application, MessageHandler, ContextTypes, filters

BOT_TOKEN = "8605724736:AAEmvHc4_ZVTy7ZnHKxrTpGgiZEUX7EMLow"


async def get_chat_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat

    print("Chat ID:", chat.id)
    print("Chat type:", chat.type)
    print("Chat title:", chat.title)

    await update.message.reply_text(
        f"Chat ID: {chat.id}"
    )


app = Application.builder().token(BOT_TOKEN).build()

app.add_handler(MessageHandler(filters.ALL, get_chat_id))

print("Bot is running...")
app.run_polling()
