from aieng.agent_evals.aml_investigation.data import CaseFile, build_case_file_from_bank_account


def build_case_file_for_account(account: str, lookback_days: int = 30) -> CaseFile:
    """Build a :class:`CaseFile` for the analyst agent from a single bank account id.

    Fields match the agent contract (``case_id``, ``seed_transaction_id``, ``seed_timestamp``,
    ``window_start``, ``trigger_label``).

    Parameters
    ----------
    bank_account
        Account identifier (hex/alphanumeric), with or without separators. Short ids are
        matched as substrings against ``from_account`` / ``to_account``.
    Returns
    -------
    CaseFile
        Validated case metadata for :func:`create_aml_investigation_agent` runs.
    """
    return build_case_file_from_bank_account(account, lookback_days=lookback_days)