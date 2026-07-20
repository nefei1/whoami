from datetime import datetime
from os import O_TEMPORARY
from typing import Annotated, Any, List, Optional
from contextlib import suppress
from aiogram_i18n import I18nContext
from loguru import logger
from pydantic import BaseModel

from aiogram import Bot
from aiogram.types import User as TgUser, Chat as TgChat, Message
from aiogram_i18n.managers import BaseManager
from aiogram.enums import ChatType
from aiogram.exceptions import TelegramBadRequest

from sqlalchemy.orm import Mapped, mapped_column, relationship, selectinload
from sqlalchemy import BIGINT, ForeignKey, delete, select
from sqlalchemy.exc import NoResultFound
from sqlalchemy.ext.asyncio import AsyncSession

from src.keyboards.builders import game_questions
from src.utils.func import get_username

from .base import Base

#object for type of telegram ids
_id = Annotated[int, mapped_column(BIGINT)]

#object for primary keys
prid = Annotated[int, mapped_column(primary_key=True)]

class PlayerStatistic(Base):
    __tablename__ = 'player_statistic'

    wins: Mapped[int] = mapped_column(default=0)
    games: Mapped[int] = mapped_column(default=0)

    less_questions: Mapped[Optional[int]] = mapped_column(default=None)
    most_questions: Mapped[Optional[int]] = mapped_column(default=None)

    user: Mapped["User"] = relationship("User", back_populates='statistic', lazy='selectin') 
    user_id: Mapped[_id] = mapped_column(ForeignKey("User.uid", ondelete="CASCADE"), nullable=False)

    id: Mapped[prid]

class User(Base):
    __tablename__ = "User"

    #Unique telegram id
    uid: Mapped[_id] = mapped_column(unique=True)
    
    #first name of user
    first_name: Mapped[str]
    
    username: Mapped[Optional[str]]

    statistic: Mapped["PlayerStatistic"] = relationship("PlayerStatistic", back_populates='user', cascade='all, delete', lazy='selectin')

    banned_bot: Mapped[bool] = mapped_column(default=False)

    #language that used by i18n
    language: Mapped[str]

    choosen_language: Mapped[bool] = mapped_column(default=False)

    game: Mapped["Game"] = relationship("Game", back_populates="players", lazy='selectin')
    game_id: Mapped[Optional[int]] = mapped_column(ForeignKey("game.id"), nullable=True)

    #primary key
    id: Mapped[prid]

    def __repr__(self):
        return f"User with id {self.uid}"

class Game(Base):
    __tablename__ = "game"
    
    index: Mapped[int] = mapped_column(default=0)
    other_players: Mapped[list[int]] = mapped_column(default=[])

    stage: Mapped[str] = mapped_column(default='reg')
    skip: Mapped[list[int]] = mapped_column(default=[])

    # players: Mapped[Optional[list[int]]] = mapped_column(default=None)
    players: Mapped[list["User"]] = relationship("User", back_populates="game", lazy='selectin')
    guessing_player: Mapped[Optional[_id]] = mapped_column(default=None)

    guessed_words: Mapped[dict[int, Any]] = mapped_column(default={})
    words: Mapped[dict[int, Any]] = mapped_column(default={})
    roles: Mapped[dict[int, Any]] = mapped_column(default={})

    active: Mapped[bool] = mapped_column(default=True)

    chat: Mapped["Chat"] = relationship("Chat", back_populates="active_game", lazy='selectin')
    chat_id: Mapped[Optional[_id]] = mapped_column(ForeignKey("chat.chat_id"), nullable=True)
    # chat_id: Mapped[_id]

    time_to_start: Mapped[Optional[datetime]]
    started: Mapped[bool] = mapped_column(default=False)

    game_message: Mapped[Optional[_id]] 
    role_message: Mapped[dict[int, Any]] = mapped_column(default={})

    discussion_end: Mapped[Optional[datetime]]
    guessing_end: Mapped[Optional[datetime]]
    voting_end: Mapped[Optional[datetime]]

    votes: Mapped[dict[int, Any]] = mapped_column(default={})
    already_voted: Mapped[list[int]] = mapped_column(default=[])

    question_message: Mapped[Optional[_id]] = mapped_column(default=None)

    now_question: Mapped[Optional[str]] = mapped_column(default=None)
    now_questions: Mapped[dict[Any, Any]] = mapped_column(default={})
    questions: Mapped[dict[int, Any]] = mapped_column(default={})

    winner: Mapped[Optional[_id]] = mapped_column(default=None)

    id: Mapped[prid]

    @property
    def yes_answers(self) -> int:
        return len([v for v in self.now_questions.values() if v == 'yes'])

    @property
    def role_players(self) -> list[int]:
        return list(self.words.keys())

    @property
    def need_to_skip(self) -> int:
        return round(len(self.other_players) / 2)
    
    def update_statistic(self):
        chat = self.chat
        for p in self.players:
            uid = p.uid

            if p.uid == self.winner:
                p.statistic.wins += 1

                if chat.statistic.wins.get(p.uid):
                    chat.statistic.wins[p.uid] += 1
                else:
                    chat.statistic.wins[p.uid] = 1

            question_quan = len(self.questions.get(uid, {}))

            p.statistic.games += 1

            if p.statistic.most_questions:
                p.statistic.most_questions = question_quan if question_quan > p.statistic.most_questions else p.statistic.most_questions
            else:
                p.statistic.most_questions = question_quan

            if p.statistic.less_questions:
                p.statistic.less_questions = question_quan if question_quan < p.statistic.less_questions else p.statistic.less_questions
            else:
                p.statistic.less_questions = question_quan

            if uid in chat.statistic.total_games:
                chat.statistic.total_games[uid] += 1
            else:
                chat.statistic.total_games[uid] = 1

            if uid in chat.statistic.most_questions:
                if len(self.questions.get(uid, {})) > chat.statistic.most_questions[uid]:
                    chat.statistic.most_questions[uid] = len(self.questions.get(uid, {}))
            else:
                chat.statistic.most_questions[uid] = len(self.questions.get(uid, {}))

            if uid in chat.statistic.less_questions:
                if len(self.questions.get(uid, {})) < chat.statistic.less_questions[uid]:
                    chat.statistic.less_questions[uid] = len(self.questions.get(uid, {}))
            else:
                chat.statistic.less_questions[uid] = len(self.questions.get(uid, {}))

    async def end_game(self, m: Message, bot: Bot, db: 'Database', i18n: I18nContext):
        chat = self.chat
        self.stage = 'ended'                    

        self.update_statistic()
        await db.commit()

        self.active = False
        await db.commit()

        roles = ''
        for uid in self.roles:
            p = await db.get_user(uid)
            roles += f'{get_username(p.uid, p.first_name, p.username)} \u2014 <code>{self.roles[p.uid]}</code>\n'

        questions = ''
        for p in self.players:
            questions += f'{get_username(p.uid, p.first_name, p.username)} \u2014 <code>{len(self.questions.get(p.uid, {}))}</code>\n'

        await m.answer(i18n.get('game_ended', roles=roles, questions=questions))

        with suppress(TelegramBadRequest):
            await bot.unpin_chat_message(chat_id=chat.chat_id, message_id=self.question_message)
    
    async def start_play(self, m: Message, bot: Bot, other_players: list[User], role: str, db: "Database", i18n: I18nContext):
        chat = self.chat

        self.stage = 'play'
        self.index = 0
        await db.commit()
        
        roles = ''
        guessing_player = await db.get_user(self.guessing_player)
        for player in self.players:
            if self.guessing_player != player.uid:
                roles += f'{get_username(player.uid, player.first_name, player.username)} \u2014 <code>{self.words[player.uid]}</code>\n'
            else:
                roles += f"{get_username(player.uid, player.first_name, player.username)} \u2014 <code>***</code>\n"
        await bot.send_message(chat_id=self.guessing_player, text=i18n.get('all_words_hidden', roles=roles))
        for i, player in enumerate(other_players):
            roles = ''
            for p in self.players:
                if player.uid != p.uid:
                    roles += f'{get_username(p.uid, p.first_name, p.username)} \u2014 <code>{self.words[p.uid]}</code>\n'
                else:
                    roles += f"{get_username(p.uid, p.first_name, p.username)} \u2014 <code>***</code>\n"
            await bot.edit_message_text(text=i18n.get('word_hidden', role=role, player=get_username(guessing_player.uid, guessing_player.first_name, guessing_player.username), next=''), chat_id=player.uid, message_id=self.role_message[player.uid])
            await bot.unpin_chat_message(chat_id=player.uid, message_id=self.role_message[player.uid])
            await bot.send_message(chat_id=player.uid, text=i18n.get('all_words_hidden', roles=roles), reply_markup=game_questions(self.id, i18n))

        await bot.delete_message(chat_id=self.chat_id, message_id=self.game_message)
        await bot.send_message(chat_id=self.chat_id, text=i18n.get('roles_hidden_game_started'))

        ask_player = await db.get_user(self.role_players[0])
        self.roles = self.words

        last_players = [await db.get_user(uid) for uid in self.role_players]
        last_players_text = ''
        for index, p in enumerate(last_players, start=1):
            logger.debug(p)
            username = get_username(p.uid, p.first_name, p.username)
            last_players_text += f"{username}" if index == len(self.role_players) else f"{username}, "   

        ask_message = await bot.send_message(chat_id=self.chat_id, text=i18n.get("ask_question_player", player=get_username(ask_player.uid, ask_player.first_name, ask_player.username), now=0, max=chat.max_yes, last_players=last_players_text))
        await ask_message.pin(disable_notification=True)
        self.game_message = ask_message.message_id
        await db.commit()


    def __repr__(self):
        return f"Game in chat {self.chat.title}"

class ChatStatistic(Base):
    __tablename__ = 'chat_statistic'

    total_games: Mapped[dict[int, Any]] = mapped_column(default={})
    wins: Mapped[dict[int, Any]] = mapped_column(default={})
    
    most_questions: Mapped[dict[int, Any]] = mapped_column(default={})
    less_questions: Mapped[dict[int, Any]] = mapped_column(default={})

    chat: Mapped["Chat"] = relationship('Chat', back_populates='statistic', lazy='selectin')
    chat_id: Mapped[_id] = mapped_column(ForeignKey("chat.chat_id", ondelete="CASCADE"), nullable=False)

    id: Mapped[prid]

    @property
    def top_wins(self) -> dict[int, int]:
        return dict(sorted(self.wins.items(), key=lambda item: item[1], reverse=True)[:20])

    @property
    def top_most_questions(self) -> dict[int, int]:
        return dict(sorted(self.most_questions.items(), key=lambda item: item[1], reverse=True)[:20])

    @property
    def top_less_questions(self) -> dict[int, int]:
        return dict(sorted(self.less_questions.items(), key=lambda item: item[1], reverse=True)[:20])

    @property
    def top_total_games(self) -> dict[int, int]:
        return dict(sorted(self.total_games.items(), key=lambda item: item[1], reverse=True)[:20])

class Chat(Base):
    __tablename__ = 'chat'

    title: Mapped[str]

    chat_id: Mapped[_id] = mapped_column(unique=True)

    settings: Mapped["Settings"] = relationship("Settings", back_populates="chat", cascade='all, delete', lazy='selectin')

    active_game: Mapped['Game'] = relationship("Game", back_populates="chat", lazy='selectin')

    statistic: Mapped["ChatStatistic"] = relationship("ChatStatistic", back_populates='chat', cascade='all, delete', lazy='selectin')

    id: Mapped[prid]

    @property
    def language(self) -> str:
        return self.settings.language 

    @language.setter
    def language(self, value: str):
        self.settings.language = value

    @property
    def timer(self) -> int:
        return self.settings.timer

    @timer.setter
    def timer(self, value: int):
        self.settings.timer = value

    @property
    def max_quan(self):
        return self.settings.max_quan
    
    @max_quan.setter
    def max_quan(self, value: int):
        self.settings.max_quan = value

    @property
    def discussing_time(self) -> int:
        return self.settings.discussing_time
    
    @discussing_time.setter
    def discussing_time(self, value: int):
        self.settings.discussing_time = value

    @property
    def guessing_time(self) -> int:
        return self.settings.guessing_time
    
    @guessing_time.setter
    def guessing_time(self, value: int):
        self.settings.guessing_time = value

    @property
    def voting_time(self) -> int:
        return self.settings.voting_time

    @voting_time.setter
    def voting_time(self, value: int):
        self.settings.voting_time = value

    @property
    def discussing_stage(self) -> bool:
        return self.settings.discussing_stage

    @discussing_stage.setter
    def discussing_stage(self, value: bool):
        self.settings.discussing_stage = value

    @property
    def voting_stage(self) -> bool:
        return self.settings.voting_stage

    @voting_stage.setter
    def voting_stage(self, value: bool):
        self.settings.voting_stage = value

    @property
    def one_yes(self) -> bool:
        return self.settings.one_yes
    
    @one_yes.setter
    def one_yes(self, value: bool):
        self.settings.one_yes = value

    @property
    def max_yes(self) -> int:
        return self.settings.max_yes
    
    @max_yes.setter
    def max_yes(self, value: int):
        self.settings.max_yes = value

    def __repr__(self):
        return f"Chat {self.title}"

class Settings(Base):
    __tablename__ = 'settings'

    timer: Mapped[int] = mapped_column(default=60)
    max_quan: Mapped[int] = mapped_column(default=8)

    discussing_time: Mapped[int] = mapped_column(default=60)
    guessing_time: Mapped[int] = mapped_column(default=30)
    voting_time: Mapped[int] = mapped_column(default=30)

    discussing_stage: Mapped[bool] = mapped_column(default=True)
    voting_stage: Mapped[bool] = mapped_column(default=True)

    one_yes: Mapped[bool] = mapped_column(default=False)
    max_yes: Mapped[int] = mapped_column(default=3)

    language: Mapped[str] = mapped_column(default='en')

    chat: Mapped["Chat"] = relationship("Chat", back_populates="settings", lazy='selectin')
    chat_id: Mapped[Optional[int]] = mapped_column(ForeignKey("chat.id", ondelete="CASCADE"), nullable=True)

    id: Mapped[prid]

    def __repr__(self):
        return f"Settings for chat {self.chat.title}"

class Database:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_user(self, telegram_user: TgUser, language: str):
        user = User(uid=telegram_user.id, username=telegram_user.username, first_name=telegram_user.first_name, language=language)
        statistic = PlayerStatistic(user=user)

        await self.add([user, statistic])
        return user

    async def get_user(self, uid: int) -> User | None:
        with suppress(NoResultFound):
            query = select(User).where(User.uid == uid)
            res = await self.session.execute(query)
            user = res.scalars().one()
            return user
        
    async def get_users(self):
        query = select(User)
        res = await self.session.execute(query)
        users = res.scalars().all()
        return users

    async def create_chat(self, tg_chat: TgChat) -> Chat | None:
        chat = Chat(chat_id=tg_chat.id, title=tg_chat.title)
        settings = Settings(chat=chat)
        statistic = ChatStatistic(chat=chat)

        await self.add([chat, settings, statistic])
        await self.commit()

        chat.settings = settings
        await self.commit()
        return chat

    async def get_chat(self, chat_id: int) -> Chat | None:
        query = select(Chat).where(Chat.chat_id == chat_id)
        res = await self.session.execute(query)
        chat = res.scalar_one_or_none()
        return chat

    async def get_game(self, game_id: int) -> Game | None:
        query = select(Game).where(Game.id == game_id).options(selectinload(Game.players))
        res = await self.session.execute(query)
        game = res.scalar_one_or_none()
        return game
    
    async def delete_all_active_games(self):
        query = delete(Game).where(Game.active == True)
        await self.session.execute(query)
        await self.commit()

    async def commit(self):
        await self.session.commit()

    async def refresh(self, obj: object, attribute_names: list[str] = None):
        await self.session.refresh(obj, attribute_names)

    async def delete(self, obj: object):
        await self.session.delete(obj)
        await self.commit()

    async def add(self, *obj):
        self.session.add_all(*obj)
        await self.commit()

class I18nManager(BaseManager):
    async def set_locale(self, locale: str, user: User, event_chat: TgChat, chat: Chat, db: Database):
        if event_chat.type in [ChatType.SUPERGROUP, ChatType.GROUP]:
            chat.language = locale
        if event_chat.type == ChatType.PRIVATE:
            user.language = locale

        await db.commit()

    async def get_locale(self, db: Database, event_from_user: TgUser, event_chat: TgChat):
        if event_chat.type in [ChatType.SUPERGROUP, ChatType.GROUP]:
            chat = await db.get_chat(event_chat.id)
            lang = chat.language if chat else 'en'

            return lang
        if event_chat.type == ChatType.PRIVATE:
            user = await db.get_user(event_from_user.id)
            lang = user.language if user else "en"

            return lang
    