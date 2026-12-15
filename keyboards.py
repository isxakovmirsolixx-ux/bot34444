from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from bot.config import CURRENCIES, SYMBOLS
from bot.i18n import t
from bot.money import format_amount

LANG_BUTTONS = (
    ("ru", "🇷🇺 Русский"),
    ("en", "🇬🇧 English"),
    ("uk", "🇺🇦 Українська"),
    ("kk", "🇰🇿 Қазақша"),
)


def btn(text: str, data: str, style: str | None = None) -> InlineKeyboardButton:
    if style:
        return InlineKeyboardButton(text=text, callback_data=data, style=style)
    return InlineKeyboardButton(text=text, callback_data=data)


def main_menu(lang: str, is_admin: bool = False) -> InlineKeyboardMarkup:
    rows = [
        [btn(t(lang, "btn_new_deal", html_escape=False), "d:new", "success")],
        [
            btn(t(lang, "btn_my_deals", html_escape=False), "d:list", "primary"),
            btn(t(lang, "btn_balance", html_escape=False), "b:show", "primary"),
        ],
        [
            btn(t(lang, "btn_requisites", html_escape=False), "r:show", "primary"),
            btn(t(lang, "btn_support", html_escape=False), "s:start", "primary"),
        ],
        [btn(t(lang, "btn_language", html_escape=False), "m:lang", "primary")],
    ]
    if is_admin:
        rows.append([btn(t(lang, "btn_admin", html_escape=False), "a:home", "danger")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def back_menu(lang: str, extra: list | None = None) -> InlineKeyboardMarkup:
    rows = list(extra or [])
    rows.append([btn(t(lang, "btn_back", html_escape=False), "m:menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def requisites_menu(lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [btn(t(lang, "btn_stars", html_escape=False), "r:stars")],
            [btn(t(lang, "btn_card", html_escape=False), "r:card")],
            [btn(t(lang, "btn_crypto", html_escape=False), "r:crypto")],
            [btn(t(lang, "btn_back", html_escape=False), "m:menu")],
        ]
    )


def currency_menu(lang: str, prefix: str, balances: dict | None = None) -> InlineKeyboardMarkup:
    buttons = []
    for currency in CURRENCIES:
        if balances is not None and balances.get(currency, {}).get("available", 0) <= 0:
            continue
        label = currency
        if balances is not None:
            amount = format_amount(balances[currency]["available"], currency)
            label = f"{SYMBOLS[currency]} {currency} · {amount}"
        buttons.append(btn(label, f"{prefix}{currency}"))
    rows = [buttons[i : i + 2] for i in range(0, len(buttons), 2)]
    rows.append([btn(t(lang, "btn_back", html_escape=False), "m:menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def confirm_menu(lang: str, ok_data: str, cancel_data: str = "m:menu") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [btn(t(lang, "btn_confirm", html_escape=False), ok_data, "success")],
            [btn(t(lang, "btn_cancel", html_escape=False), cancel_data, "danger")],
        ]
    )


def language_menu(lang: str) -> InlineKeyboardMarkup:
    rows = [[btn(title, f"m:set:{code}")] for code, title in LANG_BUTTONS]
    rows.append([btn(t(lang, "btn_back", html_escape=False), "m:menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def deals_menu(lang: str, deals: list[dict]) -> InlineKeyboardMarkup:
    rows = []
    for deal in deals:
        rows.append([btn(f"{deal['code']} · {deal['currency']}", f"d:open:{deal['id']}")])
    rows.append([btn(t(lang, "btn_join", html_escape=False), "d:join", "primary")])
    rows.append([btn(t(lang, "btn_new_deal", html_escape=False), "d:new", "success")])
    rows.append([btn(t(lang, "btn_back", html_escape=False), "m:menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def deal_menu(lang: str, deal: dict, viewer_id: int, is_admin: bool) -> InlineKeyboardMarkup:
    rows = []
    if is_admin and deal["status"] == "awaiting_payment":
        rows.append([btn(t(lang, "btn_send_payinfo", html_escape=False), f"a:info:{deal['id']}")])
        rows.append([btn(t(lang, "btn_confirm_pay", html_escape=False), f"a:pay:{deal['id']}", "success")])
    if is_admin and deal["status"] in ("hold", "dispute") and deal["funded"]:
        rows.append([btn(t(lang, "btn_release", html_escape=False), f"a:rel:{deal['id']}", "success")])
    if is_admin and deal["status"] in ("awaiting_payment", "hold"):
        rows.append([btn(t(lang, "btn_dispute", html_escape=False), f"a:dis:{deal['id']}", "danger")])
    if is_admin and deal["status"] in ("open", "awaiting_payment", "hold", "dispute"):
        rows.append([btn(t(lang, "btn_cancel_deal", html_escape=False), f"a:can:{deal['id']}", "danger")])
    elif deal["seller_id"] == viewer_id and deal["status"] == "open":
        rows.append([btn(t(lang, "btn_cancel_deal", html_escape=False), f"d:x:{deal['id']}", "danger")])
    rows.append([btn(t(lang, "btn_back", html_escape=False), "d:list")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def balance_menu(lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [btn(t(lang, "btn_withdraw", html_escape=False), "b:out", "success")],
            [btn(t(lang, "btn_back", html_escape=False), "m:menu")],
        ]
    )


def start_media_menu(lang: str, has_media: bool) -> InlineKeyboardMarkup:
    rows = [
        [btn(t(lang, "btn_media_photo", html_escape=False), "a:media:photo", "primary")],
        [btn(t(lang, "btn_media_video", html_escape=False), "a:media:video", "primary")],
    ]
    if has_media:
        rows.append([btn(t(lang, "btn_media_clear", html_escape=False), "a:media:clear", "danger")])
    rows.append([btn(t(lang, "btn_back", html_escape=False), "a:home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_menu(lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [btn(t(lang, "btn_bot_name", html_escape=False), "a:name", "primary")],
            [btn(t(lang, "btn_start_media", html_escape=False), "a:media", "primary")],
            [btn(t(lang, "btn_admin_deals", html_escape=False), "a:deals", "primary")],
            [btn(t(lang, "btn_admin_wd", html_escape=False), "a:wds", "primary")],
            [btn(t(lang, "btn_back", html_escape=False), "m:menu")],
        ]
    )


def admin_deals_menu(lang: str, deals: list[dict]) -> InlineKeyboardMarkup:
    rows = [[btn(f"{deal['code']} · {deal['status']}", f"d:open:{deal['id']}")] for deal in deals]
    rows.append([btn(t(lang, "btn_back", html_escape=False), "a:home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_withdrawals_menu(lang: str, items: list[dict]) -> InlineKeyboardMarkup:
    rows = []
    for item in items:
        rows.append(
            [btn(f"#{item['id']} · {item['currency']}", f"a:wd:{item['id']}")]
        )
    rows.append([btn(t(lang, "btn_back", html_escape=False), "a:home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def withdrawal_review_menu(lang: str, withdrawal_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [btn(t(lang, "btn_wd_ok", html_escape=False), f"a:wok:{withdrawal_id}", "success")],
            [btn(t(lang, "btn_wd_no", html_escape=False), f"a:wno:{withdrawal_id}", "danger")],
            [btn(t(lang, "btn_back", html_escape=False), "a:wds")],
        ]
    )
