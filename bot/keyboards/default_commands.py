from aiogram import Bot
from aiogram.types import (
    BotCommand,
    BotCommandScopeAllChatAdministrators,
    BotCommandScopeAllGroupChats,
    BotCommandScopeAllPrivateChats,
)

user_commands = {
    "en": {
        '/start': 'Start message',
        '/leave': "🚪 Leave game before start",
        '/language': "🗣 Choose language",
        },
    "ru": {
        "/start": "Начальное сообщение",
        '/leave': "🚪 Выйти из игры до ее старта",
        '/language': "🗣 Выбрать язык",
    }
    }

user_chat_commands = {
    "en": {
        "/top": "📊 Chat statistic",
        '/statistic': "🧾 Your statistic",
        '/leave': "Leave game before start",
    },
    'ru': {
        "/top": "📊 Статистика чата",
        '/statistic': "🧾 Ваша личная статистика",
        '/leave': "🚪 Выйти из игры до ее старта",
    }
}

admin_chat_commands = {
    "en": {
        '/game': "📝 Start game registration",
        '/start_game': "🚀 Force start game",
        '/stop': "🛑 Stop game/registration",
        '/leave': "🚪 Leave game before start",
        '/iam': "🎯 Guess your role",
        "/top": "📊 Chat statistic",
        '/statistic': "🧾 Your statistic",
        '/settings': "⚙️ Chat settings",
        },
    "ru": {
        '/game': "📝 Начать регистрацию в игру",
        '/start_game': "🚀 Принудительно запустить игру",
        '/stop': "🛑 Остановить игру/регистрацию",
        '/leave': "🚪 Выйти из игры до ее старта",
        '/iam': "🎯 Угадать вашу роль",
        "/top": "📊 Статистика чата",
        '/statistic': "🧾 Ваша личная статистика",
        '/settings': "⚙️ Chat settings",
    }
    }


async def set_commands(bot: Bot):
    await bot.delete_my_commands()

    await bot.set_my_commands(
        [BotCommand(
            command=command,
            description=description,
        ) for command, description in user_commands['en'].items()],
        scope=BotCommandScopeAllPrivateChats(),
    )
    await bot.set_my_commands(
        [BotCommand(
            command=command,
            description=description,
        ) for command, description in user_commands['ru'].items()],
        scope=BotCommandScopeAllPrivateChats(),
        language_code='ru',
    )

    await bot.set_my_commands(
        [BotCommand(
            command=command,
            description=desc,
        ) for command, desc in user_chat_commands['en'].items()],
        scope=BotCommandScopeAllGroupChats(),
    )
    await bot.set_my_commands(
        [BotCommand(
            command=command,
            description=desc,
        ) for command, desc in user_chat_commands['ru'].items()],
        scope=BotCommandScopeAllGroupChats(),
        language_code='ru',
    )

    await bot.set_my_commands(
        [BotCommand(
            command=command,
            description=desc,
        ) for command, desc in admin_chat_commands['en'].items()],
        scope=BotCommandScopeAllChatAdministrators(),
    )
    await bot.set_my_commands(
        [BotCommand(
            command=command,
            description=desc,
        ) for command, desc in admin_chat_commands['ru'].items()],
        scope=BotCommandScopeAllChatAdministrators(),
        language_code='ru',
    )