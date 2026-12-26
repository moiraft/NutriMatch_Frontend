import streamlit as st

from nm_core import filter_products
from nm_ui import cards


def render_catalog_page(products, is_compact=False):
    st.markdown('<div class="eyebrow">NUTRITION APOTHECARY & CATALOG</div>', unsafe_allow_html=True)
    st.title("🛒 營養選品目錄")
    st.write("探索全系列保健與營養品。支援分類篩選、成分關鍵字查詢，並可切換至 AI 小助理分頁即時諮詢。")

    categories = ["全部分類"] + sorted({p["category"] for p in products if p.get("category")})
    brands = ["全部品牌"] + sorted({p["brand"] for p in products if p.get("brand")})
    if st.session_state.get("category_filter") not in categories:
        st.session_state["category_filter"] = categories[0]
    if st.session_state.get("brand_filter") not in brands:
        st.session_state["brand_filter"] = brands[0]

    with st.container(border=True):
        if is_compact:
            query = st.text_input("搜尋商品或成分", placeholder="例如：魚油、B 群、DHA", key="search")
            c1, c2, c3 = st.columns(3)
            category = c1.selectbox("分類", categories, key="category_filter")
            brand = c2.selectbox("品牌", brands, key="brand_filter")
            order = c3.selectbox("排序", ["預設順序", "商品名稱"])
        else:
            a, b, c, d = st.columns([2.5, 1, 1, 1])
            query = a.text_input("搜尋商品或成分", placeholder="例如：魚油、B 群、DHA", key="search")
            category = b.selectbox("分類", categories, key="category_filter")
            brand = c.selectbox("品牌", brands, key="brand_filter")
            order = d.selectbox("排序", ["預設順序", "商品名稱"])

    items = filter_products(products, query, category, brand, order)
    st.caption(f"共 {len(items)} 項選品資料")
    if not items:
        st.info("沒有符合條件的商品，試著換個關鍵字或放寬篩選。")
    cards(items, "catalog", is_compact=is_compact)
