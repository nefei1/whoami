from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message
from aiogram_i18n import I18nContext

from bot.data.calldata import TopData
from bot.db.models import Chat, Database, User
from bot.filters.private import GroupFilter
from bot.keyboards.builders import top_keyboard, user_statistic_keyboard
from bot.utils.func import get_username

router = Router()


@router.message(Command('top'), GroupFilter())
async def top_cmd(m: Message, bot: Bot, i18n: I18nContext, db: Database, chat: Chat, user: User):
    top = chat.statistic.top_wins

    text = ''
    for index, uid in enumerate(top, start=1):
        player = await db.get_user(uid)

        text += f"{index} \u2014 {get_username(player.uid, player.first_name, player.username)} \u2014 {top[uid]}\n"

    await m.answer(
        i18n.get('top_wins', top=text),
        reply_markup=top_keyboard(chat.chat_id, user.uid, i18n, now='wins'),
    )


@router.callback_query(TopData.filter())
async def top_call(
    call: CallbackQuery,
    callback_data: TopData,
    i18n: I18nContext,
    db: Database,
    user: User,
    chat: Chat,
):
    id = callback_data.id
    top = callback_data.top
    uid = callback_data.uid

    if uid != call.from_user.id:
        await call.answer(i18n.get('not_your_button'), True)
        return

    dict_top = chat.statistic.__getattribute__(f"top_{top}")
    text = ''
    for index, uid in enumerate(dict_top, start=1):
        player = await db.get_user(uid)

        text += f"{index} \u2014 {get_username(player.uid, player.first_name, player.username)} \u2014 {dict_top[uid]}\n"

    await call.message.edit_text(
        i18n.get(f"top_{top}", top=text),
        reply_markup=top_keyboard(chat.chat_id, user.uid, i18n, top),
    )


@router.message(Command('statistic'))
async def statistic_cmd(m: Message, i18n: I18nContext, db: Database, user: User, chat: Chat):
    wins = user.statistic.wins
    games = user.statistic.games

    most_questions = user.statistic.most_questions
    less_questions = user.statistic.less_questions

    most_questions = most_questions if most_questions or most_questions == 0 else i18n.get('not_available')
    less_questions = less_questions if less_questions or less_questions == 0 else i18n.get("not_available")

    if chat:
        await m.answer(
            i18n.get(
            'user_personal_statistic',
            wins=wins,
            games=games,
            most_questions=most_questions,
            less_questions=less_questions,
        ),
            reply_markup=user_statistic_keyboard(user.uid, i18n, 'personal'),
        )
    else:
        await m.answer(
            i18n.get(
            'user_personal_statistic',
            wins=wins,
            games=games,
            most_questions=most_questions,
            less_questions=less_questions,
        ),
        )


@router.callback_query(F.data.startswith('user_statistic:'))
async def user_statistic_call(
    call: CallbackQuery,
    i18n: I18nContext,
    db: Database,
    user: User,
    chat: Chat,
):
    data = call.data.split(':')

    uid = int(data[1])
    statistic = data[2]

    if uid != call.from_user.id:
        await call.answer(i18n.get('not_your_button'), True)
        return

    if statistic == 'personal':
        wins = user.statistic.wins
        games = user.statistic.games

        most_questions = user.statistic.most_questions
        less_questions = user.statistic.less_questions

        most_questions = most_questions if most_questions or most_questions == 0 else i18n.get(
            'not_available',
        )
        less_questions = less_questions if less_questions or less_questions == 0 else i18n.get(
            "not_available",
        )

        await call.message.edit_text(
            i18n.get(
            'user_personal_statistic',
            wins=wins,
            games=games,
            most_questions=most_questions,
            less_questions=less_questions,
        ),
            reply_markup=user_statistic_keyboard(user.uid, i18n, 'personal'),
        )
    else:
        wins = chat.statistic.wins.get(uid, 0)
        games = chat.statistic.total_games.get(uid, 0)

        most_questions = chat.statistic.most_questions.get(uid, None)
        less_questions = chat.statistic.less_questions.get(uid, None)

        most_questions = most_questions if most_questions or most_questions == 0 else i18n.get(
            'not_available',
        )
        less_questions = less_questions if less_questions or less_questions == 0 else i18n.get(
            "not_available",
        )

        await call.message.edit_text(
            i18n.get(
            'user_chat_statistic',
            wins=wins,
            games=games,
            most_questions=most_questions,
            less_questions=less_questions,
        ),
            reply_markup=user_statistic_keyboard(uid, i18n, 'chat'),
        )
