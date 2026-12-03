from aiogram import Router

from .basic import *
from .error import *
from .game import *
from .settings import *
from .statistic import *

router: Router = Router()

def get_routers() -> Router:
    
    router.include_routers(
        basic.router,
        game.router,
        settings.router,
        statistic.router,
        error.router,
    )

    return router