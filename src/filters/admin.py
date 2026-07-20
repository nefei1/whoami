from typing import Union

from aiogram.filters import BaseFilter
from aiogram.types import Message, CallbackQuery

class AdminFilter(BaseFilter):

    async def __call__(self, event: Union[Message, CallbackQuery]):
        admins = await event.chat.get_administrators()
        admin_uids = [admin.user.id for admin in admins]

        if event.from_user.id in admin_uids:
            return True
        else: False