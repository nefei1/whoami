import asyncio
import random
from datetime import UTC, datetime, timedelta
from functools import wraps

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest
from apscheduler.jobstores.base import JobLookupError
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from loguru import logger
from sqlalchemy import select

from bot.db.models import Database, Game
from bot.keyboards.builders import game_questions, skip_stage_kb, voting_markup
from bot.utils.func import get_time, get_username

_bot: Bot | None = None
_sessionmaker = None
_i18n_core = None
_scheduler: AsyncIOScheduler | None = None
_game_locks: dict[int, asyncio.Lock] = {}


def utcnow() -> datetime:
    """UTC timestamp stored as naive datetime for existing DB columns."""
    return datetime.now(UTC).replace(tzinfo=None)


def _serialized_game_job(func):
    """Serialize timer/manual completion paths for one game in this process."""

    @wraps(func)
    async def wrapper(game_id: int):
        lock = _game_locks.get(game_id)
        if lock is None:
            lock = _game_locks[game_id] = asyncio.Lock()
        async with lock:
            return await func(game_id)
    return wrapper


def configure(bot: Bot, sessionmaker, i18n_core, scheduler: AsyncIOScheduler) -> None:
    global _bot, _sessionmaker, _i18n_core, _scheduler
    _bot = bot
    _sessionmaker = sessionmaker
    _i18n_core = i18n_core
    _scheduler = scheduler


def _t(locale: str, key: str, **kwargs) -> str:
    return _i18n_core.get(key, locale, **kwargs)


def _player_locale(player, fallback: str) -> str:
    """Return the recipient's language, falling back to the chat language."""
    return player.language or fallback


def translate(locale: str, key: str, **kwargs) -> str:
    """Translate a game message for a specific recipient locale."""
    return _t(locale, key, **kwargs)


def remaining_time(deadline: datetime | None, duration: int, locale: str) -> str:
    """Format remaining stage time; use the configured duration before it starts."""
    remained = max(0, int((deadline - utcnow()).total_seconds())) if deadline else duration
    return get_time(remained, _LocaleWrap(locale))


class _LocaleWrap:
    """get_time() ожидает объект с .get(key, **kwargs) — оборачиваем core под этот интерфейс."""

    def __init__(self, locale: str):
        self.locale = locale

    def get(self, key, **kwargs):
        return _t(self.locale, key, **kwargs)


def _schedule(job_id: str, run_date: datetime, func, *args) -> None:
    _scheduler.add_job(
        func,
        "date",
        run_date=run_date,
        args=args,
        id=job_id,
        replace_existing=True,
        misfire_grace_time=None,
        coalesce=True,
        max_instances=1,
    )


def _cancel(job_id: str) -> None:
    try:
        _scheduler.remove_job(job_id)
    except JobLookupError:
        pass


def _job_id(kind: str, game_id: int) -> str:
    return f"{kind}:{game_id}"


def _players_line(players) -> str:
    text = ""
    for index, player in enumerate(players, start=1):
        username = get_username(player.uid, player.first_name, player.username)
        text += username if index == len(players) else f"{username}, "
    return text


async def _safe_edit(chat_id: int, message_id: int, text: str) -> None:
    try:
        await _bot.edit_message_text(text=text, chat_id=chat_id, message_id=message_id)
    except TelegramBadRequest:
        pass


async def _safe_unpin_delete(chat_id: int, message_id: int) -> None:
    try:
        await _bot.unpin_chat_message(chat_id=chat_id, message_id=message_id)
    except TelegramBadRequest:
        pass
    try:
        await _bot.delete_message(chat_id=chat_id, message_id=message_id)
    except TelegramBadRequest:
        pass




@_serialized_game_job
async def finish_registration(game_id: int) -> None:
    async with _sessionmaker() as session:
        db = Database(session)
        try:
            game = await db.get_game(game_id)
            if game is None or not game.active or game.stage != "reg" or game.started:
                return

            chat = game.chat
            locale = chat.language

            if game.game_message:
                try:
                    await _bot.delete_message(chat.chat_id, game.game_message)
                except TelegramBadRequest:
                    pass

            if len(game.players) <= 1:
                await _abort_registration(db, game, locale)
                return

            players_text = _players_line(game.players)
            game_message = await _bot.send_message(
                chat.chat_id,
                _t(locale, "game_started", players=players_text),
            )
            game.game_message = game_message.message_id
            game.started = True
            await db.commit()

            await start_round(game_id)
        except Exception:
            logger.exception(f"Ошибка при завершении регистрации game_id={game_id}")
            await _recover_after_error(game_id)


async def _abort_registration(db: Database, game: Game, locale: str) -> None:
    """Cancel a registration that does not have enough players."""
    chat_id = game.chat.chat_id
    registration_message_id = game.game_message

    game.chat.active_game = None
    await db.delete(game)

    if registration_message_id:
        await _safe_unpin_delete(chat_id, registration_message_id)

    await _bot.send_message(chat_id, _t(locale, "neu_players_to_start"))


def schedule_registration(game_id: int, run_date: datetime) -> None:
    _schedule(_job_id("reg_end", game_id), run_date, finish_registration, game_id)




async def start_round(game_id: int) -> None:
    """Начинает раунд для следующего игрока (discuss ИЛИ submission)."""
    async with _sessionmaker() as session:
        db = Database(session)
        try:
            game = await db.get_game(game_id)
            if game is None or not game.active:
                return
            if game.stage not in ("reg", "advancing") or (game.stage == "reg" and not game.started):
                return

            chat = game.chat
            locale = chat.language

            players = game.players
            if game.stage == "reg" and len(players) <= 1:
                await _abort_registration(db, game, chat.language)
                return

            index = game.index
            guessing_player = players[index]
            other_players = [p for i, p in enumerate(players) if i != index]

            game.other_players = [p.uid for p in other_players]
            game.guessing_player = guessing_player.uid
            game.index += 1
            game.role_message.clear()

            use_discuss = chat.discussing_stage and len(players) > 2

            if use_discuss:
                game.stage = "discuss"
                game.discussion_end = utcnow() + timedelta(seconds=chat.discussing_time)
                await db.commit()

                for player in other_players:
                    player_locale = _player_locale(player, locale)
                    player_i18n = _LocaleWrap(player_locale)
                    skip_markup = skip_stage_kb(game.id, player_i18n)
                    time_left = get_time(chat.discussing_time, player_i18n)
                    msg = await _bot.send_message(
                        player.uid,
                        _t(
                            player_locale,
                            "discuss_about_word",
                            player=get_username(
                               guessing_player.uid,
                               guessing_player.first_name,
                               guessing_player.username,
                           ),
                            need_to_skip=game.need_to_skip,
                            skipped=0,
                            time=time_left,
                        ),
                        reply_markup=skip_markup,
                    )
                    game.role_message[player.uid] = msg.message_id
                    await db.commit()
                    await msg.pin(disable_notification=True)

                _schedule(
                    _job_id("discuss_end", game.id),
                    game.discussion_end,
                    end_discuss_stage,
                    game.id,
                )
            else:
                await _enter_submission_stage(
                    db,
                    game,
                    other_players,
                    guessing_player,
                    chat,
                    locale,
                )
        except Exception:
            logger.exception(f"Ошибка при старте раунда game_id={game_id}")
            await _recover_after_error(game_id)


async def _enter_submission_stage(
    db: Database,
    game: Game,
    other_players,
    guessing_player,
    chat,
    locale: str,
) -> None:
    old_role_messages = dict(game.role_message)
    game.role_message.clear()
    game.stage = "submission"
    await db.commit()

    for player in other_players:
        player_locale = _player_locale(player, locale)
        player_i18n = _LocaleWrap(player_locale)
        skip_markup = skip_stage_kb(game.id, player_i18n)
        time_left = get_time(chat.submission_time, player_i18n)
        old_msg_id = old_role_messages.get(player.uid)
        if old_msg_id:
            await _safe_unpin_delete(player.uid, old_msg_id)

        msg = await _bot.send_message(
            player.uid,
            _t(
                player_locale,
                "suggest_role",
                player=get_username(
                   guessing_player.uid,
                   guessing_player.first_name,
                   guessing_player.username,
               ),
                need_to_skip=game.need_to_skip,
                skipped=0,
                time=time_left,
                role="",
                suggested="",
            ),
            reply_markup=skip_markup,
        )
        game.role_message[player.uid] = msg.message_id
        await db.commit()
        await msg.pin(disable_notification=True)


@_serialized_game_job
async def end_discuss_stage(game_id: int) -> None:
    async with _sessionmaker() as session:
        db = Database(session)
        try:
            game = await db.get_game(game_id)
            if game is None or not game.active or game.stage != "discuss":
                return

            chat = game.chat
            locale = chat.language

            players = game.players
            index = game.index - 1
            guessing_player = players[index]
            other_players = [p for i, p in enumerate(players) if i != index]

            for player in other_players:
                msg_id = game.role_message.get(player.uid)
                if msg_id:
                    await _safe_unpin_delete(player.uid, msg_id)

            game.skip.clear()
            game.discussion_end = None

            await _enter_submission_stage(db, game, other_players, guessing_player, chat, locale)
        except Exception:
            logger.exception(f"Ошибка при завершении обсуждения game_id={game_id}")
            await _recover_after_error(game_id)


@_serialized_game_job
async def resume_submission_stage(game_id: int) -> None:
    """Re-send only missing private prompts after an interrupted stage setup."""
    async with _sessionmaker() as session:
        db = Database(session)
        try:
            game = await db.get_game(game_id)
            if game is None or not game.active or game.stage != "submission":
                return

            chat = game.chat
            locale = chat.language
            guessing_player = game.players[game.index - 1]
            suggested_roles = ", ".join(dict.fromkeys(game.suggested_roles.values()))

            for player in game.players:
                if player.uid == guessing_player.uid or game.role_message.get(player.uid):
                    continue
                player_locale = _player_locale(player, locale)
                player_i18n = _LocaleWrap(player_locale)
                time_left = remaining_time(game.submission_end, chat.submission_time, player_locale)
                markup = skip_stage_kb(game.id, player_i18n)
                suggested_text = _t(
                    player_locale,
                    "suggested",
                    br="\n\n",
                    roles=suggested_roles,
                ) if suggested_roles else ""
                msg = await _bot.send_message(
                    player.uid,
                    _t(
                        player_locale,
                        "suggest_role",
                        player=get_username(
                           guessing_player.uid,
                           guessing_player.first_name,
                           guessing_player.username,
                       ),
                        need_to_skip=game.need_to_skip,
                        skipped=len(game.skip),
                        time=time_left,
                        role="",
                        suggested=suggested_text,
                    ),
                    reply_markup=markup,
                )
                game.role_message[player.uid] = msg.message_id
                await db.commit()
                await msg.pin(disable_notification=True)
        except Exception:
            logger.exception(f"Ошибка при восстановлении этапа предложений game_id={game_id}")
            await _recover_after_error(game_id)


def schedule_submission_timeout(game_id: int, deadline: datetime) -> None:
    _schedule(_job_id("submission_end", game_id), deadline, end_submission_stage, game_id)


@_serialized_game_job
async def end_submission_stage(game_id: int) -> None:
    async with _sessionmaker() as session:
        db = Database(session)
        try:
            game = await db.get_game(game_id)
            if game is None or not game.active or game.stage != "submission":
                return

            chat = game.chat
            locale = chat.language

            players = game.players
            index = game.index - 1
            guessing_player = players[index]
            other_players = [p for i, p in enumerate(players) if i != index]

            game.skip.clear()
            game.submission_end = None

            if len(other_players) < 2 or len(game.suggested_roles) < 2 or not chat.voting_stage:
                values = list(game.suggested_roles.values())
                role = random.choice(values) if len(values) >= 2 else (
                    values[0] if values else "???",
                )

                game.words[game.guessing_player] = role
                game.suggested_roles.clear()
                game.voting_end = None
                game.discussion_end = None
                game.stage = "advancing"
                await db.commit()

                await _advance_or_finish(
                    db,
                    game,
                    other_players,
                    guessing_player,
                    role,
                    chat,
                    locale,
                )
            else:
                await _enter_vote_stage(db, game, other_players, guessing_player, chat, locale)
        except Exception:
            logger.exception(f"Ошибка при завершении этапа предложений game_id={game_id}")
            await _recover_after_error(game_id)


async def _enter_vote_stage(
    db: Database,
    game: Game,
    other_players,
    guessing_player,
    chat,
    locale: str,
) -> None:
    old_role_messages = dict(game.role_message)
    game.role_message.clear()
    game.stage = "vote"
    await db.commit()

    for player in other_players:
        player_locale = _player_locale(player, locale)
        player_i18n = _LocaleWrap(player_locale)
        time_left = get_time(chat.voting_time, player_i18n)
        msg_id = old_role_messages.get(player.uid)
        if msg_id:
            await _safe_unpin_delete(player.uid, msg_id)

        msg = await _bot.send_message(
            player.uid,
            _t(
                player_locale,
                "vote_word",
                player=get_username(
                   guessing_player.uid,
                   guessing_player.first_name,
                   guessing_player.username,
               ),
                need_to_skip=game.need_to_skip,
                skipped=0,
                time=time_left,
                vote="",
            ),
            reply_markup=voting_markup(game.suggested_roles, game.id, player.uid, player_i18n),
        )
        game.role_message[player.uid] = msg.message_id
        await db.commit()
        await msg.pin(disable_notification=True)



@_serialized_game_job
async def resume_vote_stage(game_id: int) -> None:
    """Re-send only missing private voting prompts after a restart."""
    async with _sessionmaker() as session:
        db = Database(session)
        try:
            game = await db.get_game(game_id)
            if game is None or not game.active or game.stage != "vote":
                return

            chat = game.chat
            locale = chat.language
            guessing_player = game.players[game.index - 1]
            for player in game.players:
                if player.uid == guessing_player.uid or game.role_message.get(player.uid):
                    continue
                player_locale = _player_locale(player, locale)
                player_i18n = _LocaleWrap(player_locale)
                time_left = remaining_time(game.voting_end, chat.voting_time, player_locale)
                voted_role = game.suggested_roles.get(game.votes.get(player.uid))
                vote_text = _t(
                    player_locale,
                    "vote",
                    vote=voted_role,
                    br="\n\n",
                ) if voted_role else ""
                msg = await _bot.send_message(
                    player.uid,
                    _t(
                        player_locale,
                        "vote_word",
                        player=get_username(
                           guessing_player.uid,
                           guessing_player.first_name,
                           guessing_player.username,
                       ),
                        need_to_skip=game.need_to_skip,
                        skipped=len(game.skip),
                        time=time_left,
                        vote=vote_text,
                    ),
                    reply_markup=voting_markup(
                        game.suggested_roles,
                        game.id,
                        player.uid,
                        player_i18n,
                    ),
                )
                game.role_message[player.uid] = msg.message_id
                await db.commit()
                await msg.pin(disable_notification=True)
        except Exception:
            logger.exception(f"Ошибка при восстановлении этапа голосования game_id={game_id}")
            await _recover_after_error(game_id)


def schedule_vote_timeout(game_id: int, deadline: datetime) -> None:
    _schedule(_job_id("vote_end", game_id), deadline, end_vote_stage, game_id)


@_serialized_game_job
async def end_vote_stage(game_id: int) -> None:
    async with _sessionmaker() as session:
        db = Database(session)
        try:
            game = await db.get_game(game_id)
            if game is None or not game.active or game.stage != "vote":
                return

            chat = game.chat
            locale = chat.language

            players = game.players
            index = game.index - 1
            guessing_player = players[index]
            other_players = [p for i, p in enumerate(players) if i != index]

            game.skip.clear()
            game.voting_end = None

            votes = {uid: list(
                game.votes.values(),
            ).count(uid) for uid in game.suggested_roles.keys()}
            if votes:
                sort_votes = dict(sorted(votes.items(), key=lambda item: item[1], reverse=True))
                vote_count = list(sort_votes.values())
                higher_vote = vote_count[0]
                higher_candidates = [key for key, value in votes.items() if value == higher_vote]
                role = game.suggested_roles.get(random.choice(higher_candidates))
            else:
                values = list(game.suggested_roles.values())
                role = random.choice(values) if values else "???"

            game.words[game.guessing_player] = role
            game.suggested_roles.clear()
            game.votes.clear()
            game.already_voted.clear()
            game.discussion_end = None
            game.stage = "advancing"
            await db.commit()

            await _advance_or_finish(db, game, other_players, guessing_player, role, chat, locale)
        except Exception:
            logger.exception(f"Ошибка при завершении голосования game_id={game_id}")
            await _recover_after_error(game_id)


@_serialized_game_job
async def resume_advancing(game_id: int) -> None:
    """Resume a round transition interrupted by a process restart."""
    async with _sessionmaker() as session:
        db = Database(session)
        try:
            game = await db.get_game(game_id)
            if game is None or not game.active or game.stage != "advancing":
                return

            if game.index >= len(game.players):
                chat = game.chat
                locale = chat.language
                other_players = [p for p in game.players if p.uid in game.other_players]
                role = game.words.get(game.guessing_player, "???")
                await _start_play(db, game, other_players, role, chat, locale)
            else:
                await start_round(game_id)
        except Exception:
            logger.exception(f"Ошибка при восстановлении перехода раунда game_id={game_id}")
            await _recover_after_error(game_id)


async def _advance_or_finish(
    db: Database,
    game: Game,
    other_players,
    guessing_player,
    role: str,
    chat,
    locale: str,
) -> None:
    if game.index >= len(game.players):
        await _start_play(db, game, other_players, role, chat, locale)
        return

    next_player = game.players[game.index]
    for player in other_players:
        msg_id = game.role_message.get(player.uid)
        if msg_id:
            player_locale = _player_locale(player, locale)
            await _safe_edit(
                player.uid,
                msg_id,
                _t(
                    player_locale,
                    "word_hidden",
                    role=role,
                    player=get_username(
                       guessing_player.uid,
                       guessing_player.first_name,
                       guessing_player.username,
                   ),
                    next=_t(
                       player_locale,
                       "next",
                       next_player=get_username(
                       next_player.uid,
                       next_player.first_name,
                       next_player.username,
                   ),
                       br="\n\n",
                   ),
                ),
            )
            try:
                await _bot.unpin_chat_message(chat_id=player.uid, message_id=msg_id)
            except TelegramBadRequest:
                pass

    game.role_message.clear()
    await db.commit()

    await start_round(game.id)


async def _start_play(
    db: Database,
    game: Game,
    other_players,
    role: str,
    chat,
    locale: str,
) -> None:
    guessing_player = await db.get_user(game.guessing_player)

    roles = ""
    for player in game.players:
        if game.guessing_player != player.uid:
            roles += f"{get_username(player.uid, player.first_name, player.username)} \u2014 <code>{game.words[player.uid]}</code>\n"
        else:
            roles += f"{get_username(player.uid, player.first_name, player.username)} \u2014 <code>***</code>\n"
    guessing_locale = _player_locale(guessing_player, locale)
    await _bot.send_message(
        game.guessing_player,
        _t(guessing_locale, "all_words_hidden", roles=roles),
    )

    for player in other_players:
        player_locale = _player_locale(player, locale)
        player_i18n = _LocaleWrap(player_locale)
        roles = ""
        for p in game.players:
            if player.uid != p.uid:
                roles += f"{get_username(p.uid, p.first_name, p.username)} \u2014 <code>{game.words[p.uid]}</code>\n"
            else:
                roles += f"{get_username(p.uid, p.first_name, p.username)} \u2014 <code>***</code>\n"

        msg_id = game.role_message.get(player.uid)
        if msg_id:
            await _safe_edit(
                player.uid,
                msg_id,
                _t(
                    player_locale,
                    "word_hidden",
                    role=role,
                    player=get_username(
                       guessing_player.uid,
                       guessing_player.first_name,
                       guessing_player.username,
                   ),
                    next="",
                ),
            )
            try:
                await _bot.unpin_chat_message(chat_id=player.uid, message_id=msg_id)
            except TelegramBadRequest:
                pass
        await _bot.send_message(
            player.uid,
            _t(player_locale, "all_words_hidden", roles=roles),
            reply_markup=game_questions(game.id, player_i18n),
        )

    try:
        await _bot.delete_message(chat_id=game.chat_id, message_id=game.game_message)
    except TelegramBadRequest:
        pass
    await _bot.send_message(chat_id=game.chat_id, text=_t(locale, "roles_hidden_game_started"))

    game.roles = game.words
    ask_player = await db.get_user(game.role_players[0])
    last_players = [await db.get_user(uid) for uid in game.role_players]
    last_players_text = _players_line(last_players)

    ask_message = await _bot.send_message(
        chat_id=game.chat_id,
        text=_t(
            locale,
            "ask_question_player",
            player=get_username(ask_player.uid, ask_player.first_name, ask_player.username),
            now=0,
            max=chat.max_yes,
            last_players=last_players_text,
        ),
    )
    await ask_message.pin(disable_notification=True)
    game.game_message = ask_message.message_id
    game.stage = "play"
    game.index = 0
    await db.commit()


def cancel_all_jobs(game_id: int) -> None:
    for kind in ("reg_end", "round_start", "discuss_end", "submission_end", "submission_resume", "guess_end", "guess_resume", "vote_end", "vote_resume", "advance"):
        _cancel(_job_id(kind, game_id))


end_guess_stage = end_submission_stage
resume_guess_stage = resume_submission_stage
schedule_guess_timeout = schedule_submission_timeout
_enter_guess_stage = _enter_submission_stage



async def _recover_after_error(game_id: int) -> None:
    """Rebuild the current game's next action after a transient task failure."""
    try:
        await reconcile_active_games()
    except Exception:
        logger.exception(f"Не удалось восстановить задачи после ошибки game_id={game_id}")


async def reconcile_active_games() -> None:
    """Вызывается один раз при старте бота: досоздаёт джобы для игр,
    которые остались активны в БД, но могли "потерять" свою задачу
    в планировщике (например, если хранилище джобов было очищено)."""
    async with _sessionmaker() as session:
        db = Database(session)
        result = await db.session.execute(select(Game).where(Game.active == True))
        games = result.scalars().all()

        now = utcnow()
        restored = 0

        for game in games:
            try:
                _cancel(_job_id("guess_end", game.id))
                _cancel(_job_id("guess_resume", game.id))
                if game.stage == "guess":
                    game.stage = "submission"
                    await db.commit()

                if game.stage == "reg":
                    if len(game.players) <= 1:
                        _cancel(_job_id("reg_end", game.id))
                        _cancel(_job_id("round_start", game.id))
                        await _abort_registration(db, game, game.chat.language)
                        continue

                    if game.started:
                        _cancel(_job_id("reg_end", game.id))
                        _schedule(_job_id("round_start", game.id), now, start_round, game.id)
                    else:
                        _cancel(_job_id("round_start", game.id))
                        run_date = game.time_to_start if game.time_to_start and game.time_to_start > now else now
                        schedule_registration(game.id, run_date)
                    restored += 1
                elif game.stage == "discuss":
                    run_date = (
                        now if game.skip and len(game.skip) >= game.need_to_skip
                        else game.discussion_end if game.discussion_end and game.discussion_end > now
                        else now
                    )
                    _schedule(_job_id("discuss_end", game.id), run_date, end_discuss_stage, game.id)
                    restored += 1
                elif game.stage == "submission":
                    if game.suggested_roles and game.submission_end is None:
                        game.submission_end = now + timedelta(seconds=game.chat.submission_time)
                        await db.commit()
                    if game.submission_end or game.suggested_roles:
                        run_date = (
                            now if (game.skip and len(game.skip) >= game.need_to_skip) or (game.suggested_roles and len(game.suggested_roles) >= game.need_to_skip)
                            else game.submission_end if game.submission_end and game.submission_end > now
                            else now
                        )
                        _schedule(
                            _job_id("submission_end", game.id),
                            run_date,
                            end_submission_stage,
                            game.id,
                        )
                    if any( uid not in game.role_message for uid in game.other_players ):
                        _schedule(
                            _job_id("submission_resume", game.id),
                            now,
                            resume_submission_stage,
                            game.id,
                        )
                    restored += 1
                elif game.stage == "vote":
                    if game.votes and game.voting_end is None:
                        game.voting_end = now + timedelta(seconds=game.chat.voting_time)
                        await db.commit()
                    if game.voting_end or game.votes:
                        run_date = (
                            now if (game.skip and len(game.skip) >= game.need_to_skip) or len(game.already_voted) >= len(game.other_players)
                            else game.voting_end if game.voting_end and game.voting_end > now
                            else now
                        )
                        _schedule(_job_id("vote_end", game.id), run_date, end_vote_stage, game.id)
                    if any( uid not in game.role_message for uid in game.other_players ):
                        _schedule(_job_id("vote_resume", game.id), now, resume_vote_stage, game.id)
                    restored += 1
                elif game.stage == "advancing":
                    _schedule(_job_id("advance", game.id), now, resume_advancing, game.id)
                    restored += 1
            except Exception:
                logger.exception(f"Не удалось восстановить джобу для game_id={game.id}")

        logger.info(f"Reconcile: восстановлено джоб для активных игр: {restored}")
