"""Visual identity: restrained light theme, navy text, blue accent, KPI cards."""

from __future__ import annotations

from html import escape

import streamlit as st

NAVY, BLUE, LIGHT_BLUE, GRAY, AMBER, RED = "#0F1B3D", "#1D4ED8", "#93C5FD", "#94A3B8", "#B45309", "#B91C1C"

_CSS = f"""
<style>
html, body, [class*="css"] {{ font-family: "Inter", "Segoe UI", "Helvetica Neue", Arial, sans-serif; }}
.block-container {{ padding-top: 2rem; max-width: 1200px; }}
h1, h2, h3 {{ color: {NAVY}; letter-spacing: -0.01em; }}
.dp-title {{ font-size: 1.75rem; font-weight: 700; color: {NAVY}; margin: 0; }}
.dp-subtitle {{ color: #475569; margin: 0.15rem 0 1.25rem 0; }}
.dp-kpi {{ background: #F3F5F9; border: 1px solid #E2E8F0; border-left: 4px solid {BLUE};
          border-radius: 6px; padding: 0.85rem 1rem; height: 100%; }}
.dp-kpi .label {{ font-size: 0.8rem; color: #475569; }}
.dp-kpi .value {{ font-size: 1.6rem; font-weight: 700; color: {NAVY}; line-height: 1.25; }}
.dp-kpi .hint {{ font-size: 0.75rem; color: #64748B; }}
.dp-note {{ border-left: 3px solid {AMBER}; background: #FFFBEB; padding: 0.6rem 0.9rem; border-radius: 4px;
           color: #78350F; font-size: 0.9rem; margin: 0.5rem 0; }}
</style>
"""


def setup_page(title: str, subtitle: str = "") -> None:
    """Page config + CSS + header. Must be the first Streamlit call of a page."""
    st.set_page_config(page_title=f"{title} | DemandPilot AI", layout="wide")
    st.markdown(_CSS, unsafe_allow_html=True)
    st.markdown(f'<p class="dp-title">{escape(title)}</p><p class="dp-subtitle">{escape(subtitle)}</p>',
                unsafe_allow_html=True)


def kpi_card(column, label: str, value: str, hint: str = "") -> None:
    """Render one KPI card inside a Streamlit column."""
    column.markdown(
        f'<div class="dp-kpi"><div class="label">{escape(label)}</div><div class="value">{escape(value)}</div>'
        f'<div class="hint">{escape(hint)}</div></div>', unsafe_allow_html=True)


def note(text: str) -> None:
    """Amber caution box (limitations, fallbacks)."""
    st.markdown(f'<div class="dp-note">{escape(text)}</div>', unsafe_allow_html=True)


def show_figure(fig) -> None:
    """Render a Plotly figure across Streamlit versions."""
    try:
        st.plotly_chart(fig, width="stretch")
    except TypeError:
        st.plotly_chart(fig, use_container_width=True)


def show_table(df) -> None:
    """Render a DataFrame across Streamlit versions."""
    try:
        st.dataframe(df, width="stretch", hide_index=True)
    except TypeError:
        st.dataframe(df, use_container_width=True, hide_index=True)


def fmt(value: float | None, digits: int = 1, suffix: str = "") -> str:
    """Format numbers for display; ``None`` becomes 'n/a'."""
    return "n/a" if value is None else f"{value:,.{digits}f}{suffix}"


def pct(value: float | None, signed: bool = False) -> str:
    """Format a ratio as a percentage."""
    if value is None:
        return "n/a"
    return f"{value * 100:+.0f}%" if signed else f"{value * 100:.0f}%"
