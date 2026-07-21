"""Matplotlib leaderboard helpers for hourly KPI forecasting experiments."""

from __future__ import annotations

from collections.abc import Sequence

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.figure import Figure


def _finite_leaderboard_rows(
    results_df: pd.DataFrame,
    *,
    value_col: str,
    label_col: str,
) -> pd.DataFrame:
    missing = [col for col in (value_col, label_col) if col not in results_df.columns]
    if missing:
        raise ValueError(f"results_df is missing required column(s): {', '.join(missing)}")
    return results_df.dropna(subset=[value_col]).copy()


def _format_hour_label(horizon: object) -> str:
    try:
        h = float(horizon)
    except (TypeError, ValueError):
        return f"h = {horizon} hour(s)"
    if h.is_integer():
        return f"h = {int(h)} hour(s)"
    return f"h = {h:g} hour(s)"


def _plot_horizontal_crps_bars(
    ax: Axes,
    data: pd.DataFrame,
    *,
    value_col: str,
    label_col: str,
    title: str,
    show_values: bool,
) -> None:
    d = data.sort_values(value_col, ascending=True).reset_index(drop=True)
    y = np.arange(len(d))
    cmap = plt.get_cmap("viridis")
    colors = cmap(np.linspace(0.25, 0.85, max(len(d), 1)))

    ax.barh(y, d[value_col].to_numpy(dtype=float), color=colors, height=0.65)
    ax.set_yticks(y, d[label_col].astype(str).to_list(), fontsize=8)
    ax.invert_yaxis()
    ax.set_xlabel("Mean CRPS")
    ax.set_title(title, fontsize=10)
    ax.grid(True, axis="x", alpha=0.3)

    if show_values:
        for yi, val in zip(y, d[value_col].to_numpy(dtype=float), strict=True):
            ax.text(float(val), float(yi), f"  {val:.5f}", va="center", fontsize=8, color="0.2")


def plot_hourly_mean_crps_leaderboard(
    results_df: pd.DataFrame,
    *,
    value_col: str = "mean_crps",
    label_col: str = "model",
    horizon: int | float | str = 1,
    title: str = "Mean CRPS by method and horizon (lower is better)",
    show_values: bool = False,
) -> tuple[Figure, Axes]:
    """Draw a single hourly mean-CRPS leaderboard.

    Use this when the experiment has one forecast horizon, such as ``h = 1``
    hour.  Rows are sorted best-to-worst because lower CRPS is better.
    """
    label_col = label_col if label_col in results_df.columns else "predictor_id"
    d = _finite_leaderboard_rows(results_df, value_col=value_col, label_col=label_col)
    fig, ax = plt.subplots(figsize=(5.0, max(3.0, 0.42 * len(d) + 1.0)), layout="constrained")

    if d.empty:
        ax.text(0.5, 0.5, "No rows with finite mean CRPS to plot.", ha="center", va="center")
        ax.set_axis_off()
        return fig, ax

    _plot_horizontal_crps_bars(
        ax,
        d,
        value_col=value_col,
        label_col=label_col,
        title=_format_hour_label(horizon),
        show_values=show_values,
    )
    fig.suptitle(title, fontsize=12)
    return fig, ax


def plot_hourly_mean_crps_by_horizon(
    results_df: pd.DataFrame,
    *,
    value_col: str = "mean_crps",
    label_col: str = "model",
    horizon_col: str = "horizon",
    horizons: Sequence[int | float | str] | None = None,
    default_horizon: int | float | str = 1,
    title: str = "Mean CRPS by method and horizon (lower is better)",
    show_values: bool = False,
) -> tuple[Figure, list[Axes]]:
    """Draw one hourly mean-CRPS leaderboard panel per horizon.

    ``RESULTS_DF`` frames from ``build_leaderboard`` can be passed directly.  If
    no ``horizon`` column exists, all rows are plotted as ``h = 1 hour(s)``.
    """
    label_col = label_col if label_col in results_df.columns else "predictor_id"
    d = _finite_leaderboard_rows(results_df, value_col=value_col, label_col=label_col)

    if d.empty:
        fig, ax = plt.subplots(figsize=(5.0, 3.5), layout="constrained")
        ax.text(0.5, 0.5, "No rows with finite mean CRPS to plot.", ha="center", va="center")
        ax.set_axis_off()
        return fig, [ax]

    if horizon_col not in d.columns:
        d[horizon_col] = default_horizon

    plotted_horizons = list(horizons) if horizons is not None else sorted(d[horizon_col].dropna().unique())
    if not plotted_horizons:
        plotted_horizons = [default_horizon]

    n = len(plotted_horizons)
    max_rows = max(int((d[horizon_col] == h).sum()) for h in plotted_horizons)
    fig_height = max(3.2, 0.42 * max_rows + 1.2)
    fig, axes = plt.subplots(1, n, figsize=(5.0 * n, fig_height), layout="constrained", squeeze=False)
    ax_row = list(axes[0])

    for ax, h in zip(ax_row, plotted_horizons, strict=True):
        dh = d[d[horizon_col] == h]
        if dh.empty:
            ax.text(0.5, 0.5, f"No rows for {_format_hour_label(h)}.", ha="center", va="center")
            ax.set_axis_off()
            continue
        _plot_horizontal_crps_bars(
            ax,
            dh,
            value_col=value_col,
            label_col=label_col,
            title=_format_hour_label(h),
            show_values=show_values,
        )

    fig.suptitle(title, fontsize=12)
    return fig, ax_row


def display_hourly_mean_crps_leaderboard(
    results_df: pd.DataFrame,
    *,
    value_col: str = "mean_crps",
    label_col: str = "model",
    horizon_col: str = "horizon",
    default_horizon: int | float | str = 1,
    show_values: bool = False,
) -> None:
    """Display an hourly leaderboard in a notebook.

    Uses a single ``h = 1 hour(s)`` panel when there is no horizon column or only
    one horizon, and small multiples when multiple hourly horizons are present.
    """
    if results_df.empty:
        print("RESULTS_DF is empty - add at least one predictor, then re-run the backtest loop.")
        return

    if horizon_col in results_df.columns and results_df[horizon_col].nunique(dropna=True) > 1:
        plot_hourly_mean_crps_by_horizon(
            results_df,
            value_col=value_col,
            label_col=label_col,
            horizon_col=horizon_col,
            default_horizon=default_horizon,
            show_values=show_values,
        )
    else:
        horizon = results_df[horizon_col].dropna().iloc[0] if horizon_col in results_df.columns else default_horizon
        plot_hourly_mean_crps_leaderboard(
            results_df,
            value_col=value_col,
            label_col=label_col,
            horizon=horizon,
            show_values=show_values,
        )
    plt.show()


__all__ = [
    "display_hourly_mean_crps_leaderboard",
    "plot_hourly_mean_crps_by_horizon",
    "plot_hourly_mean_crps_leaderboard",
]
