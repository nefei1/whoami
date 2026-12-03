from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject
from aiogram.types import User as TgUser
from aiogram_i18n import I18nContext

from bot.db.models import Database
from bot.utils.func import get_username, replace_entities


class BotBlockedMiddleware(BaseMiddleware):

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        db: Database = data["db"]
        event_user: TgUser | None = data.get("event_from_user")
        if event_user is None:
            return await handler(event, data)

        user = await db.get_user(event_user.id)
        if user is None or not user.bot_blocked:
            return await handler(event, data)

        i18n: I18nContext = data["i18n"]
        username = get_username(event_user.id, event_user.first_name, event_user.username)

        if isinstance(event, Message):
            await event.answer(i18n.get("bot_blocked", username=username))
        elif isinstance(event, CallbackQuery):
            await event.answer(
                i18n.get("bot_blocked", username=replace_entities(username)),
                show_alert=True,
            )

        return None
