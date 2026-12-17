"""화면들이 함께 쓰는 것. 문제 읽기와 채점, 기록은 whichmodel 패키지가 하고 여기서는 부르기만 한다."""
from __future__ import annotations

import streamlit as st
import streamlit.components.v1 as components

from whichmodel import content, render
from whichmodel.store import Store

# 한 손으로 누르기 쉽게 고르는 칸과 버튼을 키운다
PAGE_CSS = """
<style>
.block-container{padding-top:3.2rem;padding-bottom:4rem;max-width:42rem}
div[role="radiogroup"]>label{padding:.55rem .4rem;min-height:44px;width:100%}
.stButton>button{min-height:48px;font-size:1rem}
[data-testid="stExpander"] summary{min-height:48px}
[data-testid="stElementToolbar"],.vega-embed details{display:none}
.wm-situation dt{font-size:.8rem;font-weight:700;opacity:.7;margin-top:.6rem}
.wm-situation dd{margin:0}
</style>
"""

PAGES: dict = {}  # app.py가 채운다. 화면 안에서 다른 화면으로 가는 링크에 쓴다.


@st.cache_resource
def get_facts() -> content.Facts:
    return content.load_facts()


@st.cache_resource
def get_scenarios() -> dict:
    """문제를 id로 찾을 수 있게 읽어 둔다. 잘못이 있는 문제는 내지 않는다."""
    facts = get_facts()
    return {s["id"]: s for s in content.load_scenarios() if not content.validate(s, facts)}


@st.cache_resource
def get_store() -> Store:
    return Store()


def setup_page() -> None:
    st.markdown(PAGE_CSS + render.CSS, unsafe_allow_html=True)


def html(fragment: str) -> None:
    st.markdown(fragment, unsafe_allow_html=True)


def scroll_to_top() -> None:
    """화면이 바뀌면 맨 위로 올린다. Streamlit은 다시 그려도 스크롤 자리를 그대로 둔다."""
    if not st.session_state.pop("scroll_top", False):
        return
    st.session_state["scroll_count"] = st.session_state.get("scroll_count", 0) + 1
    components.html(
        """<script>
        // %d
        const doc = window.parent.document;
        for (const el of [doc.querySelector('[data-testid="stMain"]'), doc.querySelector('section.main'),
                          doc.scrollingElement]) { if (el) el.scrollTo(0, 0); }
        </script>"""
        % st.session_state["scroll_count"],
        height=0,
    )


def link_to(name: str, label: str) -> None:
    """다른 화면으로 가는 링크. 휴대폰에서는 위쪽 메뉴가 접혀 있어 화면 안에도 둔다."""
    if name in PAGES:
        st.page_link(PAGES[name], label=label)
