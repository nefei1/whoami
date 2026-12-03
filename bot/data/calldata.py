from typing import Any

from aiogram.filters.callback_data import CallbackData


class SettingsData(CallbackData, prefix='settings'):
    id: int
    setting: str

    arg: Any


class TopData(CallbackData, prefix='top'):
    id: int
    top: str

    uid: int