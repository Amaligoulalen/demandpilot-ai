"""Thin HTTP client for the DemandPilot API (the frontend never imports the engine)."""

from __future__ import annotations

import os

import httpx
import streamlit as st

API_URL = os.getenv("DEMANDPILOT_API_URL", "http://127.0.0.1:8000").rstrip("/")
TIMEOUT = httpx.Timeout(90.0, connect=5.0)


class ApiError(Exception):
    """A readable error to show to the user."""


def _handle(response: httpx.Response) -> dict:
    if response.status_code >= 400:
        try:
            message = response.json()["error"]["message"]
        except (ValueError, KeyError, TypeError):
            message = f"The API answered with status {response.status_code}."
        raise ApiError(message)
    return response.json()


def _request(method: str, path: str, **kwargs) -> dict:
    try:
        with httpx.Client(base_url=API_URL, timeout=TIMEOUT) as client:
            return _handle(client.request(method, path, **kwargs))
    except httpx.ConnectError as exc:
        raise ApiError(
            f"Cannot reach the API at {API_URL}. Start it with: uvicorn demandpilot.api.main:app --reload"
        ) from exc
    except httpx.TimeoutException as exc:
        raise ApiError("The API took too long to answer. Please try again.") from exc


@st.cache_data(ttl=120, show_spinner=False)
def get(path: str, params: tuple = ()) -> dict:
    """Cached GET. ``params`` is a tuple of (key, value) pairs; ``None`` values are dropped."""
    return _request("GET", path, params={k: v for k, v in params if v is not None})


@st.cache_data(ttl=120, show_spinner=False)
def post(path: str, payload: tuple) -> dict:
    """Cached POST with a payload given as a tuple of (key, value) pairs."""
    return _request("POST", path, json={k: v for k, v in payload if v is not None})


def query(**params) -> tuple:
    """Build a hashable params tuple for the cached helpers."""
    return tuple(sorted(params.items()))


def call_or_stop(func, *args):
    """Run an API call; on failure show the message and stop the page."""
    try:
        return func(*args)
    except ApiError as exc:
        st.error(str(exc))
        st.stop()
