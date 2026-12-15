from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.config import ADMIN_IDS
from bot.db import Database
from bot.i18n import t
from bot.keyboards import back_menu, main_menu, requisites_menu
from bot.states import RequisiteForm
from bot.ui import show_callback, show_message

router = Router()
router.message.filter(F.chat.type == "private")
router.callback_query.filter(F.message.chat.type == "private")


def method_name(lang: str, method: str) -> str:
    return t(lang, f"method_{method}", html_escape=False)


async def requisites_view(db: Database, user_id: int, lang: str) -> str:
    current = await db.get_requisite(user_id)
    if current is None:
        return t(lang, "requisites_empty", html_escape=True)
    return t(
        lang,
        "requisites_current",
        html_escape=True,
        method=method_name(lang, current["method"]),
        details=current["details"],
    )


@router.callback_query(F.data == "r:show")
async def show_requisites(call: CallbackQuery, state: FSMContext, db: Database, lang: str):
    await state.clear()
    await show_callback(call, await requisites_view(db, call.from_user.id, lang), requisites_menu(lang))


@router.callback_query(F.data == "r:stars")
async def save_stars(call: CallbackQuery, state: FSMContext, db: Database, lang: str):
    await state.clear()
    username = f"@{call.from_user.username}" if call.from_user.username else str(call.from_user.id)
    await db.set_requisite(call.from_user.id, "stars", f"Telegram Stars → {username}")
    await show_callback(
        call,
        t(lang, "req_saved", html_escape=True, method=method_name(lang, "stars")),
        main_menu(lang, call.from_user.id in ADMIN_IDS),
    )


@router.callback_query(F.data == "r:card")
async def ask_card(call: CallbackQuery, state: FSMContext, lang: str):
    await state.set_state(RequisiteForm.card)
    await show_callback(call, t(lang, "req_card_prompt", html_escape=True), back_menu(lang))


@router.callback_query(F.data == "r:crypto")
async def ask_crypto(call: CallbackQuery, state: FSMContext, lang: str):
    await state.set_state(RequisiteForm.crypto)
    await show_callback(call, t(lang, "req_crypto_prompt", html_escape=True), back_menu(lang))


async def save_text(message: Message, db: Database, state: FSMContext, lang: str, method: str, min_len: int):
    text = (message.text or "").strip()
    if len(text) < min_len or len(text) > 300:
        await show_message(message, t(lang, "req_invalid", html_escape=True), back_menu(lang))
        return
    await db.set_requisite(message.from_user.id, method, text)
    await state.clear()
    await show_message(
        message,
        t(lang, "req_saved", html_escape=True, method=method_name(lang, method)),
        main_menu(lang, message.from_user.id in ADMIN_IDS),
    )


@router.message(RequisiteForm.card, F.text, ~F.text.startswith("/"))
async def card_text(message: Message, db: Database, state: FSMContext, lang: str):
    await save_text(message, db, state, lang, "card", 4)


@router.message(RequisiteForm.crypto, F.text, ~F.text.startswith("/"))
async def crypto_text(message: Message, db: Database, state: FSMContext, lang: str):
    await save_text(message, db, state, lang, "crypto", 8)
