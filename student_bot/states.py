"""FSM holatlari."""
from aiogram.fsm.state import State, StatesGroup


class RegistrationStates(StatesGroup):
    full_name = State()
    phone = State()
    grade = State()
    district = State()
    school = State()
    direction = State()
    confirm = State()
    edit_choose = State()


class ExportStates(StatesGroup):
    password = State()


class AdminStates(StatesGroup):
    add_district = State()
