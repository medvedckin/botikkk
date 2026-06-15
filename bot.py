import asyncio
import os
import random
import logging
from pathlib import Path
from dotenv import load_dotenv

from telegram import Update, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    filters,
    ContextTypes,
)
from openai import OpenAI

load_dotenv()

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
CHAT_ID = os.getenv("CHAT_ID")  # твой chat_id для авто-отправки

PHOTOS_DIR = Path(__file__).parent / "photos"

openrouter_client = OpenAI(
    api_key=OPENROUTER_API_KEY,
    base_url="https://openrouter.ai/api/v1",
)

MAIN_KEYBOARD = ReplyKeyboardMarkup(
    [
        [KeyboardButton("💝 Случайный комплимент")],
        [KeyboardButton("📸 Любимцы")],
    ],
    resize_keyboard=True,
)


async def generate_compliment() -> str:
    loop = asyncio.get_event_loop()
    response = await loop.run_in_executor(None, lambda: openrouter_client.chat.completions.create(
        model="meta-llama/llama-3.3-70b-instruct",
        messages=[
            {
                "role": "system",
                "content": (
                    "Ты романтичный и остроумный помощник. Генерируй нежные, "
                    "тёплые и искренние комплименты для девушки-фронтенд-разработчика Юлии. "
                    "Иногда шути про CSS, JavaScript, React или баги — но мягко и с любовью. "
                    "Комплимент должен быть коротким: 1-3 предложения. Отвечай только на русском."
                    "можешь чуть чуть пошло"
                ),
            },
            {
                "role": "user",
                "content": "Придумай красивый и оригинальный комплимент.",
            },
        ],
        temperature=1.1,
        max_tokens=200,
    ))
    return response.choices[0].message.content.strip()


def get_random_photo() -> Path | None:
    photos = list(PHOTOS_DIR.glob("*.jpg")) + list(PHOTOS_DIR.glob("*.jpeg")) + \
             list(PHOTOS_DIR.glob("*.png")) + list(PHOTOS_DIR.glob("*.webp"))
    return random.choice(photos) if photos else None


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "Привет, солнышко! 🌸\nЯ твой бот-комплиментатор 💕",
        reply_markup=MAIN_KEYBOARD,
    )


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = update.message.text

    if text == "💝 Случайный комплимент":
        await update.message.chat.send_action("typing")
        compliment = await generate_compliment()
        await update.message.reply_text(compliment)

    elif text == "📸 Любимцы":
        photo_path = get_random_photo()
        if photo_path:
            await update.message.chat.send_action("upload_photo")
            with open(photo_path, "rb") as f:
                await update.message.reply_photo(photo=f)
        else:
            await update.message.reply_text(
                "Фотографий пока нет 🥺\nДобавь фото в папку `photos/`",
                parse_mode="Markdown",
            )


async def hourly_send(context: ContextTypes.DEFAULT_TYPE) -> None:
    if not CHAT_ID:
        logger.warning("CHAT_ID не задан, пропускаю авто-отправку")
        return

    compliment = await generate_compliment()
    photo_path = get_random_photo()

    if photo_path:
        with open(photo_path, "rb") as f:
            await context.bot.send_photo(
                chat_id=CHAT_ID,
                photo=f,
                caption=f"💌 {compliment}",
            )
    else:
        await context.bot.send_message(chat_id=CHAT_ID, text=f"💌 {compliment}")


def main() -> None:
    app = Application.builder().token(TELEGRAM_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    job_queue = app.job_queue
    job_queue.run_repeating(hourly_send, interval=3600, first=10)

    logger.info("Бот запущен 🚀")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
