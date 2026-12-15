from aiogram import F, Router
from aiogram.filters import Command, CommandObject, CommandStart, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.config import ADMIN_IDS
from bot.db import Database
from bot.handlers.deals import perform_join
from bot.i18n import LANGS, t
from bot.keyboards import language_menu, main_menu
from bot.services import start_media, welcome_text
from bot.ui import send_welcome, show_callback, show_message

router = Router()
router.message.filter(F.chat.type == "private")
router.callback_query.filter(F.message.chat.type == "private")


def menu_markup(lang: str, user_id: int):
    return main_menu(lang, user_id in ADMIN_IDS)


@router.message(CommandStart())
async def cmd_start(
    message: Message,
    command: CommandObject,
    state: FSMContext,
    db: Database,
    lang: str,
    bot_username: str,
):
    await state.clear()
    if command.args:
        text, markup = await perform_join(
            message.bot, db, message.from_user.id, lang, command.args, bot_username
        )
        if text:
            await show_message(message, text, markup)
            if markup:
                return
    kind, file_id = await start_media(db)
    await send_welcome(
        message,
        await welcome_text(db, lang),
        menu_markup(lang, message.from_user.id),
        kind,
        file_id,
    )


@router.callback_query(F.data == "m:menu")
async def open_menu(call: CallbackQuery, state: FSMContext, db: Database, lang: str):
    await state.clear()
    kind, file_id = await start_media(db)
    if kind and file_id:
        await call.answer()
        try:
            await call.message.delete()
        except Exception:
            pass
        await send_welcome(call.message, await welcome_text(db, lang), menu_markup(lang, call.from_user.id), kind, file_id)
        return
    await show_callback(call, await welcome_text(db, lang), menu_markup(lang, call.from_user.id))


@router.callback_query(F.data == "m:lang")
async def choose_language(call: CallbackQuery, state: FSMContext, lang: str):
    await state.clear()
    await show_callback(call, t(lang, "lang_title", html_escape=True), language_menu(lang))


@router.callback_query(F.data.startswith("m:set:"))
async def set_language(call: CallbackQuery, db: Database, state: FSMContext):
    code = call.data.split(":")[2]
    if code not in LANGS:
        await call.answer()
        return
    await db.set_language(call.from_user.id, code)
    await state.clear()
    kind, file_id = await start_media(db)
    if kind and file_id:
        await call.answer()
        try:
            await call.message.delete()
        except Exception:
            pass
        await send_welcome(call.message, await welcome_text(db, code), menu_markup(code, call.from_user.id), kind, file_id)
        return
    await show_callback(call, await welcome_text(db, code), menu_markup(code, call.from_user.id))


@router.message(StateFilter(None), F.text, ~F.text.startswith("/"))
async def fallback(message: Message, lang: str):
    await show_message(message, t(lang, "use_start", html_escape=True), menu_markup(lang, message.from_user.id))
