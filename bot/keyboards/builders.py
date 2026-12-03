from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram_i18n import I18nContext

from bot.utils.func import get_time


def lang_markup(id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.row(
        InlineKeyboardButton(text="🇺🇸 English", callback_data=f"choose_lang:en:{id}"),
        InlineKeyboardButton(text="🇷🇺 Русский", callback_data=f"choose_lang:ru:{id}"),
    )

    return builder.as_markup()


def join_game_kb(i18n: I18nContext, game_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.add(
        InlineKeyboardButton(
        text=i18n.get('join_game_button'),
        callback_data=f'join_game:{game_id}',
    ),
    )

    return builder.as_markup()


async def start_kb(i18n: I18nContext, bot: Bot) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    bot_username = (await bot.get_me()).username

    builder.add(
        InlineKeyboardButton(
        text=i18n.get('add_chat_button'),
        url=f't.me/{bot_username}?startgroup=True',
    ),
        InlineKeyboardButton(text=i18n.get("how_to_play_button"), callback_data="coming_soon:"),
    )
    builder.adjust(1, 2)

    return builder.as_markup()


def skip_stage_kb(game_id, i18n: I18nContext):
    builder = InlineKeyboardBuilder()

    builder.add(
        InlineKeyboardButton(
        text=i18n.get('skip_stage_button'),
        callback_data=f"skip_stage:{game_id}",
    ),
    )

    return builder.as_markup()


def voting_markup(
    words: dict[int, str],
    game_id: int,
    uid: int,
    i18n: I18nContext,
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    for player in words:
        builder.row(
            InlineKeyboardButton(
            text=words.get(player),
            callback_data=f"vote_role:{player}:{game_id}",
        ),
        )

    builder.row(
        InlineKeyboardButton(
        text=i18n.get('skip_stage_button'),
        callback_data=f'skip_stage:{game_id}',
    ),
    )

    return builder.as_markup()


def answer_kb(i18n: I18nContext) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.add(
        InlineKeyboardButton(text=i18n.get('yes_button'), callback_data="answer:yes"),
        InlineKeyboardButton(text=i18n.get('no_button'), callback_data="answer:no"),
        InlineKeyboardButton(
            text=i18n.get('does_not_matter_button'),
            callback_data="answer:does_not_matter",
        ),
    )

    builder.adjust(2, 1)

    return builder.as_markup()


def game_questions(game_id: int, i18n: I18nContext) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.add(
        InlineKeyboardButton(
        text=i18n.get('questions_button'),
        callback_data=f"user_questions:show:{game_id}",
    ),
    )

    return builder.as_markup()


def game_question_back(game_id: int, i18n: I18nContext) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.add(
        InlineKeyboardButton(
        text=i18n.get('back_button'),
        callback_data=f"user_questions:back:{game_id}",
    ),
    )

    return builder.as_markup()


def chat_settings(chat_id: int, i18n: I18nContext) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.add(
        InlineKeyboardButton(
            text=i18n.get('language_button'),
            callback_data=f"settings:{chat_id}:language:None",
        ),
        InlineKeyboardButton(
            text=i18n.get('timer_button'),
            callback_data=f"settings:{chat_id}:timer:None",
        ),
        InlineKeyboardButton(
            text=i18n.get('max_quan_button'),
            callback_data=f"settings:{chat_id}:max_quan:None",
        ),
        InlineKeyboardButton(
            text=i18n.get('discussing_stage_button'),
            callback_data=f"settings:{chat_id}:discussing_stage:None",
        ),
        InlineKeyboardButton(
            text=i18n.get('voting_stage_button'),
            callback_data=f"settings:{chat_id}:voting_stage:None",
        ),
        InlineKeyboardButton(
            text=i18n.get('discussing_time_button'),
            callback_data=f"settings:{chat_id}:discussing_time:None",
        ),
        InlineKeyboardButton(
            text=i18n.get('submission_time_button'),
            callback_data=f"settings:{chat_id}:submission_time:None",
        ),
        InlineKeyboardButton(
            text=i18n.get('voting_time_button'),
            callback_data=f"settings:{chat_id}:voting_time:None",
        ),
        InlineKeyboardButton(
            text=i18n.get('max_yes_button'),
            callback_data=f"settings:{chat_id}:max_yes:None",
        ),
    )

    builder.adjust(1, 2, 2, 3, 1)

    return builder.as_markup()


def timer_markup(chat_id: int, what: str, i18n: I18nContext) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.add(
        InlineKeyboardButton(
            text=get_time(30, i18n).replace("<code>", '').replace('</code>', ''),
            callback_data=f"settings:{chat_id}:{what}:30",
        ),
        InlineKeyboardButton(
            text=get_time(60, i18n).replace("<code>", '').replace('</code>', ''),
            callback_data=f"settings:{chat_id}:{what}:60",
        ),
        InlineKeyboardButton(
            text=get_time(90, i18n).replace("<code>", '').replace('</code>', ''),
            callback_data=f"settings:{chat_id}:{what}:90",
        ),
        InlineKeyboardButton(
            text=get_time(120, i18n).replace("<code>", '').replace('</code>', ''),
            callback_data=f"settings:{chat_id}:{what}:120",
        ),
        InlineKeyboardButton(
            text=get_time(150, i18n).replace("<code>", '').replace('</code>', ''),
            callback_data=f"settings:{chat_id}:{what}:150",
        ),
        InlineKeyboardButton(
            text=get_time(180, i18n).replace("<code>", '').replace('</code>', ''),
            callback_data=f"settings:{chat_id}:{what}:180",
        ),
    )
    builder.adjust(2, 2, 2)

    builder.row(
        InlineKeyboardButton(
        text=i18n.get('back_button'),
        callback_data=f'settings:{chat_id}:back:None',
    ),
    )

    return builder.as_markup()


def max_yes_kb(chat_id: int, i18n: I18nContext) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.row(
        InlineKeyboardButton(text='1', callback_data=f"settings:{chat_id}:max_yes_choose:1"),
        InlineKeyboardButton(text='3', callback_data=f"settings:{chat_id}:max_yes_choose:3"),
    )
    builder.row(
        InlineKeyboardButton(
        text=i18n.get('back_button'),
        callback_data=f'settings:{chat_id}:back:None',
    ),
    )

    return builder.as_markup()


def settings_lang_markup(chat_id: int, i18n: I18nContext) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.row(
        InlineKeyboardButton(
        text="🇺🇸 English",
        callback_data=f"settings:{chat_id}:set_language:en",
    ),
        InlineKeyboardButton(
        text="🇷🇺 Русский",
        callback_data=f"settings:{chat_id}:set_language:ru",
    ),
    )
    builder.row(
        InlineKeyboardButton(
        text=i18n.get('back_button'),
        callback_data=f'settings:{chat_id}:back:None',
    ),
    )

    return builder.as_markup()


def top_keyboard(chat_id: int, uid: int, i18n: I18nContext, now: str):
    builder = InlineKeyboardBuilder()

    if now != 'wins':
        builder.add(
            InlineKeyboardButton(
            text=i18n.get('top_button_wins'),
            callback_data=f"top:{chat_id}:wins:{uid}",
        ),
        )
    if now != 'total_games':
        builder.add(
            InlineKeyboardButton(
            text=i18n.get('top_button_total_games'),
            callback_data=f"top:{chat_id}:total_games:{uid}",
        ),
        )
    if now != 'most_questions':
        builder.add(
            InlineKeyboardButton(
            text=i18n.get('top_button_most_questions'),
            callback_data=f"top:{chat_id}:most_questions:{uid}",
        ),
        )
    if now != 'less_questions':
        builder.add(
            InlineKeyboardButton(
            text=i18n.get('top_button_less_questions'),
            callback_data=f"top:{chat_id}:less_questions:{uid}",
        ),
        )

    if now in ['wins', 'total_games']:
        builder.adjust(1, 2)
    if now in ['most_questions', 'less_questions']:
        builder.adjust(2, 1)

    return builder.as_markup()


def user_statistic_keyboard(uid: int, i18n: I18nContext, now: str):
    builder = InlineKeyboardBuilder()
    if now == 'personal':
        builder.add(
            InlineKeyboardButton(
            text=i18n.get('user_chat_statistic_button'),
            callback_data=f"user_statistic:{uid}:chat",
        ),
        )
    else:
        builder.add(
            InlineKeyboardButton(
            text=i18n.get('user_personal_statistic_button'),
            callback_data=f"user_statistic:{uid}:personal",
        ),
        )

    return builder.as_markup()