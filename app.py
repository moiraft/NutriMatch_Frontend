import json
import streamlit as st

from nm_core import load_products, go
from config import PRODUCTS_PATH, STYLE_PATH
from nm_views import render_education_page, render_catalog_page, render_chat_page, render_detail_page

st.set_page_config(
    page_title="NutriMatch｜營養選品與 RAG 衛教",
    page_icon="🌿",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# 載入外部樣式表
if STYLE_PATH.exists():
    css_content = STYLE_PATH.read_text(encoding="utf-8")
    st.markdown(f"<style>{css_content}</style>", unsafe_allow_html=True)

# ---------------- 頂部三大核心導覽列 ----------------
page = st.query_params.get("page", "catalog")
logo, nav = st.columns([1.2, 1.3])
with logo:
    st.markdown(
        '<div class="wordmark">NutriMatch<span>LAB / 保健食品 × AI 問答 × RAG × 個人化推薦</span></div>',
        unsafe_allow_html=True,
    )
with nav:
    n1, n2, n3 = st.columns([1, 1, 1.1])
    n1.button(
        "🛒 選品目錄",
        on_click=go,
        args=("catalog",),
        type="primary" if page in ("catalog", "detail") else "secondary",
        use_container_width=True,
    )
    n2.button(
        "🌿 藥師衛教",
        on_click=go,
        args=("education",),
        type="primary" if page == "education" else "secondary",
        use_container_width=True,
    )
    n3.button(
        "💬 AI 小助理",
        on_click=go,
        args=("chat",),
        type="primary" if page == "chat" else "secondary",
        use_container_width=True,
    )

st.divider()

try:
    products = load_products(PRODUCTS_PATH)
except (OSError, ValueError, json.JSONDecodeError) as error:
    st.error(f"商品資料無法載入：{error}")
    st.stop()

# ---------------- 主畫面路由 ----------------
if page == "detail":
    render_detail_page(products, is_compact=False)
elif page == "education":
    render_education_page()
elif page == "chat":
    render_chat_page(products)
else:
    render_catalog_page(products, is_compact=False)

# ---------------- 頁尾 ----------------
st.divider()
if page == "chat":
    st.markdown(
        '<div class="chat-footer-compact">'
        'NutriMatch Lab · 保健食品 × AI 問答 × RAG（參考 TFDA 與國人 DRIs，僅供諮詢非醫療診斷）'
        '</div>',
        unsafe_allow_html=True,
    )
else:
    st.markdown(
        '<div class="footer">NutriMatch Lab · 保健食品 × AI 問答 × RAG × 個人化推薦</div>',
        unsafe_allow_html=True,
    )
    st.caption(
        "本系統整合 PubMed 文獻與國人膳食營養素參考攝取量，並參照 TFDA 相關法規規範，結合 RAG 提供專業衛教與商品資訊查詢。"
    )
