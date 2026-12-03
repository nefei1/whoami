from contextlib import suppress
from datetime import timedelta

from aiogram import Bot, F, Router
from aiogram.enums import ChatType
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandObject
from aiogram.types import CallbackQuery, Message
from aiogram_i18n import I18nContext

from bot.db import Game, User
from bot.db.models import Chat, Database
from bot.filters import GroupFilter
from bot.filters.stage import StageFilter
from bot.keyboards import join_game_kb
from bot.keyboards.builders import (
    answer_kb,
    game_question_back,
    game_questions,
    skip_stage_kb,
    voting_markup,
)
from bot.tasks import game_tasks
from bot.utils.func import get_time, get_username

router = Router()


@router.message(Command('game'), GroupFilter())
async def start_game_cmd(
    m: Message,
    bot: Bot,
    i18n: I18nContext,
    user: User,
    db: Database,
    chat: Chat,
):
    await m.delete()

    active = False if not chat.active_game else chat.active_game.active
    if active:
        await m.answer(i18n.get('game_already_started'))
        return

    game = Game()
    db.session.add(game)

    game.time_to_start = game_tasks.utcnow() + timedelta(seconds=chat.timer)
    chat.active_game = game
    await db.commit()

    game_tasks.schedule_registration(game.id, game.time_to_start)

    time = get_time(chat.timer, i18n)
    game_message = await m.answer(
        i18n.get('join_game', quan=0, max_quan=chat.max_quan, time=time),
        reply_markup=join_game_kb(i18n, game.id),
    )
    await game_message.pin(disable_notification=True)

    game.game_message = game_message.message_id
    await db.commit()


@router.message(Command('start_game'), GroupFilter())
async def force_start_game_cmd(m: Message, db: Database, chat: Chat):
    await m.delete()

    if not chat.active_game or chat.active_game.stage != 'reg':
        return

    game = chat.active_game
    game_tasks.cancel_all_jobs(game.id)

    if game.started:
        await game_tasks.start_round(game.id)
        return

    game.time_to_start = game_tasks.utcnow()
    await db.commit()
    await game_tasks.finish_registration(game.id)


@router.callback_query(F.data.startswith("join_game:"))
async def join_game_call(
    call: CallbackQuery,
    bot: Bot,
    i18n: I18nContext,
    db: Database,
    user: User,
):
    game_id = int(call.data.split(':')[1])

    if user.bot_blocked:
        await call.answer(i18n.get("bot_blocked", username=user.first_name), True)
        return

    if user.game and user.game.active:
        await call.answer(i18n.get("already_joined"), True)
        return

    game = await db.get_game(game_id)
    if not game or not game.active or game.stage != 'reg':
        await call.answer()
        return

    if len(game.players) == 8:
        await call.answer(i18n.get("max_players"), True)
        return

    if user in game.players:
        await call.answer(i18n.get("already_joined"), True)
        return

    user.game = game
    await db.commit()
    await call.answer(i18n.get("you_joined"))

    players = ''
    for index, player in enumerate(game.players, start=1):
        username = get_username(player.uid, player.first_name, player.username)
        players += f"{username}" if index == len(game.players) else f"{username}\n"

    remained = max(0, int((game.time_to_start - game_tasks.utcnow()).total_seconds()))
    time = get_time(remained, i18n)

    with suppress(TelegramBadRequest):
        await bot.edit_message_text(
            text=i18n.get(
                'join_game_reg',
                players=players,
                quan=len(game.players),
                max_quan=game.chat.max_quan,
                time=time,
            ),
            chat_id=call.message.chat.id,
            message_id=game.game_message,
            reply_markup=join_game_kb(i18n, game.id),
        )


@router.message(Command('stop'), GroupFilter())
async def stop_game_cmd(
    m: Message,
    bot: Bot,
    i18n: I18nContext,
    db: Database,
    user: User,
    chat: Chat,
):
    await m.delete()

    active = False if not chat.active_game else chat.active_game.active
    if not active:
        return

    game_id = chat.active_game.id
    game_message = chat.active_game.game_message

    game_tasks.cancel_all_jobs(game_id)

    await db.session.delete(chat.active_game)
    await db.commit()

    with suppress(TelegramBadRequest):
        await bot.delete_message(chat_id=chat.chat_id, message_id=game_message)
    await m.answer(i18n.get('game_stopped'))


@router.message(Command('leave'))
async def leave_game_cmd(m: Message, bot: Bot, i18n: I18nContext, db: Database, user: User):
    await m.delete()

    if not user.game:
        await bot.send_message(user.uid, i18n.get('you_dont_in_game'))
        return

    if user.game.started:
        return

    i18n.locale = user.language
    game = user.game
    user.game = None
    await db.commit()

    await bot.send_message(user.uid, i18n.get('you_left'))

    players = ''
    for index, player in enumerate(game.players, start=1):
        username = get_username(player.uid, player.first_name, player.username)
        players += f"{username}" if index == len(game.players) else f"{username}\n"

    remained = max(0, int((game.time_to_start - game_tasks.utcnow()).total_seconds()))
    time = get_time(remained, i18n)

    text = i18n.get(
        'join_game_reg',
        players=players,
        quan=len(game.players),
        max_quan=game.chat.max_quan,
        time=time,
    ) if game.players else i18n.get(
        'join_game',
        quan=len(game.players),
        max_quan=game.chat.max_quan,
        time=time,
    )

    i18n.locale = game.chat.language
    with suppress(TelegramBadRequest):
        await bot.edit_message_text(
            text,
            chat_id=game.chat_id,
            message_id=game.game_message,
            reply_markup=join_game_kb(i18n, game.id),
        )


@router.callback_query(F.data.startswith('skip_stage:'))
async def skip_stage_call(
    call: CallbackQuery,
    bot: Bot,
    i18n: I18nContext,
    db: Database,
    user: User,
    chat: Chat,
):
    game = user.game
    if not game or not game.id == int(call.data.split(':')[1]):
        await call.answer()
        return

    if user.uid in game.skip:
        await call.answer(i18n.get('you_already_skipped'), True)
        return

    guessing_player = await db.get_user(game.guessing_player)
    other_players = [await db.get_user(uid) for uid in game.other_players]

    if game.stage == 'discuss':
        game.skip.append(user.uid)
        await db.commit()
        for recipient in other_players:
            locale = recipient.language or game.chat.language
            remaining = game_tasks.remaining_time(
                game.discussion_end,
                game.chat.discussing_time,
                locale,
            )
            recipient_i18n = game_tasks._LocaleWrap(locale)
            with suppress(TelegramBadRequest):
                await bot.edit_message_text(
                    text=game_tasks.translate(
                        locale,
                        'discuss_about_word',
                        player=get_username(
                            guessing_player.uid,
                            guessing_player.first_name,
                            guessing_player.username,
                        ),
                        need_to_skip=game.need_to_skip,
                        skipped=len(game.skip),
                        time=remaining,
                    ),
                    chat_id=recipient.uid,
                    message_id=game.role_message[recipient.uid],
                    reply_markup=skip_stage_kb(game.id, recipient_i18n),
                )
        if len(game.skip) >= game.need_to_skip:
            game_tasks.cancel_all_jobs(game.id)
            await game_tasks.end_discuss_stage(game.id)
        return

    if game.stage == 'submission':
        if not game.suggested_roles:
            await call.answer(i18n.get('cannot_skip_submission_stage_without_roles'), True)
            return

        game.skip.append(user.uid)
        await db.commit()
        roles = set(game.suggested_roles.values())
        suggested = ', '.join(roles)

        for recipient in other_players:
            locale = recipient.language or game.chat.language
            recipient_i18n = game_tasks._LocaleWrap(locale)
            remaining = game_tasks.remaining_time(
                game.submission_end,
                game.chat.submission_time,
                locale,
            )
            suggested_text = game_tasks.translate(locale, 'suggested', br='\n\n', roles=suggested)
            role = game.suggested_roles.get(recipient.uid)
            role_text = game_tasks.translate(locale, 'role', role=role, br='\n') if role else ''
            with suppress(TelegramBadRequest):
                await bot.edit_message_text(
                    text=game_tasks.translate(
                        locale,
                        'suggest_role',
                        player=get_username(
                            guessing_player.uid,
                            guessing_player.first_name,
                            guessing_player.username,
                        ),
                        need_to_skip=game.need_to_skip,
                        skipped=len(game.skip),
                        time=remaining,
                        suggested=suggested_text,
                        role=role_text,
                        br='\n',
                    ),
                    chat_id=recipient.uid,
                    message_id=game.role_message[recipient.uid],
                    reply_markup=skip_stage_kb(game.id, recipient_i18n),
                )
        if len(game.skip) >= game.need_to_skip:
            game_tasks.cancel_all_jobs(game.id)
            await game_tasks.end_submission_stage(game.id)
        return

    if game.stage == 'vote':
        if not game.votes:
            await call.answer(i18n.get('cannot_skip_voting_stage_without_votes'), True)
            return

        game.skip.append(user.uid)
        await call.answer()
        await db.commit()
        for recipient in other_players:
            locale = recipient.language or game.chat.language
            recipient_i18n = game_tasks._LocaleWrap(locale)
            remaining = game_tasks.remaining_time(game.voting_end, game.chat.voting_time, locale)
            recipient_role = game.suggested_roles.get(game.votes.get(recipient.uid))
            vote_text = game_tasks.translate(
                locale,
                'vote',
                vote=recipient_role,
                br='\n\n',
            ) if recipient_role else ''
            with suppress(TelegramBadRequest):
                await bot.edit_message_text(
                    text=game_tasks.translate(
                        locale,
                        'vote_word',
                        player=get_username(
                            guessing_player.uid,
                            guessing_player.first_name,
                            guessing_player.username,
                        ),
                        need_to_skip=game.need_to_skip,
                        skipped=len(game.skip),
                        time=remaining,
                        vote=vote_text,
                    ),
                    chat_id=recipient.uid,
                    message_id=game.role_message[recipient.uid],
                    reply_markup=voting_markup(
                        game.suggested_roles,
                        game.id,
                        recipient.uid,
                        recipient_i18n,
                    ),
                )
        if len(game.skip) >= game.need_to_skip:
            game_tasks.cancel_all_jobs(game.id)
            await game_tasks.end_vote_stage(game.id)


@router.message(StageFilter("submission"), F.reply_to_message, F.chat.type == ChatType.PRIVATE)
async def player_submitted_role(
    m: Message,
    bot: Bot,
    i18n: I18nContext,
    db: Database,
    chat: Chat,
    user: User,
):
    players = user.game.other_players
    if m.from_user.id not in players:
        return

    game = user.game
    replied = m.reply_to_message
    if replied.message_id != game.role_message.get(user.uid):
        return

    is_first_submission = not game.suggested_roles
    if is_first_submission:
        game.submission_end = game_tasks.utcnow() + timedelta(seconds=game.chat.submission_time)

    game.suggested_roles[user.uid] = m.text
    guessing_player = await db.get_user(game.guessing_player)
    await db.commit()

    if is_first_submission:
        game_tasks.schedule_submission_timeout(game.id, game.submission_end)

    roles = set(game.suggested_roles.values())
    suggested = '\n'.join(roles)
    for uid in players:
        recipient = await db.get_user(uid)
        locale = recipient.language or game.chat.language
        recipient_i18n = game_tasks._LocaleWrap(locale)
        remaining = game_tasks.remaining_time(
            game.submission_end,
            game.chat.submission_time,
            locale,
        )
        suggested_text = game_tasks.translate(locale, 'suggested', br='\n\n', roles=suggested)
        role = game.suggested_roles.get(uid)
        role_text = game_tasks.translate(locale, 'role', role=role, br='\n') if role else ''
        with suppress(TelegramBadRequest):
            await bot.edit_message_text(
                text=game_tasks.translate(
                    locale,
                    'suggest_role',
                    player=get_username(
                        guessing_player.uid,
                        guessing_player.first_name,
                        guessing_player.username,
                    ),
                    need_to_skip=game.need_to_skip,
                    skipped=len(game.skip),
                    time=remaining,
                    suggested=suggested_text,
                    role=role_text,
                    br='\n',
                ),
                chat_id=uid,
                message_id=game.role_message[uid],
                reply_markup=skip_stage_kb(game.id, recipient_i18n),
            )


@router.message(StageFilter('discuss', 'submission', 'play'), F.chat.type == ChatType.PRIVATE)
async def player_message(m: Message, user: User):
    players = user.game.other_players
    other_players = [p for p in players if p != m.from_user.id]

    if m.from_user.id in players:
        for player in other_players:
            await m.forward(chat_id=player)


@router.callback_query(StageFilter('vote'), F.data.startswith('vote_role:'))
async def vote_role_call(
    call: CallbackQuery,
    bot: Bot,
    i18n: I18nContext,
    db: Database,
    user: User,
    chat: Chat,
):
    data = call.data.split(":")
    vote = int(data[1])

    game = user.game
    guessing_player = await db.get_user(game.guessing_player)

    if game.id != int(data[2]) or game.stage != 'vote':
        await call.answer()
        return

    is_first_vote = not game.votes
    if user.uid not in game.already_voted:
        game.votes[user.uid] = vote
        game.already_voted.append(user.uid)
    elif game.votes.get(user.uid) != vote:
        game.votes[user.uid] = vote
    else:
        await call.answer(i18n.get("you_already_voted_it"))
        return

    vote_role = game.suggested_roles.get(vote)
    if is_first_vote:
        game.voting_end = game_tasks.utcnow() + timedelta(seconds=game.chat.voting_time)
    await db.commit()

    if is_first_vote:
        game_tasks.schedule_vote_timeout(game.id, game.voting_end)

    await call.answer(i18n.get('you_voted', vote=vote_role))
    for recipient_uid in game.other_players:
        recipient = await db.get_user(recipient_uid)
        locale = recipient.language or game.chat.language
        recipient_i18n = game_tasks._LocaleWrap(locale)
        remaining = game_tasks.remaining_time(game.voting_end, game.chat.voting_time, locale)
        recipient_role = game.suggested_roles.get(game.votes.get(recipient_uid))
        vote_text = game_tasks.translate(
            locale,
            'vote',
            vote=recipient_role,
            br='\n\n',
        ) if recipient_role else ''
        with suppress(TelegramBadRequest):
            await bot.edit_message_text(
                text=game_tasks.translate(
                    locale,
                    'vote_word',
                    player=get_username(
                        guessing_player.uid,
                        guessing_player.first_name,
                        guessing_player.username,
                    ),
                    need_to_skip=game.need_to_skip,
                    skipped=len(game.skip),
                    time=remaining,
                    vote=vote_text,
                ),
                chat_id=recipient_uid,
                message_id=game.role_message[recipient_uid],
                reply_markup=voting_markup(
                    game.suggested_roles,
                    game.id,
                    recipient_uid,
                    recipient_i18n,
                ),
            )

    if len(game.already_voted) >= len(game.other_players):
        game_tasks.cancel_all_jobs(game.id)
        await game_tasks.end_vote_stage(game.id)


@router.callback_query(F.data.startswith("user_questions:"))
async def user_question_call(
    call: CallbackQuery,
    i18n: I18nContext,
    db: Database,
    chat: Chat,
    user: User,
):
    action = call.data.split(':')[1]
    id = int(call.data.split(':')[2])

    if id != user.game.id or user.game.stage == 'ended':
        await call.answer(i18n.get('game_ended_answer', True))
        return

    if action == 'show':
        if user.game.questions:
            questions = ''
            for question in user.game.questions[user.uid]:
                questions += f"<code>{question}</code> \u2014 <code>{i18n.get(f'{user.game.questions[user.uid].get(question)}_answer')}</code>\n\n"

            await call.answer()
            await call.message.edit_text(
                i18n.get("user_questions", questions=questions),
                reply_markup=game_question_back(user.game.id, i18n),
            )
        else:
            await call.answer(i18n.get('not_questions'))

    elif action == "back":
        roles = ''
        game = await db.get_game(user.game.id)
        for p in game.players:
            if user.uid != p.uid:
                roles += f'{get_username(p.uid, p.first_name, p.username)} \u2014 <code>{user.game.words[p.uid]}</code>\n'
            else:
                roles += f"{get_username(p.uid, p.first_name, p.username)} \u2014 <code>***</code>\n"

        await call.answer()
        await call.message.edit_text(
            i18n.get('all_words_hidden', roles=roles),
            reply_markup=game_questions(user.game.id, i18n),
        )


@router.message(StageFilter('play'), F.reply_to_message, GroupFilter())
async def question_handler(
    m: Message,
    bot: Bot,
    i18n: I18nContext,
    db: Database,
    user: User,
    chat: Chat,
):
    game = chat.active_game
    if not game.active:
        return
    if game.game_message != m.reply_to_message.message_id:
        return
    if user.uid != game.role_players[game.index]:
        return

    ask_message = await m.answer(
        text=i18n.get(
        'question_message',
        player=get_username(user.uid, user.first_name, user.username),
        question=m.text.capitalize(),
    ),
        reply_markup=answer_kb(i18n),
    )
    await ask_message.pin(disable_notification=True)

    game.question_message = ask_message.message_id
    game.now_question = m.text.capitalize()
    game.questions.setdefault(user.uid, {})[m.text.capitalize()] = 'none'
    game.now_questions[game.now_question] = 'none'

    await db.commit()


@router.callback_query(StageFilter('play'), F.data.startswith('answer:'))
async def answer_question_call(
    call: CallbackQuery,
    bot: Bot,
    i18n: I18nContext,
    db: Database,
    chat: Chat,
):
    game = chat.active_game
    if not game.active:
        await call.answer()
        return

    data = call.data.split(':')
    answer = data[1]
    player = await db.get_user(game.role_players[game.index])

    last_players = [await db.get_user(uid) for uid in game.role_players]
    last_players_text = ''
    for index, p in enumerate(last_players, start=1):
        username = get_username(p.uid, p.first_name, p.username)
        last_players_text += f"{username}" if index == len(game.role_players) else f"{username}\n"

    if call.from_user.id not in [p.uid for p in game.players]:
        return
    if player.uid == call.from_user.id:
        await call.answer()
        return

    if answer == "yes":
        questions = game.questions[player.uid]
        questions[game.now_question] = 'yes'
        game.now_questions[game.now_question] = 'yes'
        game.questions[player.uid] = questions
        await db.commit()

        if len(game.role_players) == 1:
            with suppress(TelegramBadRequest):
                await bot.edit_message_text(
                    chat_id=chat.chat_id,
                    message_id=game.question_message,
                    text=i18n.get(
                    'question_answer',
                    player=get_username(player.uid, player.first_name, player.username),
                    question=game.now_question,
                    answer=i18n.get('yes_answer'),
                ),
                )
                await bot.unpin_chat_message(chat_id=chat.chat_id, message_id=game.question_message)
            return

        with suppress(TelegramBadRequest):
            await bot.edit_message_text(
                chat_id=chat.chat_id,
                message_id=game.question_message,
                text=i18n.get(
                'question_answer',
                player=get_username(player.uid, player.first_name, player.username),
                question=game.now_question,
                answer=i18n.get('yes_answer'),
            ),
            )
            await bot.unpin_chat_message(chat_id=chat.chat_id, message_id=game.question_message)

        if game.yes_answers == chat.max_yes:
            game.index = 0 if game.index + 1 == len(game.role_players) else game.index + 1
            game.now_questions.clear()

            with suppress(TelegramBadRequest):
                await bot.edit_message_text(
                    chat_id=chat.chat_id,
                    message_id=game.game_message,
                    text=i18n.get(
                    'ask_question_player',
                    player=get_username(player.uid, player.first_name, player.username),
                    now=chat.max_yes,
                    max=chat.max_yes,
                    last_players=last_players_text,
                ),
                )
                await bot.unpin_chat_message(chat_id=chat.chat_id, message_id=game.game_message)

            next_player = await db.get_user(game.role_players[game.index])
            ask_message = await bot.send_message(
                chat_id=chat.chat_id,
                text=i18n.get(
                'ask_question_player',
                player=get_username(next_player.uid, next_player.first_name, next_player.username),
                now=0,
                max=chat.max_yes,
                last_players=last_players_text,
            ),
            )
            await ask_message.pin(True)

            game.game_message = ask_message.message_id
            await db.commit()
        else:
            with suppress(TelegramBadRequest):
                await bot.edit_message_text(
                    chat_id=chat.chat_id,
                    message_id=game.game_message,
                    text=i18n.get(
                    'ask_question_player',
                    player=get_username(player.uid, player.first_name, player.username),
                    now=game.yes_answers,
                    max=chat.max_yes,
                    last_players=last_players_text,
                ),
                )

    elif answer == 'no':
        questions = game.questions[player.uid]
        questions[game.now_question] = 'no'
        game.questions[player.uid] = questions

        if len(game.role_players) == 1:
            with suppress(TelegramBadRequest):
                await bot.edit_message_text(
                    chat_id=chat.chat_id,
                    message_id=game.question_message,
                    text=i18n.get(
                    'question_answer',
                    player=get_username(player.uid, player.first_name, player.username),
                    question=game.now_question,
                    answer=i18n.get('yes_answer'),
                ),
                )
                await bot.unpin_chat_message(chat_id=chat.chat_id, message_id=game.question_message)
            return

        game.index = 0 if game.index + 1 == len(game.role_players) else game.index + 1

        with suppress(TelegramBadRequest):
            await bot.edit_message_text(
                chat_id=chat.chat_id,
                message_id=game.question_message,
                text=i18n.get(
                'question_answer',
                player=get_username(player.uid, player.first_name, player.username),
                question=game.now_question,
                answer=i18n.get('no_answer'),
            ),
            )
            await bot.unpin_chat_message(chat_id=chat.chat_id, message_id=game.question_message)
            await bot.unpin_chat_message(chat_id=chat.chat_id, message_id=game.game_message)

        next_player = await db.get_user(game.role_players[game.index])
        ask_message = await bot.send_message(
            chat_id=chat.chat_id,
            text=i18n.get(
            'ask_question_player',
            player=get_username(next_player.uid, next_player.first_name, next_player.username),
            now=0,
            max=chat.max_yes,
            last_players=last_players_text,
        ),
        )
        await ask_message.pin(True)

        game.game_message = ask_message.message_id
        game.now_questions.clear()
        await db.commit()

    elif answer == 'does_not_matter':
        questions = game.questions[player.uid]
        questions[game.now_question] = 'does_not_matter'
        game.questions[player.uid] = questions

        if len(game.role_players) == 1:
            with suppress(TelegramBadRequest):
                await bot.edit_message_text(
                    chat_id=chat.chat_id,
                    message_id=game.question_message,
                    text=i18n.get(
                    'question_answer',
                    player=get_username(player.uid, player.first_name, player.username),
                    question=game.now_question,
                    answer=i18n.get('yes_answer'),
                ),
                )
                await bot.unpin_chat_message(chat_id=chat.chat_id, message_id=game.question_message)
            return

        with suppress(TelegramBadRequest):
            await bot.edit_message_text(
                chat_id=chat.chat_id,
                message_id=game.question_message,
                text=i18n.get(
                'question_answer',
                player=get_username(player.uid, player.first_name, player.username),
                question=game.now_question,
                answer=i18n.get('does_not_matter_answer'),
            ),
            )
            await bot.unpin_chat_message(chat_id=chat.chat_id, message_id=game.question_message)

        await db.commit()


@router.message(StageFilter('play'), Command('iam'), GroupFilter())
async def iam_cmd(
    m: Message,
    bot: Bot,
    command: CommandObject,
    i18n: I18nContext,
    db: Database,
    user: User,
    chat: Chat,
):
    game = chat.active_game
    yo = False
    if not game.active or user.uid not in game.role_players or user.uid != game.role_players[game.index]:
        if game.active and user.uid in game.role_players:
            await m.answer(i18n.get('isnt_your_turn'))
        return

    if not command.args:
        return

    if len(game.role_players) == 1:
        with suppress(TelegramBadRequest):
            await bot.unpin_chat_message(chat_id=chat.chat_id, message_id=game.question_message)

        role = game.words.get(user.uid)
        if role.lower() == command.args.lower():
            game.words.pop(user.uid)
            yo = True
            await m.answer(i18n.get('guessed_right_role', role=command.args.capitalize()))
        else:
            await m.answer(i18n.get('guessed_wrong_role', role=command.args.capitalize()))
            return

    if not yo:
        role = game.words.get(user.uid)
        if role.lower() == command.args.lower():
            if len(game.words) == len(game.players):
                game.winner = user.uid
            game.words.pop(user.uid)
            game.index = game.index if game.index < len(game.role_players) else 0
            await m.answer(i18n.get('guessed_right_role', role=command.args.capitalize()))
        else:
            game.index = 0 if game.index + 1 == len(game.role_players) else game.index + 1
            await m.answer(i18n.get('guessed_wrong_role', role=command.args.capitalize()))

    await db.commit()

    with suppress(TelegramBadRequest):
        await bot.delete_message(chat_id=chat.chat_id, message_id=game.game_message)

    if game.role_players:
        if not yo:
            player = await db.get_user(game.role_players[game.index])
            last_players = [await db.get_user(uid) for uid in game.role_players]
            last_players_text = ''
            for index, p in enumerate(last_players, start=1):
                username = get_username(p.uid, p.first_name, p.username)
                last_players_text += f"{username}" if index == len(game.role_players) else f"{username}\n"

            ask_message = await m.answer(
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
                await bot.unpin_chat_message(chat_id=chat.chat_id, message_id=game.question_message)
    else:
        await game.end_game(m, bot, db, i18n)
