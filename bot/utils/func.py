import json
import re

from aiogram_i18n import I18nContext


def get_username(uid: int, first_name: str, username: str | None = None):
    return f"<a href='t.me/{username}'>{first_name}</a>" if username else f"<a href='tg://openmessage?user_id={uid}'>{first_name}</a>"


def get_time(remained: int, i18n: I18nContext) -> str:
    min, sec = divmod(remained, 60)
    return i18n.get(
        'timer_with_min',
        min=min,
        sec=sec,
    ) if min else i18n.get('timer_without_min', sec=sec)


def replace_entities(text: str) -> str:
    pattern = (
        r"</?(?:code|b|i|u|s|tg-spoiler|blockquote)(?:\s+expandable)?\s*>"
        r"|<a\s+href=['\"][^'\"]*['\"]>"
        r"|</a>"
    )
    return re.sub(pattern, "", text)


def custom_log(func):

    def wrapper(*args, **kwargs):
        parts = []
        for arg in args:
            if type(arg) == str:
                parts.append(arg)
                continue
            try:
                parts.append(json.dumps(arg, ensure_ascii=False))
            except Exception:
                parts.append(str(arg))
        message = "\n".join(parts)
        return func(message, **kwargs)
    return wrapper


def format_filter(message):
    if message["level"].name == "ERROR":
        return "\n[<red>{level}</red>]\n\n| Time: <b><green>{time:YYYY-MM-DD HH:mm:ss}</green></b>\n| File-func-line: <cyan>{name}:{function}:</cyan><red>{line}</red>\n<b><red>{message}</red></b>\n{exception}\n"
    elif message["level"].name in ["WARNING", "UNHANDLED", "DEBUG"]:
        return "\n[<yellow>{level}</yellow>]\n\n| Time: <b><green>{time:YYYY-MM-DD HH:mm:ss}</green></b>\n| File-func-line: <cyan>{name}:{function}:</cyan><red>{line}</red>\n<b><yellow>{message}</yellow></b>\n"
    else:
        return "\n[<green>{level}</green>]\n\n| Time: <b><green>{time:YYYY-MM-DD HH:mm:ss}</green></b>\n| File-func-line: <cyan>{name}:{function}:</cyan><red>{line}</red>\n<b><green>{message}</green></b>\n"


def filter_level(record, level):
    return record["level"].name == level
