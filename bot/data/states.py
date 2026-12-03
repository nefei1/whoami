from aiogram.fsm.state import State, StatesGroup


class RoleStates(StatesGroup):
    discuss = State()
    submission = State()
    vote = State()