"""Build a :class:`CaseFile` from a bank account id using the AML SQLite database.

``implementations/aml_investigation/data/cli.py`` drives **pattern-based** case generation
(``build_cases`` + ``aml_cases.jsonl``). For **interactive** “investigate this account” flows,
this module resolves the account against ``transactions`` (same DB the analyst queries),
picks the **latest** transaction involving that account as the seed, and sets
``window_start`` via :func:`apply_lookback_window` (aligned with ``lookback_days`` in the CLI).

Account matching is **case-insensitive**. If no row matches exactly, a **substring** match is
tried so short ids (e.g. ``80BAFF4A0``) can match the full stored account string.
"""

from __future__ import annotations

import hashlib
import logging
import re
from typing import Any

from aieng.db_manager import DbManager
from aieng.tools.sql_database import ReadOnlySqlDatabase

from .cases import CaseFile
from .utils import apply_lookback_window

logger = logging.getLogger(__name__)

_MIN_ACCOUNT_LEN = 4
_ACCOUNT_SANITIZE: re.Pattern[str] = re.compile(r"[^0-9a-fA-F]+")


def _sanitize_bank_account(bank_account: str) -> str:
    s = str(bank_account).strip()
    if not s:
        raise ValueError("bank_account must be a non-empty string.")
    # Allow hex/alnum ids; strip common separators only (keep hex digits).
    cleaned = _ACCOUNT_SANITIZE.sub("", s)
    if len(cleaned) < _MIN_ACCOUNT_LEN:
        raise ValueError(
            f"bank_account must contain at least {_MIN_ACCOUNT_LEN} hex digits after removing separators."
        )
    return cleaned.lower()


def _sql_literal(value: str) -> str:
    return value.replace("'", "''")


def _parse_execute_table(raw: str) -> list[list[str]]:
    """Parse markdown table returned by :meth:`ReadOnlySqlDatabase.execute`."""
    if "Query Error:" in raw:
        raise RuntimeError(raw)
    lines = [ln.strip() for ln in raw.strip().splitlines() if ln.strip().startswith("|")]
    rows: list[list[str]] = []
    for ln in lines[2:]:  # skip header + separator
        cells = [c.strip() for c in ln.strip("|").split("|")]
        rows.append(cells)
    return rows


def _min_transaction_timestamp(db: ReadOnlySqlDatabase) -> str | None:
    raw = db.execute("SELECT MIN(timestamp) AS ts FROM transactions")
    rows = _parse_execute_table(raw)
    if not rows or not rows[0]:
        return None
    ts = rows[0][0]
    return ts if ts and ts.lower() != "none" else None


def _pick_seed_transaction(
    db: ReadOnlySqlDatabase,
    account: str,
) -> tuple[str, str]:
    """Return ``(transaction_id, timestamp)`` for the latest txn touching this account."""
    acc = _sql_literal(account)

    # 1) Exact match on stored values (case-insensitive via lower()).
    q_exact = f"""
    SELECT transaction_id, timestamp
    FROM transactions
    WHERE lower(from_account) = lower('{acc}') OR lower(to_account) = lower('{acc}')
    ORDER BY timestamp DESC
    LIMIT 1
    """
    raw = db.execute(q_exact)
    rows = _parse_execute_table(raw)
    if rows and len(rows[0]) >= 2:
        return rows[0][0], rows[0][1]

    # 2) Substring match (handles user typing a short prefix/suffix of a 16-char id).
    like_pat = _sql_literal(f"%{account}%")
    q_like = f"""
    SELECT transaction_id, timestamp
    FROM transactions
    WHERE lower(from_account) LIKE '{like_pat}' OR lower(to_account) LIKE '{like_pat}'
    ORDER BY timestamp DESC
    LIMIT 1
    """
    raw = db.execute(q_like)
    rows = _parse_execute_table(raw)
    if rows and len(rows[0]) >= 2:
        logger.info("Resolved account %r via substring match against transactions.", account)
        return rows[0][0], rows[0][1]

    raise ValueError(
        f"No transactions found for account `{account}`. "
        "Use an account id that appears in your AML database (see `aml_cases.jsonl` or load data via "
        "`implementations/aml_investigation/data/cli.py create-db`)."
    )


def build_case_file_from_bank_account(
    bank_account: str,
    *,
    lookback_days: int = 30,
    trigger_label: str = "USER_CHAT_INVESTIGATION",
    db: ReadOnlySqlDatabase | None = None,
    agent_name: str = "CaseFromAccount",
) -> CaseFile:
    """Build a :class:`CaseFile` for the analyst agent from a single bank account id.

    Fields match the agent contract (``case_id``, ``seed_transaction_id``, ``seed_timestamp``,
    ``window_start``, ``trigger_label``).

    Parameters
    ----------
    bank_account
        Account identifier (hex/alphanumeric), with or without separators. Short ids are
        matched as substrings against ``from_account`` / ``to_account``.
    lookback_days
        Passed to :func:`apply_lookback_window` (same role as ``--lookback-days`` in
        ``create_cases`` in ``cli.py``).
    trigger_label
        Label stored on the case (default: chat-driven investigation).
    db
        Optional :class:`ReadOnlySqlDatabase`; default uses :class:`DbManager` AML DB.
    agent_name
        Audit label for DB tool usage.

    Returns
    -------
    CaseFile
        Validated case metadata for :func:`create_aml_investigation_agent` runs.
    """
    if lookback_days < 0:
        raise ValueError("lookback_days must be >= 0")

    account = _sanitize_bank_account(bank_account)
    db = db or DbManager.get_instance().aml_db(agent_name=agent_name)

    txn_id, seed_ts_raw = _pick_seed_transaction(db, account)
    min_ts = _min_transaction_timestamp(db)

    window_start = apply_lookback_window(seed_ts_raw, lookback_days, min_timestamp=min_ts)
    case_id = hashlib.sha256(f"{account}:{txn_id}".encode()).hexdigest()[:16]

    return CaseFile(
        case_id=case_id,
        seed_transaction_id=txn_id,
        seed_timestamp=seed_ts_raw.strip(),
        window_start=window_start,
        trigger_label=trigger_label,
    )


def case_file_from_bank_account_json(
    bank_account: str,
    **kwargs: Any,
) -> dict[str, Any]:
    """Same as :func:`build_case_file_from_bank_account` but return a JSON-ready ``dict``."""
    return build_case_file_from_bank_account(bank_account, **kwargs).model_dump(mode="json")
