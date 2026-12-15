from aiogram.fsm.state import State, StatesGroup


class DealForm(StatesGroup):
    amount = State()
    description = State()
    confirm = State()
    join_code = State()


class RequisiteForm(StatesGroup):
    card = State()
    crypto = State()


class SupportForm(StatesGroup):
    message = State()


class WithdrawForm(StatesGroup):
    amount = State()
    confirm = State()


class AdminForm(StatesGroup):
    pay_info = State()
    bot_name = State()
    start_media = State()
