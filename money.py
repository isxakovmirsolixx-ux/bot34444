from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

SCALES = {
    "STARS": 0,
    "CRYPTO": 8,
}
RATE_PERCENT = 1


def scale(currency: str) -> int:
    return SCALES.get(currency, 2)


def fee_minor(amount_minor: int) -> int:
    if amount_minor < 0:
        raise ValueError("amount must be positive")
    return (amount_minor * RATE_PERCENT + 50) // 100


def net_minor(amount_minor: int) -> int:
    return amount_minor - fee_minor(amount_minor)


def from_minor(amount_minor: int, currency: str) -> Decimal:
    return Decimal(amount_minor) / (Decimal(10) ** scale(currency))


def format_amount(amount_minor: int, currency: str) -> str:
    places = scale(currency)
    value = from_minor(amount_minor, currency)
    if places == 0:
        return str(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    text = f"{value:.{places}f}"
    if currency == "CRYPTO":
        text = text.rstrip("0").rstrip(".")
        return text or "0"
    return text


def parse_amount(text: str, currency: str) -> int | None:
    raw = text.strip().replace(" ", "").replace(",", ".")
    if not raw:
        return None
    try:
        dec = Decimal(raw)
    except InvalidOperation:
        return None
    if dec <= 0:
        return None
    places = scale(currency)
    exponent = dec.as_tuple().exponent
    if isinstance(exponent, int) and exponent < -places:
        return None
    quant = Decimal(10) ** -places if places else Decimal(1)
    try:
        rounded = dec.quantize(quant, rounding=ROUND_HALF_UP)
    except InvalidOperation:
        return None
    minor = int(rounded * (Decimal(10) ** places))
    if minor <= 0 or minor > 10**16:
        return None
    return minor
