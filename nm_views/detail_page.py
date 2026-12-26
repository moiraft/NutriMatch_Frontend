import streamlit as st

from nm_core import ask_about, go
from nm_ui import cards, picture, esc, scroll_page_to_top


SAFETY_FLAG_DEFS = (
    ("anticoagulant_warning", "🩸", "抗凝血劑交互作用提醒"),
    ("hypoglycemic_warning", "🍬", "降血糖藥物交互作用提醒"),
    ("antibiotic_interval", "💊", "抗生素服用間隔提醒"),
    ("kidney_caution", "🫘", "腎功能族群審慎評估"),
)


def _render_safety_guardrails(safety):
    status_map = {
        "safe": ("✅ 可安心補充", st.success),
        "consult_doctor": ("💬 建議諮詢醫師", st.warning),
        "avoid": ("🚫 建議避免使用", st.error),
    }
    active_flags = [(icon, label) for key, icon, label in SAFETY_FLAG_DEFS if bool(safety.get(key))]
    pregnancy_safe = str(safety.get("pregnancy_safe") or "").strip().lower()
    breastfeeding_safe = str(safety.get("breastfeeding_safe") or "").strip().lower()
    allergens = safety.get("allergens") or []

    if not (active_flags or pregnancy_safe or breastfeeding_safe or allergens):
        return

    st.markdown("#### 🛡️ 用藥與族群安全提示")
    if active_flags:
        st.warning("\n".join(f"- {icon} **{label}**" for icon, label in active_flags))
    if pregnancy_safe or breastfeeding_safe:
        col1, col2 = st.columns(2)
        if pregnancy_safe:
            with col1:
                label_txt, box_fn = status_map.get(pregnancy_safe, (pregnancy_safe, st.info))
                box_fn(f"🤰 **懷孕族群**\n\n{label_txt}")
        if breastfeeding_safe:
            with col2:
                label_txt, box_fn = status_map.get(breastfeeding_safe, (breastfeeding_safe, st.info))
                box_fn(f"🤱 **哺乳族群**\n\n{label_txt}")
    if allergens:
        badges = " ".join(f":orange-background[⚠️ {item}]" for item in allergens)
        st.markdown(f"**過敏原提示：** {badges}")


def render_detail_page(products, is_compact=False):
    nonce = st.session_state.pop("scroll_top_nonce", None)
    if nonce is not None:
        scroll_page_to_top(nonce)

    product_id = st.query_params.get("product", "")
    product = next((p for p in products if str(p.get("id")) == str(product_id)), None)
    st.button("← 返回選品目錄", on_click=go, args=("catalog",))
    if product is None:
        st.warning("找不到這項商品，商品可能已更新。請返回列表重新選擇。")
        return

    category = product.get("category") or "其他分類"
    brand = product.get("brand") or "其他品牌"
    name = product.get("name") or "未命名商品"
    description = product.get("description") or ""
    ingredients = product.get("ingredients") or []
    usage = product.get("usage") or ""
    recommended_time = product.get("recommended_time") or ""
    recommended = product.get("recommended") or ""
    consumption_timing = product.get("consumption_timing") or []
    dosage_form = product.get("dosage_form") or ""
    precautions = product.get("precautions") or []
    safety = product.get("safety_guardrails") or {}

    st.caption(f"商品 / {category} / {name}")
    image_col, info = st.columns([1, 1] if is_compact else [1, 1.15], gap="large")
    with image_col:
        picture(product)
        if product.get("demo"):
            st.caption("示意包裝，非品牌實際商品照片")
    with info:
        st.markdown(f'<div class="eyebrow">{esc(brand)}</div>', unsafe_allow_html=True)
        st.markdown(f"## {name}")
        if description:
            st.write(description)
        st.divider()
        st.write("**商品分類：**", category)
        st.write("**劑型：**", dosage_form or "尚未提供")
        st.write("**主要成分：**", "、".join(ingredients) or "尚未提供")
        if recommended:
            st.write("**適用對象：**", recommended)
        if recommended_time:
            st.write("**建議時段：**", recommended_time)

        st.button(
            "💬 詢問這項商品",
            type="primary",
            on_click=ask_about,
            args=(product.get("id"), products),
            use_container_width=True,
        )

    st.divider()
    overview, usage_tab, notes_tab = st.tabs(["商品介紹", "食用方式", "注意事項"])
    with overview:
        st.markdown("#### 商品介紹")
        st.write(description or "尚未提供商品介紹。")
    with usage_tab:
        left_usage, right_usage = st.columns(2)
        with left_usage:
            st.markdown("#### 食用方式")
            st.write(usage or "尚未提供；請依商品包裝標示。")
        with right_usage:
            if consumption_timing:
                st.markdown("#### 建議食用時機")
                st.markdown("、".join(str(item) for item in consumption_timing))
    with notes_tab:
        left_column, right_column = st.columns(2)
        with left_column:
            st.markdown("#### 注意事項")
            if precautions:
                st.markdown("\n".join(f"- {item}" for item in precautions))
            else:
                st.write("尚未提供；請查閱商品包裝與來源。")
        with right_column:
            _render_safety_guardrails(safety)

    cur_cat = (category or "").strip()
    related = [
        p
        for p in products
        if (p.get("category") or "其他分類").strip() == cur_cat
        and str(p.get("id")) != str(product.get("id"))
    ][: 2 if is_compact else 3]
    if related:
        st.divider()
        st.subheader("同分類商品")
        cards(related, "related", is_compact=is_compact)
