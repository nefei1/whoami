from contextlib import suppress

from aiogram import Bot, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message
from aiogram_i18n import I18nContext

from bot.data import SettingsData
from bot.db.models import Chat, Database, User
from bot.filters import AdminFilter, GroupFilter
from bot.keyboards.builders import (
    chat_settings,
    max_yes_kb,
    settings_lang_markup,
    timer_markup,
)
from bot.utils.func import get_time, replace_entities

router = Router()


@router.message(Command('settings'), AdminFilter(), GroupFilter())
async def chat_settings_cmd(
    m: Message,
    bot: Bot,
    i18n: I18nContext,
    user: User,
    db: Database,
    chat: Chat,
):
    active = chat.active_game.active if chat.active_game else False
    if not active:
        await m.delete()

        i18n.locale = user.language

        language = "Русский" if chat.language == 'ru' else "English"

        timer = get_time(chat.timer, i18n)

        discussing_stage = i18n.get("discussing_stage_on") if chat.discussing_stage else i18n.get('discussing_stage_off')
        voting_stage = i18n.get("voting_stage_on") if chat.voting_stage else i18n.get('voting_stage_off')

        discussing_time = get_time(chat.discussing_time, i18n)
        submission_time = get_time(chat.submission_time, i18n)
        voting_time = get_time(chat.voting_time, i18n)

        await bot.send_message(
            chat_id=m.from_user.id,
            text=i18n.get(
            'chat_settings',
            title=chat.title,
            id=str(chat.chat_id),
            timer=timer,
            language=language,
            max_quan=chat.max_quan,
            discussing_stage=discussing_stage,
            voting_stage=voting_stage,
            discussing_time=discussing_time,
            submission_time=submission_time,
            voting_time=voting_time,
            max_yes=chat.max_yes,
        ),
            reply_markup=chat_settings(chat.chat_id, i18n),
        )
    else:
        await bot.send_message(chat_id=m.from_user.id, text=i18n.get("settings_active_game"))


@router.callback_query(SettingsData.filter())
async def chat_settings_call(
    call: CallbackQuery,
    bot: Bot,
    callback_data: SettingsData,
    i18n: I18nContext,
    user: User,
    db: Database,
):
    chat_id = callback_data.id
    chat = await db.get_chat(chat_id)

    active = chat.active_game.active if chat.active_game else False
    if not active:
        setting = callback_data.setting
        arg = callback_data.arg

        chat = await db.get_chat(chat_id)
        language = "Русский" if chat.language == 'ru' else "English"

        match setting:
            case 'language':
                language = "Русский" if chat.language == 'ru' else "English"
                await call.message.edit_text(
                    text=i18n.get('choose_lang_settings', now=language),
                    reply_markup=settings_lang_markup(chat_id, i18n),
                )
            case 'timer':
                await call.message.edit_text(
                    text=i18n.get('chat_timer_choose', timer=get_time(chat.timer, i18n)),
                    reply_markup=timer_markup(chat_id, 'chat_time_choose', i18n),
                )
            case 'max_quan':
                await call.answer(i18n.get('coming_soon'))
            case 'discussing_time':
                await call.message.edit_text(
                    text=i18n.get(
                    'discussing_time_choose',
                    time=get_time(chat.discussing_time, i18n),
                ),
                    reply_markup=timer_markup(chat_id, 'discussing_time_choose', i18n),
                )
            case 'submission_time' | 'guessing_time':
                await call.message.edit_text(
                    text=i18n.get(
                    'submission_time_choose',
                    time=get_time(chat.submission_time, i18n),
                ),
                    reply_markup=timer_markup(chat_id, 'submission_time_choose', i18n),
                )
            case 'voting_time':
                await call.message.edit_text(
                    text=i18n.get('voting_time_choose', time=get_time(chat.voting_time, i18n)),
                    reply_markup=timer_markup(chat_id, 'voting_time_choose', i18n),
                )
            case "max_yes":
                await call.message.edit_text(
                    text=i18n.get('max_yes_choose', max_yes=chat.max_yes),
                    reply_markup=max_yes_kb(chat_id, i18n),
                )
            case 'max_yes_choose':
                if chat.max_yes == int(arg):
                    await call.answer()
                    return

                chat.max_yes = int(arg)
                await db.commit()

                await call.answer(i18n.get('setting_choosen', setting=arg))
                await call.message.edit_text(
                    text=i18n.get('max_yes_choose', max_yes=chat.max_yes),
                    reply_markup=max_yes_kb(chat_id, i18n),
                )
            case 'discussing_stage':
                chat.discussing_stage = not chat.discussing_stage
                await db.commit()

                language = "Русский" if chat.language == 'ru' else "English"

                timer = get_time(chat.timer, i18n)

                discussing_stage = i18n.get("discussing_stage_on") if chat.discussing_stage else i18n.get('discussing_stage_off')
                voting_stage = i18n.get("voting_stage_on") if chat.voting_stage else i18n.get('voting_stage_off')

                discussing_time = get_time(chat.discussing_time, i18n)
                submission_time = get_time(chat.submission_time, i18n)
                voting_time = get_time(chat.voting_time, i18n)

                await call.message.edit_text(
                    text=i18n.get(
                    'chat_settings',
                    title=chat.title,
                    id=str(chat.chat_id),
                    timer=timer,
                    language=language,
                    max_quan=chat.max_quan,
                    discussing_stage=discussing_stage,
                    voting_stage=voting_stage,
                    discussing_time=discussing_time,
                    submission_time=submission_time,
                    voting_time=voting_time,
                    max_yes=chat.max_yes,
                ),
                    reply_markup=chat_settings(chat.chat_id, i18n),
                )
            case 'voting_stage':
                chat.voting_stage = not chat.voting_stage
                await db.commit()

                language = "Русский" if chat.language == 'ru' else "English"

                timer = get_time(chat.timer, i18n)

                discussing_stage = i18n.get("discussing_stage_on") if chat.discussing_stage else i18n.get('discussing_stage_off')
                voting_stage = i18n.get("voting_stage_on") if chat.voting_stage else i18n.get('voting_stage_off')

                discussing_time = get_time(chat.discussing_time, i18n)
                submission_time = get_time(chat.submission_time, i18n)
                voting_time = get_time(chat.voting_time, i18n)

                await call.message.edit_text(
                    text=i18n.get(
                    'chat_settings',
                    title=chat.title,
                    id=str(chat.chat_id),
                    timer=timer,
                    language=language,
                    max_quan=chat.max_quan,
                    discussing_stage=discussing_stage,
                    voting_stage=voting_stage,
                    discussing_time=discussing_time,
                    submission_time=submission_time,
                    voting_time=voting_time,
                    max_yes=chat.max_yes,
                ),
                    reply_markup=chat_settings(chat.chat_id, i18n),
                )
            case "chat_time_choose":
                if chat.timer == int(arg):
                    await call.answer()
                    return

                chat.timer = int(arg)
                await db.commit()

                await call.answer(
                    i18n.get(
                    'setting_choosen',
                    setting=replace_entities(get_time(chat.timer, i18n)),
                ),
                )
                await call.message.edit_text(
                    text=i18n.get("chat_timer_choose", timer=get_time(chat.timer, i18n)),
                    reply_markup=timer_markup(chat_id, 'chat_time_choose', i18n),
                )
            case 'discussing_time_choose':
                if chat.discussing_time == int(arg):
                    await call.answer()
                    return

                chat.discussing_time = int(arg)
                await db.commit()

                await call.answer(
                    i18n.get(
                    'setting_choosen',
                    setting=replace_entities(get_time(chat.discussing_time, i18n)),
                ),
                )
                await call.message.edit_text(
                    text=i18n.get(
                    'discussing_time_choose',
                    time=get_time(chat.discussing_time, i18n),
                ),
                    reply_markup=timer_markup(chat_id, 'discussing_time_choose', i18n),
                )
            case 'submission_time_choose' | 'guessing_time_choose':
                if chat.submission_time == int(arg):
                    await call.answer()
                    return

                chat.submission_time = int(arg)
                await db.commit()

                await call.answer(
                    i18n.get(
                    'setting_choosen',
                    setting=replace_entities(get_time(chat.submission_time, i18n)),
                ),
                )
                await call.message.edit_text(
                    text=i18n.get(
                    'submission_time_choose',
                    time=get_time(chat.submission_time, i18n),
                ),
                    reply_markup=timer_markup(chat_id, 'submission_time_choose', i18n),
                )
            case 'voting_time_choose':
                if chat.voting_time == int(arg):
                    await call.answer()
                    return

                chat.voting_time = int(arg)
                await db.commit()

                await call.answer(
                    i18n.get(
                    'setting_choosen',
                    setting=replace_entities(get_time(chat.voting_time, i18n)),
                ),
                )
                await call.message.edit_text(
                    text=i18n.get('voting_time_choose', time=get_time(chat.voting_time, i18n)),
                    reply_markup=timer_markup(chat_id, 'voting_time_choose', i18n),
                )
            case 'set_language':
                if chat.language == arg:
                    await call.answer()
                    return

                chat.language = arg
                await db.commit()

                language = "Русский" if chat.language == 'ru' else "English"
                with suppress(TelegramBadRequest):
                    await call.answer(i18n.get('setting_choosen', setting=language))
                    await call.message.edit_text(
                        text=i18n.get('choose_lang_settings', now=language),
                        reply_markup=settings_lang_markup(chat_id, i18n),
                    )
            case 'back':
                timer = get_time(chat.timer, i18n)

                discussing_stage = i18n.get("discussing_stage_on") if chat.discussing_stage else i18n.get('discussing_stage_off')
                voting_stage = i18n.get("voting_stage_on") if chat.voting_stage else i18n.get('voting_stage_off')

                discussing_time = get_time(chat.discussing_time, i18n)
                submission_time = get_time(chat.submission_time, i18n)
                voting_time = get_time(chat.voting_time, i18n)

                await call.message.edit_text(
                    text=i18n.get(
                    'chat_settings',
                    title=chat.title,
                    id=str(chat.chat_id),
                    timer=timer,
                    language=language,
                    max_quan=chat.max_quan,
                    discussing_stage=discussing_stage,
                    voting_stage=voting_stage,
                    discussing_time=discussing_time,
                    submission_time=submission_time,
                    voting_time=voting_time,
                    max_yes=chat.max_yes,
                ),
                    reply_markup=chat_settings(chat.chat_id, i18n),
                )
    else:
        await call.answer(replace_entities(i18n.get('settings_active_game')), True)
