from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import Chat as TgChat
from aiogram.types import TelegramObject
from aiogram.types import User as TgUser
from loguru import logger

from bot.db.models import Database


class MainMiddleware(BaseMiddleware):

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ):
        db: Database = data['db']
        event_user: TgUser = data['event_from_user']
        event_chat: TgChat = data['event_chat']

        if not event_user.is_bot:
            uid = event_user.id

            user = await db.get_user(uid)
            if not user:
                language = event_user.language_code if event_user.language_code in ["en", "ru"] else 'en'
                user = await db.create_user(event_user, language=language)
                logger.info(f"User with id {uid} was added")

            else:
                await db.refresh(user, attribute_names=['game'])
                user.first_name = event_user.first_name
                user.username = event_user.username
        else:
            user = None

        chat = await db.get_chat(event_chat.id)
        if chat:
            await db.refresh(chat, ['active_game'])
            chat.title = event_chat.title

        await db.commit()

        data['chat'] = chat
        data['user'] = user

        return await handler(event, data)
        