from aiogram import Bot, F, Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

import db
from config import ADMIN_IDS
from keyboards import back_only, languages, main_menu, req_methods, req_only
from locales import CURRENCY_SYM, KIND_LABEL, t
from messages import send_screen
from states import UserFlow

router = Router()

_pending_deal_title: dict[int, str] = {}


def welcome_text(lang: str) -> str:
    return f"{t(lang, 'welcome_title')}\n\n{t(lang, 'welcome_body')}"


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    await db.ensure_user(message.from_user.id)
    lang = await db.get_language(message.from_user.id)
    await send_screen(message, welcome_text(lang), main_menu(lang))


@router.callback_query(F.data == "menu")
async def cb_menu(query: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await query.answer()
    lang = await db.get_language(query.from_user.id)
    await send_screen(query.message, welcome_text(lang), main_menu(lang), edit=True)


@router.callback_query(F.data == "lang")
async def cb_lang(query: CallbackQuery) -> None:
    await query.answer()
    lang = await db.get_language(query.from_user.id)
    await send_screen(query.message, t(lang, "choose_lang"), languages(lang), edit=True)


@router.callback_query(F.data.startswith("set_lang:"))
async def cb_set_lang(query: CallbackQuery) -> None:
    code = query.data.split(":", 1)[1]
    await db.set_language(query.from_user.id, code)
    await query.answer()
    lang = await db.get_language(query.from_user.id)
    await send_screen(query.message, welcome_text(lang), main_menu(lang), edit=True)


@router.callback_query(F.data == "req")
async def cb_req(query: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await query.answer()
    lang = await db.get_language(query.from_user.id)
    existing = await db.get_requisites(query.from_user.id)
    if existing:
        kind, details = existing
        label = KIND_LABEL.get(lang, KIND_LABEL["ru"]).get(kind, kind)
        text = t(lang, "req_current", kind=label, details=details)
        kb = req_methods(lang)
    else:
        text = t(lang, "req_empty")
        kb = req_methods(lang)
    await send_screen(query.message, text, kb, edit=True)


@router.callback_query(F.data.startswith("req_kind:"))
async def cb_req_kind(query: CallbackQuery, state: FSMContext) -> None:
    kind = query.data.split(":", 1)[1]
    await query.answer()
    lang = await db.get_language(query.from_user.id)
    await state.set_state(UserFlow.req_input)
    await state.update_data(req_kind=kind)
    key = f"req_prompt_{kind}"
    prompt = t(lang, key) if key in ("req_prompt_card", "req_prompt_crypto", "req_prompt_stars") else t(
        lang, "req_prompt_card"
    )
    await send_screen(query.message, prompt, back_only(lang), edit=True)


@router.message(UserFlow.req_input, F.text)
async def msg_req_input(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    kind = data.get("req_kind", "card")
    details = message.text.strip()
    if not details:
        return
    await db.set_requisites(message.from_user.id, kind, details)
    await state.clear()
    lang = await db.get_language(message.from_user.id)
    await message.answer(t(lang, "req_saved"), reply_markup=main_menu(lang))


@router.callback_query(F.data == "balance")
async def cb_balance(query: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await query.answer()
    lang = await db.get_language(query.from_user.id)
    rows = await db.get_balances(query.from_user.id)
    lines = [t(lang, "balance_title"), ""]
    for code, avail, hold in rows:
        sym = CURRENCY_SYM.get(code, code)
        lines.append(
            t(lang, "balance_line", sym=sym, code=code, avail=avail, hold=hold)
        )
    await send_screen(query.message, "\n".join(lines), back_only(lang), edit=True)


@router.callback_query(F.data == "deals")
async def cb_deals(query: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await query.answer()
    lang = await db.get_language(query.from_user.id)
    deals = await db.list_deals(query.from_user.id)
    if not deals:
        text = t(lang, "deals_empty")
    else:
        parts = [t(lang, "deals_list"), ""]
        for deal_id, title, amount, currency, status, _ in deals:
            parts.append(f"#{deal_id} {title} — {amount} {currency} ({status})")
        text = "\n".join(parts)
    await send_screen(query.message, text, back_only(lang), edit=True)


@router.callback_query(F.data == "support")
async def cb_support(query: CallbackQuery, state: FSMContext) -> None:
    await query.answer()
    await state.set_state(UserFlow.support_message)
    lang = await db.get_language(query.from_user.id)
    await send_screen(query.message, t(lang, "support"), back_only(lang), edit=True)


@router.message(UserFlow.support_message, F.text)
async def msg_support(message: Message, state: FSMContext, bot: Bot) -> None:
    user = message.from_user
    lang = await db.get_language(user.id)
    body = (
        f"📩 Поддержка от {user.full_name} (@{user.username or '—'}, id={user.id}):\n\n"
        f"{message.text}"
    )
    for admin_id in ADMIN_IDS:
        try:
            await bot.send_message(admin_id, body)
        except Exception:
            pass
    await state.clear()
    await message.answer(t(lang, "support_sent"), reply_markup=main_menu(lang))


@router.callback_query(F.data == "create")
async def cb_create(query: CallbackQuery, state: FSMContext) -> None:
    await query.answer()
    lang = await db.get_language(query.from_user.id)
    req = await db.get_requisites(query.from_user.id)
    if not req:
        await send_screen(query.message, t(lang, "need_req"), req_only(lang), edit=True)
        return
    await state.set_state(UserFlow.deal_title)
    await send_screen(query.message, t(lang, "deal_title_prompt"), back_only(lang), edit=True)


@router.message(UserFlow.deal_title, F.text)
async def msg_deal_title(message: Message, state: FSMContext) -> None:
    title = message.text.strip()
    if not title:
        return
    _pending_deal_title[message.from_user.id] = title
    await state.set_state(UserFlow.deal_amount)
    lang = await db.get_language(message.from_user.id)
    await message.answer(t(lang, "deal_amount_prompt"), reply_markup=back_only(lang))


@router.message(UserFlow.deal_amount, F.text)
async def msg_deal_amount(message: Message, state: FSMContext) -> None:
    lang = await db.get_language(message.from_user.id)
    raw = message.text.strip().replace(",", ".")
    try:
        amount = float(raw)
        if amount <= 0:
            raise ValueError
    except ValueError:
        await message.answer(t(lang, "invalid_amount"))
        return
    title = _pending_deal_title.pop(message.from_user.id, "Сделка")
    deal_id = await db.create_deal(message.from_user.id, title, amount, "RUB")
    await state.clear()
    await message.answer(
        t(lang, "deal_created", id=deal_id, title=title, amount=amount, currency="RUB"),
        reply_markup=main_menu(lang),
    )