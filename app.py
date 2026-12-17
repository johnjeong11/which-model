"""which-model: Claude 모델과 추론도 선택을 연습하는 도구.

    streamlit run app.py
"""
from __future__ import annotations

import uuid

import streamlit as st

from ui import practice, stats
from ui.common import PAGES, get_store

st.set_page_config(page_title="which-model", page_icon="🧭", layout="centered")

# 방문은 세션이 시작될 때 한 번만 센다. Streamlit은 조작할 때마다 이 파일을 처음부터 다시 돌리므로
# 세션 상태에 표시를 남기고, 저장소도 같은 세션 id를 두 번 세지 않는다.
if "session_id" not in st.session_state:
    st.session_state["session_id"] = uuid.uuid4().hex
    get_store().record_visit(st.session_state["session_id"])

PAGES["practice"] = st.Page(practice.page, title="연습", url_path="practice", default=True)
PAGES["stats"] = st.Page(stats.page, title="통계", url_path="stats")
st.navigation(list(PAGES.values()), position="top").run()
