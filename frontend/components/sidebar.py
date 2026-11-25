"""Shared sidebar widgets: data provenance banner and store/product selectors."""

from __future__ import annotations

import streamlit as st

from components import api_client as api

ALL_STORES = "All stores"


def data_banner() -> dict:
    """Show the data provenance and return the API health payload."""
    health = api.call_or_stop(api.get, "/health")
    if "synthetic" in health["data_source"]:
        st.sidebar.warning("Data source: SYNTHETIC development sample. These are not real sales.")
    else:
        st.sidebar.caption(f"Data source: {health['data_source']}")
    return health


def select_store(allow_all: bool = True, key: str = "store") -> str | None:
    """Store selector; returns ``None`` for 'All stores'."""
    stores = api.call_or_stop(api.get, "/sales/stores")["stores"]
    options = ([ALL_STORES] if allow_all else []) + stores
    choice = st.sidebar.selectbox("Store", options, key=key)
    return None if choice == ALL_STORES else choice


def select_product(store: str | None, allow_all: bool = False, key: str = "product") -> str | None:
    """Product selector limited to the products sold in the chosen store."""
    products = api.call_or_stop(api.get, "/sales/products", api.query(store_id=store))["products"]
    options = (["All products"] if allow_all else []) + products
    choice = st.sidebar.selectbox("Product", options, key=key)
    return None if choice == "All products" else choice
