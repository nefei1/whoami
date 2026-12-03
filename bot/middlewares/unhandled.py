from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.dispatcher.event.bases import UNHANDLED
from aiogram.types import TelegramObject, Update
from loguru import logger


class UnhandledMiddleware(BaseMiddleware):

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: Update,
        data: dict[str, Any],
    ):
        res = await handler(event, data)
        if res is UNHANDLED:
            user = data['user']
            chat = data['chat']

            user_t = (
                f"\n\n👤 User:\n   ├ 🆔 ID: {user.uid}"
                f"\n   ├ 📛 Name: {user.first_name}"
                f"\n   └ 📝 Username: {user.username or '—'}"
            )

            if not chat:
                chat_t = ''
            else:
                chat_t = (
                    f"\n\n💬 Chat:\n   ├ 🆔 ID: {chat.chat_id}"
                    f"\n   ├ 🏷️ Title: {chat.title}"
                    f"\n   └ 💡 Type: Group"
                )

            if event.message:
                event_t = f'\n\n🔧 Event: {event.message.text}'
            elif event.callback_query:
                event_t = f'\n\n🔧 Event: {event.callback_query.data}'
            else:
                event_t = ''

            text = f"Uhandled event:{user_t}{chat_t}{event_t}"
            logger.unhandled(text)