
from aiogram.enums import ChatType
from aiogram.filters import BaseFilter
from aiogram.types import CallbackQuery, Message


class GroupFilter(BaseFilter):

    async def __call__(self, event: Message | CallbackQuery):
        if event.chat.type in [ChatType.GROUP, ChatType.SUPERGROUP]:
            return True
        else:
            return False