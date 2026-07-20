from typing import Any, Callable, Dict, Awaitable

from aiogram import BaseMiddleware, Bot
from aiogram.types import TelegramObject, User as TgUser, Chat as TgChat, Message, CallbackQuery
from aiogram_i18n import I18nContext
from loguru import logger

from src.db.models import Database
from src.utils import get_username
from src.utils.func import replace_entities

class BanMiddleware(BaseMiddleware):

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any]
    ):
        db: Database = data['db']
        event_user: TgUser = data['event_from_user']
        event_chat: TgChat = data['event_chat']
        i18n: I18nContext = data['i18n']

        user = await db.get_user(event_user.id)
        if user:
            if user.banned_bot:
                if isinstance(event, Message):
                    await event.answer(i18n.get('banned_bot', username=get_username(event_user.id, event_user.first_name, event_user.username)))
                elif isinstance(event, CallbackQuery):
                    await event.answer(i18n.get('banned_bot', username=replace_entities(get_username(event_user.id, event_user.first_name, event_user.username))), True)            
                return 

        return await handler(event, data)