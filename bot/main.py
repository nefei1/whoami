import asyncio
import os
import subprocess
import sys
from contextlib import suppress

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.redis import RedisStorage
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application
from aiogram_i18n import I18nMiddleware
from aiogram_i18n.cores.fluent_runtime_core import FluentRuntimeCore
from aiohttp import web
from apscheduler.jobstores.redis import RedisJobStore
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from loguru import logger
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from bot.db import I18nManager
from bot.handlers import get_routers
from bot.keyboards import set_commands
from bot.middlewares import DbMiddleware, MainMiddleware, Throttling
from bot.middlewares.blocked import BotBlockedMiddleware
from bot.middlewares.unhandled import UnhandledMiddleware
from bot.settings import Settings
from bot.tasks import game_tasks
from bot.utils.func import custom_log, filter_level, format_filter


async def init_db(dp: Dispatcher, settings: Settings):
    engine = create_async_engine(
        settings.psql_url(),
        pool_size=50,
        max_overflow=100,
        pool_timeout=30,
    )

    async with engine.connect() as conn:
        query = text("SELECT VERSION() as ver")
        res = await conn.execute(query)
        version = res.scalars().one()

    sessionmaker = async_sessionmaker(engine, autoflush=False, expire_on_commit=False)
    dp['sessionmaker'] = sessionmaker

    dp.update.outer_middleware(DbMiddleware(sessionmaker=sessionmaker))

    logger.info(f"Succesfully connected to database\nVersion - {version}")
    return sessionmaker


def init_loggers(dp: Dispatcher):
    logger.debug = custom_log(logger.debug)
    logger.error = custom_log(logger.error)
    logger.info = custom_log(logger.info)

    info_path = 'logs/info.log'
    debug_path = 'logs/debug.log'
    error_path = 'logs/error.log'
    unhandled_path = 'logs/unhandled.log'

    logger.level("UNHANDLED", no=38)

    logger.remove()

    logger.add(sys.stderr, format=format_filter)
    logger.add(info_path, filter=lambda record: filter_level(
        record,
        level='INFO',
    ), format=format_filter, rotation="100MB")
    logger.add(debug_path, filter=lambda record: filter_level(
        record,
        level='DEBUG',
    ), format=format_filter, rotation="100MB")
    logger.add(error_path, filter=lambda record: filter_level(
        record,
        level='ERROR',
    ), format=format_filter,  rotation="100MB")
    logger.add(unhandled_path, filter=lambda record: filter_level(
        record,
        level='UNHANDLED',
    ), format=format_filter,  rotation="100MB")

    logger.unhandled = lambda *a, **kw: logger.log("UNHANDLED", *a, *kw)
    logger.unhandled = custom_log(logger.unhandled)


def init_middlewares(dp: Dispatcher):
    dp.update.outer_middleware(MainMiddleware())
    dp.update.outer_middleware(UnhandledMiddleware())
    dp.message.middleware(Throttling(1))
    dp.message.middleware(BotBlockedMiddleware())
    dp.callback_query.middleware(BotBlockedMiddleware())


def init_scheduler(settings: Settings) -> AsyncIOScheduler:
    jobstores = {
        "default": RedisJobStore(
            host=settings.redis.host,
            port=settings.redis.port,
            db=settings.redis.db,
            password=settings.redis.password.get_secret_value(),
        )
    }
    scheduler = AsyncIOScheduler(jobstores=jobstores, timezone="UTC")
    return scheduler


async def main():
    settings = Settings()

    bot = Bot(
        settings.bot_token.get_secret_value(),
        default=DefaultBotProperties(parse_mode=ParseMode.HTML, link_preview_is_disabled=True),
    )

    redis_dsn = settings.redis_dsn()
    storage = RedisStorage(redis=redis_dsn) if redis_dsn else None
    dp = Dispatcher(settings=settings, storage=storage)

    locales_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "locales/{locale}/LC_MESSAGES",
    )
    i18n_core = FluentRuntimeCore(path=locales_path)
    i18n_middleware = I18nMiddleware(core=i18n_core, manager=I18nManager())

    init_loggers(dp)
    sessionmaker = await init_db(dp, settings)
    init_middlewares(dp)

    i18n_middleware.setup(dispatcher=dp)

    scheduler = init_scheduler(settings)
    game_tasks.configure(
        bot=bot,
        sessionmaker=sessionmaker,
        i18n_core=i18n_core,
        scheduler=scheduler,
    )
    dp['scheduler'] = scheduler

    dp.startup.register(startup)
    dp.shutdown.register(shutdown)

    handler_routers = get_routers()
    dp.include_routers(handler_routers)

    await set_commands(bot)

    if settings.webhooks:
        app = web.Application()
        webhook_requests_handler = SimpleRequestHandler(
            dispatcher=dp,
            bot=bot,
        ).register(app, '/webhook')

        setup_application(app, dp, bot=bot)

        await bot.delete_webhook(drop_pending_updates=True)

        await web._run_app(app, host='0.0.0.0', port=8001)
    else:
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())


async def startup(bot: Bot, settings: Settings, dispatcher: Dispatcher):
    scheduler = dispatcher['scheduler']
    scheduler.start(paused=True)
    try:
        await game_tasks.reconcile_active_games()
    finally:
        scheduler.resume()

    if settings.webhooks:
        logger.info("Bot succesfully started")
        await bot.set_webhook(
            url=settings.webhook_url.get_secret_value(),
            allowed_updates=dispatcher.resolve_used_update_types(),
            secret_token=settings.webhook_secret_token.get_secret_value(),
        )
    else:
        logger.info("Bot succesfully started")


async def shutdown(bot: Bot, scheduler):
    logger.info("Bot stopped")
    scheduler.shutdown(wait=False)
    await bot.session.close()

if __name__ == "__main__":
    with suppress(KeyboardInterrupt):
        subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True)
        asyncio.run(main())
