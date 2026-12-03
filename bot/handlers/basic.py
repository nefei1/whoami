import asyncio
from contextlib import suppress

from aiogram import Bot, F, Router
from aiogram.enums import ChatType, ContentType
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import (
    JOIN_TRANSITION,
    KICKED,
    MEMBER,
    ChatMemberUpdatedFilter,
    Command,
)
from aiogram.types import CallbackQuery, ChatMemberUpdated, Message
from aiogram_i18n import I18nContext
from loguru import logger

from bot.db import Database, User
from bot.db.models import Chat
from bot.keyboards import lang_markup
from bot.keyboards.builders import game_questions, settings_lang_markup, start_kb
from bot.settings import Settings
from bot.utils.func import get_username

router = Router()


@router.message(Command('start'))
async def start_cmd(m: Message, bot: Bot, i18n: I18nContext, user: User):
    if m.chat.type == ChatType.PRIVATE:
        uid = m.from_user.id

        if not user.choosen_language:
            markup = lang_markup(uid)

            await m.answer(text=i18n.get("choose_lang"), reply_markup=markup)
            await asyncio.sleep(3)
            await m.answer(text=i18n.get("start"), reply_markup=await start_kb(i18n, bot))
        else:
            await m.answer(text=i18n.get("start"), reply_markup=await start_kb(i18n, bot))
    else:
        await m.answer(text=i18n.get("start"), reply_markup=await start_kb(i18n, bot))


@router.my_chat_member(
    ChatMemberUpdatedFilter(member_status_changed=JOIN_TRANSITION),
    F.from_user.id != F.chat.id,
)
async def added_chat(event: ChatMemberUpdated, bot: Bot, i18n: I18nContext, db: Database):
    if not await db.get_chat(event.chat.id):
        chat = await db.create_chat(event.chat)
        user = await db.get_user(event.from_user.id)

        language = "Русский" if chat.language == 'ru' else "English"

        await bot.send_message(
            chat_id=user.uid,
            text=i18n.get("choose_lang_settings", now=language, locale=user.language),
            reply_markup=settings_lang_markup(chat.chat_id, i18n),
        )
        await event.answer(i18n.get('start'))


@router.my_chat_member(
    ChatMemberUpdatedFilter(member_status_changed=KICKED),
    F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}),
)


async def bot_removed_from_chat(
    event: ChatMemberUpdated,
    bot: Bot,
    db: Database,
    i18n: I18nContext,
    chat: Chat,
):
    user = await db.get_user(event.from_user.id)
    if user is None:
        return

    if user.game:
        game = user.game

        if game.stage == 'reg':
            game.players.remove(user)
            await bot.send_message(chat_id=chat.chat_id, text=i18n.get('bot_banned_then_left'))
        if game.stage in ['submission', 'guess', 'vote', 'discuss']:
            game.players.remove(user)
            game.role_message.pop(user.uid, None)
            if user.uid in game.words:
                game.words.pop(user.uid)
            game.suggested_roles.clear()
            game.submission_end = None
            game.voting_end = None
            game.discussion_end = None

            other_players = [p for i, p in enumerate(game.players) if i != game.index]

            if game.index >= len(game.players):
                game.stage = 'play'
                game.index = 0
                roles = ''
                for player in game.players:
                    if game.guessing_player != player.uid:
                        roles += f'{get_username(player.uid, player.first_name, player.username)} \u2014 <code>{game.words[player.uid]}</code>\n'
                    else:
                        roles += f"{get_username(player.uid, player.first_name, player.username)} \u2014 <code>***</code>\n"
                await bot.send_message(
                    chat_id=game.guessing_player,
                    text=i18n.get('all_words_hidden', roles=roles),
                )
                for i, player in enumerate(other_players):
                    roles = ''
                    for p in game.players:
                        if player.uid != p.uid:
                            roles += f'{get_username(p.uid, p.first_name, p.username)} \u2014 <code>{game.words[p.uid]}</code>\n'
                        else:
                            roles += f"{get_username(p.uid, p.first_name, p.username)} \u2014 <code>***</code>\n"
                    await bot.unpin_chat_message(
                        chat_id=player.uid,
                        message_id=game.role_message[player.uid],
                    )
                    await bot.send_message(
                        chat_id=player.uid,
                        text=i18n.get('all_words_hidden', roles=roles),
                        reply_markup=game_questions(game.id, i18n),
                    )

                await bot.delete_message(chat_id=game.chat_id, message_id=game.game_message)
                await bot.send_message(
                    chat_id=game.chat_id,
                    text=i18n.get('roles_hidden_game_started'),
                )

                ask_player = await db.get_user(game.role_players[0])
                game.roles = game.words

                last_players = [await db.get_user(uid) for uid in game.role_players]
                last_players_text = ''
                for index, p in enumerate(last_players, start=1):
                    username = get_username(p.uid, p.first_name, p.username)
                    last_players_text += f"{username}" if index == len(game.role_players) else f"{username}\n"

                ask_message = await bot.send_message(
                    chat_id=game.chat_id,
                    text=i18n.get(
                    "ask_question_player",
                    player=get_username(ask_player.uid, ask_player.first_name, ask_player.username),
                    now=0,
                    max=chat.max_yes,
                    last_players=last_players_text,
                ),
                )
                await ask_message.pin(disable_notification=True)
                game.game_message = ask_message.message_id
                await db.commit()
            else:
                next_player = game.players[game.index]
                game.role_message.clear()
                await db.commit()
                await asyncio.sleep(1)
        if game.stage == 'play':
            if game.role_players:
                game.words.pop(user.uid, None)
                role_players = game.role_players
                game.index = 0 if game.index + 1 == len(role_players) else game.index + 1
                if user.uid in game.questions:
                    game.questions.pop(user.uid)
                player = await db.get_user(role_players[game.index])

                last_players = [await db.get_user(uid) for uid in role_players]
                last_players_text = ''
                for index, p in enumerate(last_players, start=1):
                    username = get_username(p.uid, p.first_name, p.username)
                    last_players_text += f"{username}" if index == len(role_players) else f"{username}\n"

                ask_message = await event.answer(
                    i18n.get(
                    'ask_question_player',
                    player=get_username(player.uid, player.first_name, player.username),
                    now=0,
                    max=chat.max_yes,
                    last_players=last_players_text,
                ),
                )
                await ask_message.pin(True)

                game.game_message = ask_message.message_id
                game.now_questions.clear()
                await db.commit()

                with suppress(TelegramBadRequest):
                    await bot.unpin_chat_message(
                        chat_id=chat.chat_id,
                        message_id=game.question_message,
                    )
            else:
                await game.end_game(event, bot, db, i18n)

        await db.commit()


@router.my_chat_member(
    ChatMemberUpdatedFilter(member_status_changed=KICKED),
    F.chat.type == ChatType.PRIVATE,
)


async def user_blocked_bot(event: ChatMemberUpdated, db: Database):
    user = await db.get_user(event.chat.id)
    if user is None:
        return

    user.bot_blocked = True
    await db.commit()


@router.my_chat_member(
    ChatMemberUpdatedFilter(member_status_changed=MEMBER),
    F.chat.type == ChatType.PRIVATE,
)


async def user_unblocked_bot(event: ChatMemberUpdated, db: Database):
    user = await db.get_user(event.chat.id)
    if user is None:
        return

    user.bot_blocked = False
    await db.commit()


@router.message(Command('language'))
async def language_cmd(m: Message, i18n: I18nContext):
    if m.chat.type == ChatType.PRIVATE:
        uid = m.from_user.id

        markup = lang_markup(uid)

        await m.answer(text=i18n.get("choose_lang"), reply_markup=markup)


@router.callback_query(F.data.startswith("choose_lang:"))
async def choose_lang_callback(call: CallbackQuery, bot: Bot, i18n: I18nContext, db: Database):
    lang = call.data.split(":")[1]
    id = int(call.data.split(':')[2])

    user = await db.get_user(id)
    choosen_language = user.choosen_language
    if not choosen_language:
        user.choosen_language = True
    user.language = lang
    markup = lang_markup(id)

    await db.commit()

    i18n.locale = lang

    with suppress(TelegramBadRequest):
        await call.message.edit_text(i18n.get("choose_lang"), reply_markup=markup)
    await call.answer(i18n.get("choosen_lang", lang=lang))


@router.message(
    F.content_type.in_(
    [ContentType.PINNED_MESSAGE, ContentType.NEW_CHAT_MEMBERS, ContentType.LEFT_CHAT_MEMBER],
),
)
@router.message(F.pinned_message)
async def delete_service_message(m: Message, settings: Settings):
    if m.from_user.id == settings.bot_id:
        await m.delete()


@router.callback_query(F.data.startswith('coming_soon:'))
async def coming_soon_call(call: CallbackQuery, i18n: I18nContext):
    await call.answer(i18n.get('coming_soon'), True)


@router.message(Command('blocked'))
async def check_blocked(m: Message, db: Database, user: User, settings: Settings):
    if user.uid != settings.developer_id:
        return

    users = await db.get_users()
    blocked = [user for user in users if user.bot_blocked]

    await m.answer(
        f"<b>Пользователей в базе: <code>{len(users)}</code>\n"
        f"Заблокировали бота: <code>{len(blocked)}</code></b>",
    )


@router.message(Command('q'), F.reply_to_message)
async def e(m: Message):
    for i in m.reply_to_message:
        logger.debug(i)