
from aiogram.filters import BaseFilter
from aiogram.types import CallbackQuery, Message


class AdminFilter(BaseFilter):

    async def __call__(self, event: Message | CallbackQuery):
        admins = await event.chat.get_administrators()
        admin_uids = [admin.user.id for admin in admins]

        return event.from_user.id in admin_uids