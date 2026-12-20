"""Talk to the CustomerIQ API. The dashboard never touches the database directly."""

import os

import pandas as pd
import requests
import streamlit as st

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")


def call(method: str, path: str, **options):
    """Call the API, or show a helpful message and stop the page."""
    try:
        response = requests.request(method, f"{API_URL}{path}", timeout=60, **options)
    except requests.RequestException:
        st.error("The API is not running. Start it in another terminal:")
        st.code("uvicorn api.main:app", language="bash")
        st.stop()
    if not response.ok:
        try:
            detail = response.json().get("detail")
        except ValueError:
            detail = "The API could not answer this request."
        st.error(detail if isinstance(detail, str) else "The API rejected these values.")
        st.stop()
    return response.json()


@st.cache_data(ttl=600, show_spinner="Loading...")
def get(path: str, params: dict | None = None):
    return call("GET", path, params=params)


@st.cache_data(ttl=600, show_spinner="Working out the plan...")
def post(path: str, body: dict):
    return call("POST", path, json=body)


def get_table(path: str, params: dict | None = None) -> pd.DataFrame:
    return pd.DataFrame(get(path, params))
