from ast import Call
from contextlib import suppress
from datetime import datetime, timedelta
import asyncio
from email import message
import random
from tkinter.messagebox import QUESTION

from aiogram import Bot, Router, F
from aiogram.filters import Command, CommandObject
from aiogram.types import Message, CallbackQuery
from aiogram_i18n import I18nContext
from aiogram.fsm.context import FSMContext
from aiogram.enums import ChatType
from aiogram.exceptions import TelegramNotFound, TelegramBadRequest

from src.filters.stage import StageFilter
from src.handlers.basic import bot_banned
from src.keyboards.builders import answer_kb, game_question_back, game_questions, skip_stage_kb, voting_markup
from src.data.states import RoleStates
from src.db import User, Game
from src.db.models import Chat, Database
from src.keyboards import join_game_kb
from src.utils.func import get_time, get_username
from src.filters import GroupFilter

router = Router()

@router.message(Command('game'), GroupFilter())
async def start_game_cmd(m: Message, bot: Bot, state: FSMContext, i18n: I18nContext, user: User, db: Database, sessionmaker):
    await m.delete()
    
    chat = await db.get_chat(m.chat.id)

    active = False if not chat.active_game else chat.active_game.active

    if not active:
        game = Game()
        db.session.add(game)
        
        chat = await db.get_chat(m.chat.id)
        game.time_to_start = datetime.now() + timedelta(seconds=chat.timer)
        chat.active_game = game
        await db.commit()
        
        time = get_time(chat.timer, i18n)
        
        game_message = await m.answer(i18n.get('join_game', quan=0, max_quan=chat.max_quan, time=time), reply_markup=join_game_kb(i18n, chat.active_game.id))
        await game_message.pin(disable_notification=True)

        game.game_message = game_message.message_id
        await db.commit()

        while True:    
            await db.refresh(game)

            if game.time_to_start < datetime.now() or len(game.players) == 8:
                break

            players = ''
            for index, player in enumerate(game.players, start=1):                                                      
                username = get_username(player.uid, player.first_name, player.username)
                players += f"{username}" if index == len(game.players) else f"{username}, "                                    

            remained = int((game.time_to_start - datetime.now()).total_seconds())
            if remained in [5, 15, 30, 60, 90, 120, 150, 180]:
                time = get_time(remained, i18n)

                text = i18n.get('join_game_reg', players=players, quan=len(game.players), max_quan=chat.max_quan, time=time) if game.players else i18n.get('join_game', quan=len(game.players), max_quan=game.chat.max_quan, time=time)
                await bot.edit_message_text(text=text, chat_id=chat.chat_id, message_id=game.game_message, reply_markup=join_game_kb(i18n, game.id))
            
            await asyncio.sleep(1)

        await bot.delete_message(m.chat.id, game.game_message)
        if len(game.players) <= 1:
            await m.answer(i18n.get("neu_players_to_start"))
            await db.delete(game)
        else:
            game_message = await m.answer(i18n.get("game_started", players=players))
            game.game_message = game_message.message_id
            game.started = True
            await db.commit()

            while True:
                skip_markup = skip_stage_kb(game.id, i18n)
                await db.refresh(game)
                chat = await db.get_chat(m.chat.id)

                data = await state.get_data()

                players = game.players
                index = game.index

                guessing_player = players[index]

                other_players = [p for i, p in enumerate(players) if i != index]
                other_players_uids = [p.uid for p in other_players]
                game.other_players = other_players_uids
                
                game.guessing_player = guessing_player.uid
                game.index += 1
                game.discussion_end = datetime.now() + timedelta(seconds=chat.discussing_time)
                
                if chat.discussing_stage:
                    game.stage = 'discuss'
                
                await db.commit()

                if chat.discussing_stage and len(game.players) > 2:
                    for player in other_players:
                        time = get_time(chat.discussing_time, i18n)

                        role_message = await bot.send_message(chat_id=player.uid, text=i18n.get('discuss_about_word', player=get_username(guessing_player.uid, guessing_player.first_name, guessing_player.username), need_to_skip=game.need_to_skip, skipped=0, time=time), reply_markup=skip_markup)
                        
                        game.role_message[player.uid] = role_message.message_id
                        await db.commit()
                        
                        await asyncio.sleep(1)
                        await role_message.pin(disable_notification=True)

                    while True:
                        await db.refresh(game)
                        remained = int((game.discussion_end - datetime.now()).total_seconds())
                        
                        if remained <= 0 or len(game.skip) >= game.need_to_skip:
                            game.skip.clear()
                            await db.commit()
                            break
                        
                        if remained in [5, 15, 30, 45, 60, 75, 90, 105, 120, 135, 150, 165, 180]:
                            if remained == chat.discussing_time:
                                continue
                            time = get_time(remained, i18n)
                            for i, player in enumerate(other_players):
                                await bot.send_message(chat_id=player.uid, text=i18n.get('stage_timer', remained=get_time(remained, i18n)))

                        await asyncio.sleep(1)

                for i, player in enumerate(other_players):
                    if chat.discussing_stage and len(game.players) > 2:
                        await bot.unpin_chat_message(chat_id=player.uid, message_id=game.role_message[player.uid])
                        await bot.delete_message(chat_id=player.uid, message_id=game.role_message[player.uid])

                    time = get_time(chat.guessing_time, i18n)

                    role_message = await bot.send_message(chat_id=player.uid, text=i18n.get("guess_word", player=get_username(guessing_player.uid, guessing_player.first_name, guessing_player.username), need_to_skip=game.need_to_skip, skipped=0, time=time, role='', suggested=''), reply_markup=skip_markup)
                    
                    game.role_message[int(player.uid)] = role_message.message_id
                    await db.commit()
                    
                    await asyncio.sleep(1)
                    await role_message.pin(disable_notification=True)
                    
                game.stage = 'guess'
                await db.commit()

                while True:
                    await db.refresh(game)
                    if not game.guessed_words:
                        await asyncio.sleep(1)
                        continue
                    game.guessing_end = datetime.now() + timedelta(seconds=chat.guessing_time)
                    await db.commit()
                    break

                while True:
                    await db.refresh(game)
                    remained = int((game.guessing_end - datetime.now()).total_seconds())

                    if remained <= 0 or len(game.skip) >= game.need_to_skip:
                        game.skip.clear()
                        await db.commit()
                        break

                    if remained in [5, 15, 30, 45, 60, 75, 90, 105, 120, 135, 150, 165, 180]:
                        if remained == chat.guessing_time:
                            continue
                        time = get_time(remained, i18n)
                        for i, player in enumerate(other_players):
                            role = game.guessed_words.get(player.uid, None)

                            role_text = i18n.get('role', role=role, br='\n') if role else ''

                            roles = list(game.guessed_words.values())
                            suggested = ''
                            for i, role in enumerate(roles, start=1):
                                suggested += f"{role}" if i == len(roles) else f"{role}, "

                            suggested_text = i18n.get('suggested', br='\n\n', roles=suggested) if roles else ''

                            await bot.send_message(chat_id=player.uid, text=i18n.get('stage_timer', remained=get_time(remained, i18n)))
                    
                    await asyncio.sleep(1)

                await db.refresh(game)

                if len(game.guessed_words) <= 2 or not chat.voting_stage:
                    role = random.choice(list(game.guessed_words.values())) if len(game.guessed_words) >= 2 else list(game.guessed_words.values())[0]

                    game.words[game.guessing_player] = role
                    game.guessed_words.clear()
                    game.guessing_end = None
                    game.voting_end = None
                    game.discussion_end = None
                    await db.commit()

                    if game.index >= len(game.players):
                        await game.start_play(m, bot, other_players, role, db, i18n)

                        break
                    else:
                        next_player = game.players[game.index]
                        for i, player in enumerate(other_players):
                            await bot.edit_message_text(text=i18n.get('word_hidden', role=role, player=get_username(guessing_player.uid, guessing_player.first_name, guessing_player.username), next=i18n.get('next', next_player=get_username(next_player.uid, next_player.first_name, next_player.username), br='\n\n')), chat_id=player.uid, message_id=game.role_message[player.uid])
                            await bot.unpin_chat_message(chat_id=player.uid, message_id=game.role_message[player.uid])
                        
                        game.role_message.clear()
                        await db.commit()
                        await asyncio.sleep(1)
                        continue
                
                game.stage = 'vote'
                await db.commit()

                for i, player in enumerate(other_players):
                    await bot.unpin_chat_message(chat_id=player.uid, message_id=game.role_message[player.uid])
                    await bot.delete_message(chat_id=player.uid, message_id=game.role_message[player.uid])

                    time = get_time(chat.voting_time, i18n)

                    role_message = await bot.send_message(chat_id=player.uid, text=i18n.get("vote_word", player=get_username(guessing_player.uid, guessing_player.first_name, guessing_player.username), need_to_skip=game.need_to_skip, skipped=0, time=time, vote=''), reply_markup=voting_markup(game.guessed_words, game.id, player.uid, i18n))
                    game.role_message[player.uid] = role_message.message_id
                    await db.commit()
                    
                    await asyncio.sleep(1)
                    await role_message.pin(disable_notification=True)

                while True:
                    await db.refresh(game)
                    if not game.votes:
                        await asyncio.sleep(1)
                        continue
                    game.voting_end = datetime.now() + timedelta(seconds=chat.voting_time)
                    await db.commit()
                    break

                while True:
                    await db.refresh(game)
                    remained = int((game.voting_end - datetime.now()).total_seconds())
                    
                    if remained <= 0 or len(game.skip) >= game.need_to_skip:
                        game.skip.clear()
                        await db.commit()
                        break

                    if remained in [5, 15, 30, 45, 60, 75, 90, 105, 120, 135, 150, 165, 180]:
                        if remained == chat.voting_time:
                            continue
                        time = get_time(remained, i18n)
                        for i, player in enumerate(other_players):                    
                            vote = game.guessed_words.get(game.votes.get(player.uid, ''), None)
                            vote_text = i18n.get('vote', vote=vote, br='\n\n') if vote else ''

                            await bot.send_message(chat_id=player.uid, text=i18n.get('stage_timer', remained=get_time(remained, i18n)))

                    await asyncio.sleep(1)

                votes = {uid: list(game.votes.values()).count(uid) for uid in game.guessed_words.keys()}
                value_votes = {v: k for k, v in votes.items()}

                sort_votes = dict(sorted(votes.items(), key=lambda item: item[1], reverse=True))

                vote_count = list(sort_votes.values())
                higher_vote = vote_count[0]

                if vote_count.count(higher_vote) > 1:
                    higher_votes = [key for key, value in votes.items() if value == higher_vote]
                    role = game.guessed_words.get(random.choice(higher_votes))  
                else:
                    role = game.guessed_words.get(value_votes.get(higher_vote))

                game.words[guessing_player.uid] = role
                game.guessed_words.clear()
                game.votes.clear()
                game.guessing_end = None
                game.voting_end = None
                game.discussion_end = None
                await db.commit()
                
                if game.index >= len(game.players):
                    await game.start_play(m, bot, other_players, role, db, i18n)

                    break
                else:
                    next_player = game.players[game.index]
                    for i, player in enumerate(other_players):
                        await bot.edit_message_text(text=i18n.get('word_hidden', role=role, player=get_username(guessing_player.uid, guessing_player.first_name, guessing_player.username), next=i18n.get('next', next_player=get_username(next_player.uid, next_player.first_name, next_player.username), br='\n\n')), chat_id=player.uid, message_id=game.role_message[player.uid])
                        await bot.unpin_chat_message(chat_id=player.uid, message_id=game.role_message[player.uid])
                    
                    game.role_message.clear()
                    await db.commit()
                    await asyncio.sleep(1)
    else:
        await m.answer(i18n.get('game_already_started'))

@router.message(Command('start_game'), GroupFilter())
async def start_game_cmd(m: Message, db: Database, chat: Chat):
    await m.delete()

    chat.active_game.time_to_start = datetime.now()
    await db.commit()

@router.callback_query(F.data.startswith("join_game:"))
async def join_game_call(call: CallbackQuery, bot: Bot, i18n: I18nContext, db: Database, user: User):
    game_id = int(call.data.split(':')[1])
    if not user.banned_bot:
        if not user.game or not user.game.active:
            game = await db.get_game(game_id)
            if len(game.players) == 8:
                await call.answer(i18n.get("max_players"), True)
                return
            
            if not user in game.players:
                user.game = game
                await db.commit()
                await call.answer(i18n.get("you_joined"))
                
                players = ''
                for index, player in enumerate(game.players, start=1):                                                      
                    username = get_username(player.uid, player.first_name, player.username)
                    players += f"{username}" if index == len(game.players) else f"{username}, "     
                
                remained = int((game.time_to_start - datetime.now()).total_seconds())
                min, sec = divmod(remained, 60)
                time = i18n.get('timer_with_min', min=min, sec=sec) if min else i18n.get('timer_without_min', sec=sec)
                
                await bot.edit_message_text(text=i18n.get('join_game_reg', players=players, quan=len(game.players), max_quan=user.game.chat.max_quan, time=time), chat_id=call.message.chat.id, message_id=game.game_message, reply_markup=join_game_kb(i18n, game.id))
            else:
                await call.answer(i18n.get("already_joined"), True)
        else:
            await call.answer(i18n.get("already_joined"), True)
    else:
        await call.answer(i18n.get("join_game_bot_banned"), True)

@router.message(Command('stop'), GroupFilter())
async def stop_game_cmd(m: Message, bot: Bot, i18n: I18nContext, db: Database, user: User, chat: Chat):
    await m.delete()

    active = False if not chat.active_game else chat.active_game.active

    if active:
        await db.session.delete(chat.active_game)
        await db.commit()

        await bot.delete_message(chat_id=chat.chat_id, message_id=chat.active_game.game_message)
        await m.answer(i18n.get('game_stopped'))

@router.message(Command('leave'))
async def leave_game_cmd(m: Message, bot: Bot, i18n: I18nContext, db: Database, user: User): 
    await m.delete()

    if not user.game.started:
        i18n.locale = user.language
        if user.game:
            game = user.game
            user.game = None
            await db.commit()
            
            await bot.send_message(user.uid, i18n.get('you_left'))
            
            players = ''
            for index, player in enumerate(game.players, start=1):                                                      
                username = get_username(player.uid, player.first_name, player.username)
                players += f"{username}" if index == len(game.players) else f"{username}, "     
            
            remained = int((game.time_to_start - datetime.now()).total_seconds())
            time = get_time(remained, i18n)

            text = i18n.get('join_game_reg', players=players, quan=len(game.players), max_quan=game.chat.max_quan, time=time) if game.players else i18n.get('join_game', quan=len(game.players), max_quan=game.chat.max_quan, time=time)

            i18n.locale = user.game.chat.language
            await bot.edit_message_text(text, chat_id=game.chat_id, message_id=game.game_message, reply_markup=join_game_kb(i18n, game.id))
        else:
            await bot.send_message(user.uid, i18n.get('you_dont_in_game'))
    else:
        pass

@router.callback_query(F.data.startswith('skip_stage:'))
async def skip_stage_call(call: CallbackQuery, bot: Bot, i18n: I18nContext, db: Database, user: User, chat: Chat):
    game = user.game
    if not game.id == int(call.data.split(':')[1]):
        await call.answer()
        return
    
    if user.uid not in game.skip:
        guessing_player = await db.get_user(game.guessing_player)
        other_players = [await db.get_user(uid) for uid in game.other_players]
        skip_markup = skip_stage_kb(game.id, i18n)

        match game.stage:
            case 'discuss':
                game.skip.append(user.uid)
                time = get_time(game.chat.discussing_time, i18n)
                for i, player in enumerate(other_players):
                    await bot.edit_message_text(text=i18n.get('discuss_about_word', player=get_username(guessing_player.uid, guessing_player.first_name, guessing_player.username), need_to_skip=game.need_to_skip, skipped=len(game.skip), time=time), chat_id=player.uid, message_id=game.role_message[player.uid], reply_markup=skip_markup)
            case 'guess':
                if game.guessed_words:
                    game.skip.append(user.uid)

                    time = get_time(game.chat.guessing_time, i18n)

                    roles = set(game.guessed_words.values())
                    suggested = ''
                    for i, role in enumerate(roles, start=1):
                        suggested += f"{role}" if i == len(roles) else f"{role}, "

                    suggested_text = i18n.get('suggested', br='\n\n', roles=suggested)
                    
                    for p in other_players:
                        role = game.guessed_words.get(p.uid, None)
                        role_text = i18n.get('role', role=role, br='\n') if role else ''
                        await bot.edit_message_text(text=i18n.get('guess_word', player=get_username(guessing_player.uid, guessing_player.first_name, guessing_player.username), need_to_skip=game.need_to_skip, skipped=len(game.skip), time=time, suggested=suggested_text, role=role_text, br='\n'), chat_id=p.uid, message_id=game.role_message[p.uid], reply_markup=skip_stage_kb(game.id, i18n))
                else:
                    await call.answer(i18n.get('cannot_skip_guessing_stage_without_roles'), True)
            case 'vote':
                if game.votes:
                    game.skip.append(user.uid)

                    vote = game.guessed_words.get(vote, None)
                    vote_text = i18n.get('vote', vote=vote, br='\n\n')

                    time = get_time(game.chat.voting_time, i18n)

                    await call.answer(i18n.get('you_voted', vote=vote))
                    await bot.edit_message_text(text=i18n.get('vote_word', player=get_username(guessing_player.uid, guessing_player.first_name, guessing_player.username), need_to_skip=game.need_to_skip, skipped=len(game.skip), time=time, vote=vote_text), chat_id=call.from_user.id, message_id=call.message.message_id, reply_markup=voting_markup(game.guessed_words, game.id, user.uid, i18n))
                else:
                    await call.answer(i18n.get('cannot_skip_voting_stage_without_votes'), True)

        await db.commit()

    else:
        await call.answer(i18n.get('you_already_skipped'), True)


@router.message(StageFilter("guess"), F.reply_to_message, F.chat.type == ChatType.PRIVATE)
async def player_guessed(m: Message, bot: Bot, state: FSMContext, i18n: I18nContext, db: Database, chat: Chat, user: User):
    players = user.game.other_players
    other_players = [p for p in players if p != m.from_user.id]

    need_to_skip = round(len(players) / 2)
    
    if m.from_user.id in players:
        game = user.game

        replied = m.reply_to_message
        if replied.message_id == game.role_message[user.uid]:
            time = get_time(game.chat.guessing_time, i18n)

            game.guessed_words[user.uid] = m.text
            player = await db.get_user(game.guessing_player)
            await db.commit()

            roles = set(game.guessed_words.values())
            suggested = ''
            for i, role in enumerate(roles, start=1):
                suggested += f"{role}" if i == len(roles) else f"{role}, "

            suggested_text = i18n.get('suggested', br='\n\n', roles=suggested)
            
            for p in players:
                role = game.guessed_words.get(p, None)
                role_text = i18n.get('role', role=role, br='\n') if role else ''
                await bot.edit_message_text(text=i18n.get('guess_word', player=get_username(player.uid, player.first_name, player.username), need_to_skip=game.need_to_skip, skipped=len(game.skip), time=time, suggested=suggested_text, role=role_text, br='\n'), chat_id=p, message_id=game.role_message[p], reply_markup=skip_stage_kb(game.id, i18n))
    else:
        pass

@router.message(StageFilter('discuss', 'guess', 'play'), F.chat.type == ChatType.PRIVATE)
async def player_message(m: Message, state: FSMContext, bot: Bot, user: User):
    players = user.game.other_players
    other_players = [p for p in players if p != m.from_user.id]

    if m.from_user.id in players:
        for player in other_players:
            await m.forward(chat_id=player)
    else:
        pass

@router.callback_query(StageFilter('vote'), F.data.startswith('vote_role:'))
async def vote_role_call(call: CallbackQuery, bot: Bot, i18n: I18nContext, db: Database, user: User, chat: Chat):
    data = call.data.split(":")
    vote = int(data[1])

    game = user.game
    player = await db.get_user(game.guessing_player)

    if game.id == int(data[2]):
        if game.stage == 'vote':

            if not user.uid in game.already_voted:
                game.votes[user.uid] = vote
                game.already_voted.append(user.uid)

            elif user.uid in game.already_voted and game.votes.get(user.uid) != vote:
                game.votes[user.uid] = vote
            else:
                await call.answer(i18n.get("you_already_voted_it"))
                return

            vote = game.guessed_words.get(vote, None)
            vote_text = i18n.get('vote', vote=vote, br='\n\n')

            await db.commit()

            time = get_time(game.chat.voting_time, i18n)

            await call.answer(i18n.get('you_voted', vote=vote))
            await bot.edit_message_text(text=i18n.get('vote_word', player=get_username(player.uid, player.first_name, player.username), need_to_skip=game.need_to_skip, skipped=len(game.skip), time=time, vote=vote_text), chat_id=call.from_user.id, message_id=call.message.message_id, reply_markup=voting_markup(game.guessed_words, game.id, user.uid, i18n))

@router.callback_query(F.data.startswith("user_questions:"))
async def user_question_call(call: CallbackQuery, i18n: I18nContext, db: Database, chat: Chat, user: User):
    action = call.data.split(':')[1]
    id = int(call.data.split(':')[2])

    if id == user.game.id:
        if user.game.stage != 'ended':
            match action:
                case 'show':
                    if user.game.questions:
                        questions = ''
                        for question in user.game.questions[user.uid]:
                            questions += f"<code>{question}</code> \u2014 <code>{i18n.get(f'{user.game.questions[user.uid].get(question)}_answer')}</code>\n\n"            

                        await call.answer()
                        await call.message.edit_text(i18n.get("user_questions", questions=questions), reply_markup=game_question_back(user.game.id, i18n))
                    else:
                        await call.answer(i18n.get('not_questions'))

                case "back":
                    roles = ''
                    game = user.game
                    game = await db.get_game(game.id)
                    for p in game.players:
                        if user.uid != p.uid:
                            roles += f'{get_username(p.uid, p.first_name, p.username)} \u2014 <code>{user.game.words[p.uid]}</code>\n'
                        else:
                            roles += f"{get_username(p.uid, p.first_name, p.username)} \u2014 <code>***</code>\n"

                    await call.answer()
                    await call.message.edit_text(i18n.get('all_words_hidden', roles=roles), reply_markup=game_questions(user.game.id, i18n))
        else:
            await call.answer(i18n.get('game_ended_answer', True))

@router.message(StageFilter('play'), F.reply_to_message, GroupFilter())
async def question_handler(m: Message, bot: Bot, i18n: I18nContext, db: Database, user: User, chat: Chat):
    game = chat.active_game
    if game.active:
        if game.game_message == m.reply_to_message.message_id:
            if user.uid == game.role_players[game.index]:
                ask_message = await m.answer(text=i18n.get('question_message', player=get_username(user.uid, user.first_name, user.username), question=m.text.capitalize()), reply_markup=answer_kb(i18n))
                await ask_message.pin(disable_notification=True)

                game.question_message = ask_message.message_id
                game.now_question = m.text.capitalize()
                game.questions.setdefault(user.uid, {})[m.text.capitalize()] = 'none'
                game.now_questions[game.now_question] = 'none'

                await db.commit()

@router.callback_query(StageFilter('play'), F.data.startswith('answer:'))
async def answer_question_call(call: CallbackQuery, bot: Bot, i18n: I18nContext, db: Database, chat: Chat):
    game = chat.active_game
    if game.active:
        data = call.data.split(':')

        answer = data[1]
        player = await db.get_user(game.role_players[game.index])

        last_players = [await db.get_user(uid) for uid in game.role_players]
        last_players_text = ''
        for index, p in enumerate(last_players, start=1):
            username = get_username(player.uid, player.first_name, player.username)
            last_players_text += f"{username}" if index == len(game.role_players) else f"{username}, "   

        if call.from_user.id in [p.uid for p in game.players]:
            if player.uid != call.from_user.id:
                match answer:
                    case "yes":
                        questions = game.questions[player.uid]
                        questions[game.now_question] = 'yes'
                        game.now_questions[game.now_question] = 'yes'
                        game.questions[player.uid] = questions
                        
                        await db.commit()

                        if len(game.role_players) == 1:
                            await bot.edit_message_text(chat_id=chat.chat_id, message_id=game.question_message, text=i18n.get('question_answer', player=get_username(player.uid, player.first_name, player.username), question=game.now_question, answer=i18n.get('yes_answer')))
                            await bot.unpin_chat_message(chat_id=chat.chat_id, message_id=game.question_message)
                            
                            return

                        if game.yes_answers == chat.max_yes:
                            game.index = 0 if game.index + 1 == len(game.role_players) else game.index + 1
                            game.now_questions.clear()

                            await bot.edit_message_text(chat_id=chat.chat_id, message_id=game.question_message, text=i18n.get('question_answer', player=get_username(player.uid, player.first_name, player.username), question=game.now_question, answer=i18n.get('yes_answer')))
                            await bot.unpin_chat_message(chat_id=chat.chat_id, message_id=game.question_message)
                            
                            await bot.edit_message_text(chat_id=chat.chat_id, message_id=game.game_message, text=i18n.get('ask_question_player', player=get_username(player.uid, player.first_name, player.username), now=chat.max_yes, max=chat.max_yes, last_players=last_players_text))
                            await bot.unpin_chat_message(chat_id=chat.chat_id, message_id=game.game_message)

                            next_player = await db.get_user(game.role_players[game.index])

                            ask_message = await bot.send_message(chat_id=chat.chat_id, text=i18n.get('ask_question_player', player=get_username(next_player.uid, next_player.first_name, next_player.username), now=0, max=chat.max_yes, last_players=last_players_text))
                            await ask_message.pin(True)

                            game.game_message = ask_message.message_id

                            await db.commit()
                        else:                        
                            await bot.edit_message_text(chat_id=chat.chat_id, message_id=game.question_message, text=i18n.get('question_answer', player=get_username(player.uid, player.first_name, player.username), question=game.now_question, answer=i18n.get('yes_answer')))
                            await bot.unpin_chat_message(chat_id=chat.chat_id, message_id=game.question_message)
                            
                            await bot.edit_message_text(chat_id=chat.chat_id, message_id=game.game_message, text=i18n.get('ask_question_player', player=get_username(player.uid, player.first_name, player.username), now=game.yes_answers, max=chat.max_yes, last_players=last_players_text))

                    case 'no':
                        questions = game.questions[player.uid]
                        questions[game.now_question] = 'no'
                        game.questions[player.uid] = questions
                        
                        if len(game.role_players) == 1:
                            await bot.edit_message_text(chat_id=chat.chat_id, message_id=game.question_message, text=i18n.get('question_answer', player=get_username(player.uid, player.first_name, player.username), question=game.now_question, answer=i18n.get('yes_answer')))
                            await bot.unpin_chat_message(chat_id=chat.chat_id, message_id=game.question_message)
                            
                            return

                        game.index = 0 if game.index + 1 == len(game.role_players) else game.index + 1

                        await bot.edit_message_text(chat_id=chat.chat_id, message_id=game.question_message, text=i18n.get('question_answer', player=get_username(player.uid, player.first_name, player.username), question=game.now_question, answer=i18n.get('no_answer')))
                        await bot.unpin_chat_message(chat_id=chat.chat_id, message_id=game.question_message)

                        await bot.unpin_chat_message(chat_id=chat.chat_id, message_id=game.game_message)

                        next_player = await db.get_user(game.role_players[game.index])

                        ask_message = await bot.send_message(chat_id=chat.chat_id, text=i18n.get('ask_question_player', player=get_username(next_player.uid, next_player.first_name, next_player.username), now=0, max=chat.max_yes, last_players=last_players_text))
                        await ask_message.pin(True)

                        game.game_message = ask_message.message_id
                        game.now_questions.clear()

                        await db.commit()
                    case 'does_not_matter':
                        questions = game.questions[player.uid]
                        questions[game.now_question] = 'does_not_matter'
                        game.questions[player.uid] = questions

                        if len(game.role_players) == 1:
                            await bot.edit_message_text(chat_id=chat.chat_id, message_id=game.question_message, text=i18n.get('question_answer', player=get_username(player.uid, player.first_name, player.username), question=game.now_question, answer=i18n.get('yes_answer')))
                            await bot.unpin_chat_message(chat_id=chat.chat_id, message_id=game.question_message)
                            
                            return

                        await bot.edit_message_text(chat_id=chat.chat_id, message_id=game.question_message, text=i18n.get('question_answer', player=get_username(player.uid, player.first_name, player.username), question=game.now_question, answer=i18n.get('does_not_matter_answer')))
                        await bot.unpin_chat_message(chat_id=chat.chat_id, message_id=game.question_message)

                        await db.commit()
            else:
                await call.answer()
    else:
        await call.answer()

@router.message(StageFilter('play'), Command('iam'), GroupFilter())
async def iam_cmd(m: Message, bot: Bot, command: CommandObject, i18n: I18nContext, db: Database, user: User, chat: Chat):
    game = chat.active_game
    yo = False
    if game.active:
        if user.uid in game.role_players:
            if user.uid == game.role_players[game.index]:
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

                await bot.delete_message(chat_id=chat.chat_id, message_id=game.game_message) 
                
                if game.role_players:
                    if not yo:
                        player = await db.get_user(game.role_players[game.index])

                        last_players = [await db.get_user(uid) for uid in game.role_players]
                        last_players_text = ''
                        for index, p in enumerate(last_players, start=1):
                            username = get_username(player.uid, player.first_name, player.username)
                            last_players_text += f"{username}" if index == len(game.role_players) else f"{username}, "   

                        ask_message = await m.answer(i18n.get('ask_question_player', player=get_username(player.uid, player.first_name, player.username), now=0, max=chat.max_yes, last_players=last_players_text))
                        await ask_message.pin(True)

                        game.game_message = ask_message.message_id
                        game.now_questions.clear()
                        await db.commit()

                        with suppress(TelegramBadRequest):
                            await bot.unpin_chat_message(chat_id=chat.chat_id, message_id=game.question_message)
                else:
                    await game.end_game(m, bot, db, i18n)
            else:
                await m.answer(i18n.get('isnt_your_turn'))