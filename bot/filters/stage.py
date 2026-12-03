
from aiogram.filters import BaseFilter
from aiogram.types import CallbackQuery, Message

from bot.db.models import User


class StageFilter(BaseFilter):

    def __init__(self, *stages: str):
        self.stages = stages

    async def __call__(self, event: Message | CallbackQuery, user: User):
        if event.from_user.is_bot:
            return False
        if not user.game:
            return False
        if user.game.stage in self.stages:
            return True
        else:
            return False