"""Plotly figures (pure functions: data in, figure out)."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from components.style import AMBER, BLUE, GRAY, LIGHT_BLUE, NAVY


def _base(fig: go.Figure, title: str = "", height: int = 380, y_title: str = "Unités vendues") -> go.Figure:
    fig.update_layout(
        title={"text": title, "font": {"size": 15, "color": NAVY}}, height=height, template="plotly_white",
        margin={"l": 10, "r": 10, "t": 50 if title else 20, "b": 10}, paper_bgcolor="white", plot_bgcolor="white",
        font={"color": NAVY}, legend={"orientation": "h", "y": -0.18}, hovermode="x unified",
        yaxis={"title": y_title, "gridcolor": "#E5E9F0", "rangemode": "tozero"}, xaxis={"gridcolor": "#F1F4F8"})
    return fig


def history_chart(points: pd.DataFrame, title: str = "Daily sales") -> go.Figure:
    """Daily line with a 7-day moving average."""
    fig = go.Figure()
    fig.add_scatter(x=points["date"], y=points["sales"], name="Ventes quotidiennes", mode="lines",
                    line={"color": LIGHT_BLUE, "width": 1.2})
    fig.add_scatter(x=points["date"], y=points["sales"].rolling(7, min_periods=1).mean(), name="Moyenne sur 7 jours",
                    mode="lines", line={"color": BLUE, "width": 2.4})
    return _base(fig, title)


def forecast_chart(history: pd.DataFrame, forecast: pd.DataFrame, tail_days: int = 120) -> go.Figure:
    """Recent history, forecast and optional empirical backtest-error envelope."""
    hist = history.tail(tail_days)
    fig = go.Figure()
    fig.add_scatter(x=hist["date"], y=hist["sales"], name="Ventes passées", mode="lines",
                    line={"color": NAVY, "width": 1.8})
    if {"lower_bound", "upper_bound"} <= set(forecast.columns):
        fig.add_scatter(x=forecast["date"], y=forecast["upper_bound"], name="Plage haute indicative",
                        mode="lines", line={"width": 0}, showlegend=False, hoverinfo="skip")
        fig.add_scatter(x=forecast["date"], y=forecast["lower_bound"], name="Plage basse indicative",
                        mode="lines", line={"width": 0}, fill="tonexty", fillcolor="rgba(29,78,216,0.14)",
                        hoverinfo="skip")
    link = pd.concat([hist.tail(1).rename(columns={"sales": "prediction"}), forecast], ignore_index=True)
    fig.add_scatter(x=link["date"], y=link["prediction"], name="Prévision", mode="lines+markers",
                    line={"color": BLUE, "width": 2.4, "dash": "dash"}, marker={"size": 4})
    boundary = hist["date"].iloc[-1]
    fig.add_shape(type="line", x0=boundary, x1=boundary, yref="paper", y0=0, y1=1, line={"color": GRAY, "width": 1, "dash": "dot"})
    fig.add_annotation(x=boundary, yref="paper", y=1.0, text="Début de la prévision", showarrow=False, xanchor="left",
                       font={"color": GRAY, "size": 11})
    return _base(fig, "Ventes passées et demande estimée", y_title="Unités vendues")


def actual_vs_predicted_chart(backtest: pd.DataFrame) -> go.Figure:
    """Validation windows: what happened versus what the selected model predicted."""
    fig = go.Figure()
    fig.add_scatter(x=backtest["date"], y=backtest["actual"], name="Ventes réelles", mode="lines+markers",
                    line={"color": NAVY, "width": 1.8}, marker={"size": 4})
    fig.add_scatter(x=backtest["date"], y=backtest["predicted"], name="Ventes estimées", mode="lines+markers",
                    line={"color": BLUE, "width": 2, "dash": "dash"}, marker={"size": 4})
    return _base(fig, "Ventes réelles et estimées sur la période de vérification")


def model_comparison_chart(comparison: pd.DataFrame) -> go.Figure:
    """WAPE per model (lower is better); the selected model is highlighted."""
    ok = comparison[comparison["status"] == "ok"].sort_values("wape", ascending=False)
    colors = [BLUE if s else LIGHT_BLUE for s in ok["selected"]]
    fig = go.Figure(go.Bar(x=ok["wape"] * 100, y=ok["model"], orientation="h", marker_color=colors,
                           text=[f"{v:.0f}%" for v in ok["wape"] * 100], textposition="outside"))
    model_labels = {
        "naive": "Dernière valeur", "moving_average": "Moyenne récente",
        "seasonal_naive": "Rythme de la semaine passée", "seasonal_average": "Moyenne saisonnière",
        "exponential_smoothing": "Lissage exponentiel",
    }
    fig.update_yaxes(ticktext=[model_labels.get(v, v.replace("_", " ")) for v in ok["model"]], tickvals=ok["model"])
    fig = _base(fig, "Erreur relative par méthode (plus bas = mieux)", height=300, y_title="")
    fig.update_xaxes(title="Erreur (%)", rangemode="tozero")
    fig.update_yaxes(title="")
    return fig


def residual_chart(backtest: pd.DataFrame) -> go.Figure:
    """Forecast error per day (actual minus predicted)."""
    err = backtest["actual"] - backtest["predicted"]
    fig = go.Figure(go.Bar(x=backtest["date"], y=err, marker_color=[BLUE if e >= 0 else AMBER for e in err]))
    fig = _base(fig, "Écart quotidien (réel moins estimé)", height=300, y_title="Unités")
    fig.update_yaxes(rangemode="normal")
    return fig


def error_by_weekday_chart(backtest: pd.DataFrame) -> go.Figure:
    """Mean absolute error per weekday."""
    frame = backtest.assign(abs_error=(backtest["actual"] - backtest["predicted"]).abs(),
                            weekday=pd.to_datetime(backtest["date"]).dt.day_name())
    order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    by_day = frame.groupby("weekday")["abs_error"].mean().reindex(order).dropna()
    labels = {"Monday": "Lundi", "Tuesday": "Mardi", "Wednesday": "Mercredi", "Thursday": "Jeudi",
              "Friday": "Vendredi", "Saturday": "Samedi", "Sunday": "Dimanche"}
    fig = go.Figure(go.Bar(x=[labels[day] for day in by_day.index], y=by_day.values, marker_color=BLUE))
    return _base(fig, "Écart moyen selon le jour de la semaine", height=300, y_title="Unités")


def ranking_chart(df: pd.DataFrame, category: str, value: str, title: str) -> go.Figure:
    """Horizontal bar ranking."""
    ordered = df.sort_values(value)
    fig = go.Figure(go.Bar(x=ordered[value], y=ordered[category], orientation="h", marker_color=BLUE))
    fig = _base(fig, title, height=320, y_title="")
    fig.update_xaxes(title="Unités vendues")
    return fig


def demand_change_chart(changes: pd.DataFrame) -> go.Figure:
    """Relative change in average daily demand (last 28 days vs the 28 days before)."""
    known = changes.dropna(subset=["change_pct"]).sort_values("change_pct")
    colors = [BLUE if v >= 0 else AMBER for v in known["change_pct"]]
    fig = go.Figure(go.Bar(x=known["change_pct"] * 100, y=known["product_id"], orientation="h", marker_color=colors))
    fig = _base(fig, "Évolution : 28 derniers jours comparés aux 28 précédents", height=320, y_title="")
    fig.update_xaxes(title="Variation (%)", rangemode="normal")
    return fig
