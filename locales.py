from config import BRAND_NAME, SERVICE_FEE_PERCENT

TEXTS: dict[str, dict[str, str]] = {
    "ru": {
        "welcome_title": f"👋 Добро пожаловать",
        "welcome_body": (
            f"🛡 <b>{BRAND_NAME}</b> — сервис для безопасных внебиржевых сделок.\n\n"
            "⚙️ Автоматизированный алгоритм исполнения\n"
            "⚡ Скорость и автоматизация\n"
            "💸 Удобное зачисление на реквизиты\n\n"
            f"• Комиссия сервиса: {SERVICE_FEE_PERCENT}%\n"
            "• Режим работы: 24/7\n\n"
            "👇 Выберите нужный раздел ниже"
        ),
        "btn_create": "🆕 Создать сделку",
        "btn_deals": "📋 Мои сделки",
        "btn_balance": "💰 Баланс",
        "btn_req": "💳 Реквизиты",
        "btn_support": "📞 Поддержка",
        "btn_lang": "🌐 Язык",
        "btn_back": "⬅️",
        "need_req": (
            "⚠️ Для создания сделки необходимо указать реквизиты для получения оплаты. "
            "Укажите их по кнопке ниже."
        ),
        "req_empty": "💳 У вас пока не указаны реквизиты для получения оплаты.\n\nВыберите способ:",
        "req_stars": "⭐ Telegram Stars",
        "req_card": "💳 Банковская карта",
        "req_crypto": "₿ Крипто-кошелёк",
        "req_prompt_card": (
            "💳 Укажите реквизиты для получения оплаты. Например:\n\n"
            "Номер карты — Банк\n"
            "Номер телефона — Банк"
        ),
        "req_prompt_crypto": "₿ Укажите адрес крипто-кошелька для получения оплаты:",
        "req_prompt_stars": "⭐ Укажите @username для получения Telegram Stars:",
        "req_saved": "✅ Реквизиты сохранены.",
        "req_current": "💳 Ваши реквизиты ({kind}):\n<code>{details}</code>",
        "deals_empty": 'У вас пока нет сделок. Нажмите «🆕 Создать сделку», чтобы начать.',
        "deals_list": "📋 Ваши сделки:",
        "balance_title": "💰 Ваш баланс",
        "balance_line": "{sym} {code}: {avail} (в холде: {hold})",
        "support": (
            "📞 <b>Поддержка</b>\n\n"
            "Опишите ваш вопрос или проблему одним сообщением — мы передадим его администрации:"
        ),
        "support_sent": "✅ Сообщение отправлено в поддержку. Мы ответим в личные сообщения.",
        "choose_lang": "🌐 Выберите язык:",
        "lang_ru": "🇷🇺 Русский",
        "lang_en": "🇬🇧 English",
        "lang_uk": "🇺🇦 Українська",
        "lang_kz": "🇰🇿 Қазақша",
        "deal_title_prompt": "📝 Введите название сделки одним сообщением:",
        "deal_amount_prompt": "💵 Введите сумму сделки (число):",
        "deal_created": "✅ Сделка #{id} создана: <b>{title}</b>, {amount} {currency}",
        "invalid_amount": "Введите корректную сумму (например 1000 или 99.5).",
    },
    "en": {
        "welcome_title": "👋 Welcome",
        "welcome_body": (
            f"🛡 <b>{BRAND_NAME}</b> — OTC deal safety service.\n\n"
            f"• Service fee: {SERVICE_FEE_PERCENT}%\n"
            "• Hours: 24/7\n\n"
            "👇 Choose a section below"
        ),
        "btn_create": "🆕 Create deal",
        "btn_deals": "📋 My deals",
        "btn_balance": "💰 Balance",
        "btn_req": "💳 Payment details",
        "btn_support": "📞 Support",
        "btn_lang": "🌐 Language",
        "btn_back": "⬅️",
        "need_req": "⚠️ Add payment details before creating a deal.",
        "req_empty": "💳 No payment details yet.\n\nChoose method:",
        "req_stars": "⭐ Telegram Stars",
        "req_card": "💳 Bank card",
        "req_crypto": "₿ Crypto wallet",
        "req_prompt_card": "💳 Enter payment details (card or phone — bank):",
        "req_prompt_crypto": "₿ Enter crypto wallet address:",
        "req_prompt_stars": "⭐ Enter @username for Telegram Stars:",
        "req_saved": "✅ Saved.",
        "req_current": "💳 Your details ({kind}):\n<code>{details}</code>",
        "deals_empty": 'No deals yet. Tap «🆕 Create deal» to start.',
        "deals_list": "📋 Your deals:",
        "balance_title": "💰 Your balance",
        "balance_line": "{sym} {code}: {avail} (on hold: {hold})",
        "support": "📞 <b>Support</b>\n\nDescribe your issue in one message:",
        "support_sent": "✅ Sent to support.",
        "choose_lang": "🌐 Choose language:",
        "lang_ru": "🇷🇺 Русский",
        "lang_en": "🇬🇧 English",
        "lang_uk": "🇺🇦 Українська",
        "lang_kz": "🇰🇿 Қазақша",
        "deal_title_prompt": "📝 Enter deal title:",
        "deal_amount_prompt": "💵 Enter amount:",
        "deal_created": "✅ Deal #{id}: <b>{title}</b>, {amount} {currency}",
        "invalid_amount": "Invalid amount.",
    },
}

# uk/kz fallback to ru for missing keys
for code in ("uk", "kz"):
    TEXTS[code] = {**TEXTS["ru"], **({} if code not in TEXTS else TEXTS[code])}
TEXTS["uk"]["choose_lang"] = TEXTS["ru"]["choose_lang"]
TEXTS["kz"]["choose_lang"] = TEXTS["ru"]["choose_lang"]

CURRENCY_SYM = {
    "RUB": "₽",
    "UAH": "₴",
    "EUR": "€",
    "KZT": "₸",
    "STARS": "⭐",
    "CRYPTO": "₿",
}

KIND_LABEL = {
    "ru": {"card": "Карта", "crypto": "Крипто", "stars": "Stars"},
    "en": {"card": "Card", "crypto": "Crypto", "stars": "Stars"},
}


def t(lang: str, key: str, **kwargs) -> str:
    pack = TEXTS.get(lang) or TEXTS["ru"]
    text = pack.get(key) or TEXTS["ru"].get(key, key)
    if kwargs:
        return text.format(**kwargs)
    return text