import os
import traceback

from aiogram import Router
from aiogram.types import ErrorEvent
from loguru import logger

from bot.db.models import Chat, User

router = Router()


@router.error()
async def error_handler(event: ErrorEvent, user: User, chat: Chat):
    exc = event.exception

    tb = traceback.extract_tb(exc.__traceback__)

    root = os.getcwd()

    user_frames = [frame for frame in tb if 'site-packages' not in frame.filename]

    if user_frames:
        last_frame = user_frames[-1]
    else:
        last_frame = tb[-1]

    func = last_frame.name
    line = last_frame.lineno
    code_line = last_frame.line

    if not chat:
        title = user.first_name
        chat_id = user.uid
        chat_type = "Private"
    else:
        title = chat.title
        chat_id = chat.chat_id
        chat_type = "Group"

    filename = os.path.relpath(last_frame.filename, start=root)

    logger.error(
        f"""👤 User:
   ├ 🆔 ID: {user.uid}
   ├ 📛 Name: {user.first_name}
   └ 📝 Username: {user.username or '—'}

💬 Chat:
   ├ 🆔 ID: {chat_id}
   ├ 🏷️ Title: {title}
   └ 💡 Type: {chat_type}

📁 File: {filename}
🔧 Func: {func}
📍 Line: {line}
🧾 Code: {code_line}

❌ Exc: {type(exc).__name__}: {exc}""",
    )