from aiogram.fsm.state import State, StatesGroup

class RoleStates(StatesGroup):
    discuss = State()
    guess = State()
    vote = State()