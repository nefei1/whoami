from typing import Union

from aiogram.types import Message, CallbackQuery
from aiogram.filters import BaseFilter
from aiogram.enums import ChatType

class GroupFilter(BaseFilter):

    async def __call__(self, event: Union[Message, CallbackQuery]):
        if event.chat.type in [ChatType.GROUP, ChatType.SUPERGROUP]:
            return True
        else: 
            return False