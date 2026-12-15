import asyncio
import secrets
from datetime import datetime, timezone

import aiosqlite

from bot.config import BRAND_NAME, CURRENCIES
from bot.money import fee_minor

ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    username TEXT,
    full_name TEXT,
    language TEXT NOT NULL DEFAULT 'ru',
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS requisites (
    user_id INTEGER PRIMARY KEY,
    method TEXT NOT NULL,
    details TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS balances (
    user_id INTEGER NOT NULL,
    currency TEXT NOT NULL,
    available_minor INTEGER NOT NULL DEFAULT 0,
    hold_minor INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (user_id, currency)
);
CREATE TABLE IF NOT EXISTS deals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    seller_id INTEGER NOT NULL,
    buyer_id INTEGER,
    currency TEXT NOT NULL,
    amount_minor INTEGER NOT NULL,
    description TEXT NOT NULL,
    status TEXT NOT NULL,
    funded INTEGER NOT NULL DEFAULT 0,
    pay_info TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS withdrawals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    currency TEXT NOT NULL,
    amount_minor INTEGER NOT NULL,
    method TEXT NOT NULL,
    details TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""


def utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


class Database:
    def __init__(self, path):
        self.path = path
        self.conn: aiosqlite.Connection | None = None
        self.lock = asyncio.Lock()

    async def connect(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = await aiosqlite.connect(self.path)
        self.conn.row_factory = aiosqlite.Row
        await self.conn.execute("PRAGMA journal_mode=WAL")
        await self.conn.execute("PRAGMA busy_timeout=5000")
        await self.conn.executescript(SCHEMA)
        cur = await self.conn.execute("SELECT 1 FROM settings WHERE key = 'bot_name'")
        if await cur.fetchone() is None:
            await self.conn.execute(
                "INSERT INTO settings (key, value) VALUES ('bot_name', ?)",
                (BRAND_NAME,),
            )
        await self.conn.commit()

    async def close(self) -> None:
        if self.conn is not None:
            await self.conn.close()

    async def upsert_user(self, user_id: int, username: str | None, full_name: str | None) -> str:
        async with self.lock:
            cur = await self.conn.execute("SELECT language FROM users WHERE id = ?", (user_id,))
            row = await cur.fetchone()
            if row is None:
                await self.conn.execute(
                    "INSERT INTO users (id, username, full_name, language, created_at) VALUES (?, ?, ?, 'ru', ?)",
                    (user_id, username, full_name, utcnow()),
                )
                language = "ru"
            else:
                await self.conn.execute(
                    "UPDATE users SET username = ?, full_name = ? WHERE id = ?",
                    (username, full_name, user_id),
                )
                language = row["language"]
            await self.conn.commit()
            return language

    async def set_language(self, user_id: int, language: str) -> None:
        async with self.lock:
            await self.conn.execute("UPDATE users SET language = ? WHERE id = ?", (language, user_id))
            await self.conn.commit()

    async def get_user(self, user_id: int) -> dict | None:
        async with self.lock:
            cur = await self.conn.execute("SELECT * FROM users WHERE id = ?", (user_id,))
            row = await cur.fetchone()
            return dict(row) if row else None

    async def set_requisite(self, user_id: int, method: str, details: str) -> None:
        async with self.lock:
            await self.conn.execute(
                """
                INSERT INTO requisites (user_id, method, details, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    method = excluded.method,
                    details = excluded.details,
                    updated_at = excluded.updated_at
                """,
                (user_id, method, details, utcnow()),
            )
            await self.conn.commit()

    async def get_requisite(self, user_id: int) -> dict | None:
        async with self.lock:
            cur = await self.conn.execute("SELECT * FROM requisites WHERE user_id = ?", (user_id,))
            row = await cur.fetchone()
            return dict(row) if row else None

    async def ensure_balances(self, user_id: int) -> None:
        async with self.lock:
            await self._ensure_all(user_id)
            await self.conn.commit()

    async def get_balances(self, user_id: int) -> dict[str, dict[str, int]]:
        async with self.lock:
            await self._ensure_all(user_id)
            await self.conn.commit()
            cur = await self.conn.execute(
                "SELECT currency, available_minor, hold_minor FROM balances WHERE user_id = ?",
                (user_id,),
            )
            rows = await cur.fetchall()
            return {
                row["currency"]: {"available": row["available_minor"], "hold": row["hold_minor"]}
                for row in rows
            }

    async def create_deal(self, seller_id: int, currency: str, amount_minor: int, description: str) -> dict:
        async with self.lock:
            code = await self._unique_code()
            now = utcnow()
            cur = await self.conn.execute(
                """
                INSERT INTO deals (
                    code, seller_id, buyer_id, currency, amount_minor, description,
                    status, funded, pay_info, created_at, updated_at
                ) VALUES (?, ?, NULL, ?, ?, ?, 'open', 0, NULL, ?, ?)
                """,
                (code, seller_id, currency, amount_minor, description, now, now),
            )
            await self.conn.commit()
            return await self._get_deal(cur.lastrowid)

    async def get_deal(self, deal_id: int) -> dict | None:
        async with self.lock:
            return await self._get_deal(deal_id)

    async def list_user_deals(self, user_id: int, limit: int = 10) -> list[dict]:
        async with self.lock:
            cur = await self.conn.execute(
                """
                SELECT * FROM deals
                WHERE seller_id = ? OR buyer_id = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (user_id, user_id, limit),
            )
            rows = await cur.fetchall()
            return [dict(row) for row in rows]

    async def list_open_deals(self, limit: int = 20) -> list[dict]:
        async with self.lock:
            cur = await self.conn.execute(
                """
                SELECT * FROM deals
                WHERE status IN ('open', 'awaiting_payment', 'hold', 'dispute')
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            )
            rows = await cur.fetchall()
            return [dict(row) for row in rows]

    async def join_deal(self, user_id: int, code: str):
        async with self.lock:
            normalized = "".join(code.split()).upper()
            if not normalized or len(normalized) > 12:
                return "not_found"
            deal = await self._get_by_code(normalized)
            if deal is None:
                return "not_found"
            if deal["seller_id"] == user_id:
                return "own"
            if deal["status"] != "open" or deal["buyer_id"] is not None:
                return "closed"
            now = utcnow()
            cur = await self.conn.execute(
                """
                UPDATE deals
                SET buyer_id = ?, status = 'awaiting_payment', updated_at = ?
                WHERE id = ? AND status = 'open' AND buyer_id IS NULL
                """,
                (user_id, now, deal["id"]),
            )
            await self.conn.commit()
            if cur.rowcount != 1:
                return "closed"
            return await self._get_deal(deal["id"])

    async def cancel_open_deal(self, deal_id: int, seller_id: int) -> dict | None:
        async with self.lock:
            now = utcnow()
            cur = await self.conn.execute(
                """
                UPDATE deals
                SET status = 'cancelled', updated_at = ?
                WHERE id = ? AND seller_id = ? AND status = 'open' AND funded = 0
                """,
                (now, deal_id, seller_id),
            )
            await self.conn.commit()
            if cur.rowcount != 1:
                return None
            return await self._get_deal(deal_id)

    async def confirm_payment(self, deal_id: int) -> dict | None:
        async with self.lock:
            deal = await self._get_deal(deal_id)
            if deal is None or deal["status"] != "awaiting_payment" or deal["funded"]:
                return None
            now = utcnow()
            cur = await self.conn.execute(
                """
                UPDATE deals
                SET status = 'hold', funded = 1, updated_at = ?
                WHERE id = ? AND status = 'awaiting_payment' AND funded = 0
                """,
                (now, deal_id),
            )
            if cur.rowcount != 1:
                await self.conn.rollback()
                return None
            await self._ensure_currency(deal["seller_id"], deal["currency"])
            await self.conn.execute(
                """
                UPDATE balances
                SET hold_minor = hold_minor + ?
                WHERE user_id = ? AND currency = ?
                """,
                (deal["amount_minor"], deal["seller_id"], deal["currency"]),
            )
            await self.conn.commit()
            return await self._get_deal(deal_id)

    async def release(self, deal_id: int) -> dict | None:
        async with self.lock:
            deal = await self._get_deal(deal_id)
            if deal is None or deal["status"] not in ("hold", "dispute") or not deal["funded"]:
                return None
            bal = await self._balance_row(deal["seller_id"], deal["currency"])
            if bal is None or bal["hold_minor"] < deal["amount_minor"]:
                return None
            fee = fee_minor(deal["amount_minor"])
            net = deal["amount_minor"] - fee
            now = utcnow()
            cur = await self.conn.execute(
                """
                UPDATE deals
                SET status = 'completed', updated_at = ?
                WHERE id = ? AND status IN ('hold', 'dispute') AND funded = 1
                """,
                (now, deal_id),
            )
            if cur.rowcount != 1:
                await self.conn.rollback()
                return None
            await self.conn.execute(
                """
                UPDATE balances
                SET hold_minor = hold_minor - ?, available_minor = available_minor + ?
                WHERE user_id = ? AND currency = ?
                """,
                (deal["amount_minor"], net, deal["seller_id"], deal["currency"]),
            )
            await self.conn.commit()
            updated = await self._get_deal(deal_id)
            updated["fee_minor"] = fee
            updated["net_minor"] = net
            return updated

    async def cancel_deal(self, deal_id: int) -> dict | None:
        async with self.lock:
            deal = await self._get_deal(deal_id)
            if deal is None or deal["status"] not in ("open", "awaiting_payment", "hold", "dispute"):
                return None
            if deal["funded"]:
                bal = await self._balance_row(deal["seller_id"], deal["currency"])
                if bal is None or bal["hold_minor"] < deal["amount_minor"]:
                    return None
            now = utcnow()
            cur = await self.conn.execute(
                """
                UPDATE deals
                SET status = 'cancelled', funded = 0, updated_at = ?
                WHERE id = ? AND status = ?
                """,
                (now, deal_id, deal["status"]),
            )
            if cur.rowcount != 1:
                await self.conn.rollback()
                return None
            if deal["funded"]:
                await self.conn.execute(
                    """
                    UPDATE balances
                    SET hold_minor = hold_minor - ?
                    WHERE user_id = ? AND currency = ?
                    """,
                    (deal["amount_minor"], deal["seller_id"], deal["currency"]),
                )
            await self.conn.commit()
            return await self._get_deal(deal_id)

    async def mark_dispute(self, deal_id: int) -> dict | None:
        async with self.lock:
            now = utcnow()
            cur = await self.conn.execute(
                """
                UPDATE deals
                SET status = 'dispute', updated_at = ?
                WHERE id = ? AND status IN ('awaiting_payment', 'hold')
                """,
                (now, deal_id),
            )
            await self.conn.commit()
            if cur.rowcount != 1:
                return None
            return await self._get_deal(deal_id)

    async def set_pay_info(self, deal_id: int, pay_info: str) -> dict | None:
        async with self.lock:
            now = utcnow()
            cur = await self.conn.execute(
                """
                UPDATE deals
                SET pay_info = ?, updated_at = ?
                WHERE id = ? AND status = 'awaiting_payment'
                """,
                (pay_info, now, deal_id),
            )
            await self.conn.commit()
            if cur.rowcount != 1:
                return None
            return await self._get_deal(deal_id)

    async def request_withdrawal(
        self,
        user_id: int,
        currency: str,
        amount_minor: int,
        method: str,
        details: str,
    ) -> dict | None:
        async with self.lock:
            await self._ensure_currency(user_id, currency)
            bal = await self._balance_row(user_id, currency)
            if bal is None or bal["available_minor"] < amount_minor:
                return None
            now = utcnow()
            await self.conn.execute(
                """
                UPDATE balances
                SET available_minor = available_minor - ?
                WHERE user_id = ? AND currency = ?
                """,
                (amount_minor, user_id, currency),
            )
            cur = await self.conn.execute(
                """
                INSERT INTO withdrawals (
                    user_id, currency, amount_minor, method, details, status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, 'pending', ?, ?)
                """,
                (user_id, currency, amount_minor, method, details, now, now),
            )
            await self.conn.commit()
            return await self._get_withdrawal(cur.lastrowid)

    async def get_withdrawal(self, withdrawal_id: int) -> dict | None:
        async with self.lock:
            return await self._get_withdrawal(withdrawal_id)

    async def list_pending_withdrawals(self, limit: int = 20) -> list[dict]:
        async with self.lock:
            cur = await self.conn.execute(
                """
                SELECT * FROM withdrawals
                WHERE status = 'pending'
                ORDER BY id ASC
                LIMIT ?
                """,
                (limit,),
            )
            rows = await cur.fetchall()
            return [dict(row) for row in rows]

    async def resolve_withdrawal(self, withdrawal_id: int, approve: bool) -> dict | None:
        async with self.lock:
            wd = await self._get_withdrawal(withdrawal_id)
            if wd is None or wd["status"] != "pending":
                return None
            now = utcnow()
            new_status = "done" if approve else "rejected"
            cur = await self.conn.execute(
                """
                UPDATE withdrawals
                SET status = ?, updated_at = ?
                WHERE id = ? AND status = 'pending'
                """,
                (new_status, now, withdrawal_id),
            )
            if cur.rowcount != 1:
                await self.conn.rollback()
                return None
            if not approve:
                await self._ensure_currency(wd["user_id"], wd["currency"])
                await self.conn.execute(
                    """
                    UPDATE balances
                    SET available_minor = available_minor + ?
                    WHERE user_id = ? AND currency = ?
                    """,
                    (wd["amount_minor"], wd["user_id"], wd["currency"]),
                )
            await self.conn.commit()
            wd["status"] = new_status
            return wd

    async def get_setting(self, key: str, default: str) -> str:
        async with self.lock:
            cur = await self.conn.execute("SELECT value FROM settings WHERE key = ?", (key,))
            row = await cur.fetchone()
            return row["value"] if row else default

    async def delete_setting(self, key: str) -> None:
        async with self.lock:
            await self.conn.execute("DELETE FROM settings WHERE key = ?", (key,))
            await self.conn.commit()

    async def set_setting(self, key: str, value: str) -> None:
        async with self.lock:
            await self.conn.execute(
                """
                INSERT INTO settings (key, value) VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                (key, value),
            )
            await self.conn.commit()

    async def stats(self) -> dict[str, int]:
        async with self.lock:
            users = await self._count("SELECT COUNT(*) AS n FROM users")
            active = await self._count(
                """
                SELECT COUNT(*) AS n FROM deals
                WHERE status IN ('open', 'awaiting_payment', 'hold', 'dispute')
                """
            )
            payouts = await self._count("SELECT COUNT(*) AS n FROM withdrawals WHERE status = 'pending'")
            return {"users": users, "active_deals": active, "payouts": payouts}

    async def _count(self, sql: str) -> int:
        cur = await self.conn.execute(sql)
        row = await cur.fetchone()
        return int(row["n"])

    async def _ensure_all(self, user_id: int) -> None:
        for currency in CURRENCIES:
            await self._ensure_currency(user_id, currency)

    async def _ensure_currency(self, user_id: int, currency: str) -> None:
        await self.conn.execute(
            """
            INSERT OR IGNORE INTO balances (user_id, currency, available_minor, hold_minor)
            VALUES (?, ?, 0, 0)
            """,
            (user_id, currency),
        )

    async def _balance_row(self, user_id: int, currency: str) -> dict | None:
        cur = await self.conn.execute(
            "SELECT * FROM balances WHERE user_id = ? AND currency = ?",
            (user_id, currency),
        )
        row = await cur.fetchone()
        return dict(row) if row else None

    async def _get_deal(self, deal_id: int) -> dict | None:
        cur = await self.conn.execute("SELECT * FROM deals WHERE id = ?", (deal_id,))
        row = await cur.fetchone()
        return dict(row) if row else None

    async def _get_by_code(self, code: str) -> dict | None:
        cur = await self.conn.execute("SELECT * FROM deals WHERE code = ?", (code,))
        row = await cur.fetchone()
        return dict(row) if row else None

    async def _get_withdrawal(self, withdrawal_id: int) -> dict | None:
        cur = await self.conn.execute("SELECT * FROM withdrawals WHERE id = ?", (withdrawal_id,))
        row = await cur.fetchone()
        return dict(row) if row else None

    async def _unique_code(self) -> str:
        for _ in range(20):
            code = "".join(secrets.choice(ALPHABET) for _ in range(6))
            if await self._get_by_code(code) is None:
                return code
        raise RuntimeError("could not allocate deal code")
