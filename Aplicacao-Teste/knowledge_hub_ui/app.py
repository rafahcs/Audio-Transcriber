import streamlit as st

from knowledge_hub_ui.client import MESSAGES, ApiStatus, check_api
from knowledge_hub_ui.config import load_ui_settings

st.set_page_config(page_title="Knowledge Hub")
st.title("Knowledge Hub")

try:
    settings = load_ui_settings()
except ValueError:
    st.error("Configuração da interface inválida.")
    st.stop()

status = check_api(settings.api_base_url, settings.api_timeout)
show = {ApiStatus.OK: st.success, ApiStatus.DEGRADED: st.warning, ApiStatus.UNAVAILABLE: st.error}
show[status](MESSAGES[status])
