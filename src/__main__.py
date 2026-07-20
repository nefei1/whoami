import os
import sys
import asyncio
from contextlib import suppress
from loguru import logger
from aiohttp import web
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application
from aiogram import Dispatcher, Bot
from aiogram.fsm.strategy import FSMStrategy
from aiogram.fsm.storage.redis import RedisStorage
from aiogram.enums import ParseMode 
from aiogram.client.default import DefaultBotProperties
from aiogram_i18n import I18nMiddleware
from aiogram_i18n.cores.fluent_runtime_core import FluentRuntimeCore

from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from sqlalchemy import text

from src.db.models import Database
from src.middlewares.ban import BanMiddleware
from src.settings import Settings
from src.handlers import get_routers
from src.keyboards.builders import settings_lang_markup
from src.middlewares import DbMiddleware, Throttling, MainMiddleware
from src.db import Base, I18nManager
from src.keyboards import set_commands
from src.middlewares import unhandled
from src.middlewares.unhandled import UnhandledMiddleware
from src.utils.func import custon_log, filter_level, format_filter, custon_log

async def init_db(dp: Dispatcher, settings: Settings):
    engine = create_async_engine(settings.psql_url(), pool_size=50, max_overflow=100, pool_timeout=30)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        query = text("SELECT VERSION() as ver")
        res = await conn.execute(query)
        version = res.scalars().one()

    sessionmaker = async_sessionmaker(engine, autoflush=False, expire_on_commit=False)
    dp['sessionmaker'] = sessionmaker

    dp.update.outer_middleware(DbMiddleware(sessionmaker=sessionmaker))

    logger.info(f"Succesfully connected to database\nVersion - {version}")

def init_loggers(dp: Dispatcher):
    logger.debug = custon_log(logger.debug)
    logger.error = custon_log(logger.error)
    logger.info = custon_log(logger.info)
    
    info_path = 'logs/info.log'
    debug_path = 'logs/debug.log'
    error_path = 'logs/error.log'
    unhandled_path = 'logs/unhandled.log'

    logger.level("UNHANDLED", no=38)

    logger.remove()

    logger.add(sys.stderr, format=format_filter)
    logger.add(info_path, filter=lambda record: filter_level(record, level='INFO'), format=format_filter, rotation="100MB")
    logger.add(debug_path, filter=lambda record: filter_level(record, level='DEBUG'), format=format_filter, rotation="100MB")
    logger.add(error_path, filter=lambda record: filter_level(record, level='ERROR'), format=format_filter,  rotation="100MB")
    logger.add(unhandled_path, filter=lambda record: filter_level(record, level='UNHANDLED'), format=format_filter,  rotation="100MB")

    logger.unhandled = lambda *a, **kw: logger.log("UNHANDLED", *a, *kw)
    logger.unhandled = custon_log(logger.unhandled)
    
def init_middlewares(dp: Dispatcher):
    dp.update.outer_middleware(MainMiddleware())
    dp.update.outer_middleware(UnhandledMiddleware())
    dp.message.middleware(Throttling(1))
    dp.message.middleware(BanMiddleware())
    dp.callback_query.middleware(BanMiddleware())

async def main():
    settings = Settings()

    bot = Bot(settings.bot_token.get_secret_value(), default=DefaultBotProperties(parse_mode=ParseMode.HTML, link_preview_is_disabled=True))

    storage = RedisStorage(redis=settings.redis_dsn()) if settings.redis_dsn() else None
    dp = Dispatcher(
        settings=settings,
        storage=storage
        )

    locales_path = os.path.join(os.path.abspath(__name__).replace(__name__, ''), "locales/{locale}/LC_MESSAGES")
    i18n_middleware = I18nMiddleware(core=FluentRuntimeCore(path=locales_path), manager=I18nManager())

    init_loggers(dp)
    await init_db(dp, settings)
    init_middlewares(dp)

    i18n_middleware.setup(dispatcher=dp)

    dp.startup.register(startup)
    dp.shutdown.register(shutdown)

    handler_routers = get_routers()
    dp.include_routers(handler_routers)

    await set_commands(bot)
    scheduker = AsyncIOScheduler()

    if settings.webhooks:
        app = web.Application()
        webhook_requests_handler = SimpleRequestHandler(
            dispatcher=dp,
            bot=bot
        ).register(app, '/webhook')

        setup_application(app, dp, bot=bot)

        await bot.delete_webhook(drop_pending_updates=True)

        await web._run_app(app, host='0.0.0.0', port=8001)
    else:
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())

async def startup(bot: Bot, settings: Settings, dispatcher: Dispatcher):
    if settings.webhooks:
        logger.info("Bot succesfully started")
        await bot.set_webhook(
            url=settings.webhook_url.get_secret_value(),
            allowed_updates=dispatcher.resolve_used_update_types(),
            secret_token=settings.webhook_secret_token.get_secret_value()
            )
    else:
        logger.info("Bot succesfully started")

async def shutdown(bot: Bot, sessionmaker):
    async with sessionmaker() as session:
        db = Database(session)
        await db.delete_all_active_games()
    logger.info("Bot stopped")
    await bot.session.close()

if __name__ == "__main__":
    with suppress(KeyboardInterrupt):
        asyncio.run(main())