import math
import streamlit as st

from nm_core import (
    apply_pending_clear_selection,
    clear_chat,
    clear_selected_products,
    ensure_chat_state,
    execute_query,
    go,
)
from nm_ui import picture, esc, scroll_page_to_top


def _render_product_picker(products):
    picker_mode = st.session_state.get("chat_picker_mode")
    selected_set = {str(x) for x in st.session_state.get("chat_selected_ids", [])}
    rec_ids = [str(x) for x in st.session_state.get("chat_recommended_ids", [])]

    selectable_products = []
    expander_title = ""
    if picker_mode == "detail":
        selectable_products = products[:]
        expander_title = "📦 您要詢問的商品："
    elif picker_mode == "ai" and rec_ids:
        rec_set = set(rec_ids)
        selectable_products = [p for p in products if str(p.get("id")) in rec_set]
        expander_title = "📦 當前推薦的商品："

    if not (selectable_products and expander_title):
        return

    per_page = 4
    total_pages = math.ceil(len(selectable_products) / per_page)
    page_sig = f"{picker_mode}:{len(selectable_products)}:{','.join(rec_ids)}"
    if st.session_state.get("chat_picker_sig") != page_sig:
        st.session_state["chat_picker_sig"] = page_sig
        st.session_state["chat_picker_page"] = 0

    page_idx = max(0, min(st.session_state.get("chat_picker_page", 0), total_pages - 1))
    st.session_state["chat_picker_page"] = page_idx

    with st.expander(expander_title, expanded=True):
        h_left, h_right = st.columns([3, 1], vertical_alignment="bottom")
        h_left.caption("勾選後，可在下方直接打字一併提問；翻頁不會遺失已勾選項目。")
        h_right.markdown(
            f"<div style='text-align:right;color:#6b7c74;font-size:0.9rem;'>"
            f"第 {page_idx + 1} / {total_pages} 頁（共 {len(selectable_products)} 項）</div>",
            unsafe_allow_html=True,
        )

        col_prev, col_cards, col_next = st.columns([0.6, 10, 0.6], vertical_alignment="center")
        with col_prev:
            if st.button(
                "◀",
                key="chat_picker_prev",
                disabled=(page_idx == 0),
                use_container_width=True,
            ):
                st.session_state["chat_picker_page"] = page_idx - 1
                st.rerun()

        with col_next:
            if st.button(
                "▶",
                key="chat_picker_next",
                disabled=(page_idx >= total_pages - 1),
                use_container_width=True,
            ):
                st.session_state["chat_picker_page"] = page_idx + 1
                st.rerun()

        with col_cards:
            start = page_idx * per_page
            current_items = selectable_products[start : start + per_page]
            cols = st.columns(per_page)

            # 先保留其他頁已勾選的 ID，只更新目前這一頁的勾選狀態
            current_page_ids = {str(p.get("id", start + i)) for i, p in enumerate(current_items)}
            updated_selected = {pid for pid in selected_set if pid not in current_page_ids}

            for idx, p in enumerate(current_items):
                pid = str(p.get("id", start + idx))
                chk_key = f"chat_chk_{pid}"
                if chk_key not in st.session_state:
                    st.session_state[chk_key] = pid in selected_set

                with cols[idx], st.container(border=True):
                    picture(p)
                    st.markdown(f"**{esc(p.get('name') or '未命名商品')}**")
                    st.caption(p.get("category") or "其他分類")
                    desc = (p.get("description") or "").strip()
                    st.markdown(
                        f'<div class="line-clamp-1" style="font-size:0.82rem;color:#55655d;margin-bottom:6px;">'
                        f'{esc(desc or p.get("dosage_form") or "規格待補")}</div>',
                        unsafe_allow_html=True,
                    )
                    if st.checkbox("選取此商品", key=chk_key):
                        updated_selected.add(pid)
                    st.button(
                        "查看詳情  ↗",
                        key=f"chat_picker_detail_{pid}",
                        use_container_width=True,
                        on_click=go,
                        args=("detail", pid),
                    )

            st.session_state["chat_selected_ids"] = list(updated_selected)


def render_chat_page(products):
    """完整分頁版 AI 小助理（固定對話區＋左右分頁商品卡＋動態引用預覽＋底部輸入）。"""
    nonce = st.session_state.pop("scroll_top_nonce", None)
    if nonce is not None:
        scroll_page_to_top(nonce)

    ensure_chat_state()
    apply_pending_clear_selection(products)

    st.markdown(
        '<div class="eyebrow" style="margin-top: 4px; margin-bottom: 6px;">AI PHARMACIST ASSISTANT & RAG</div>',
        unsafe_allow_html=True,
    )
    header_l, header_r = st.columns([5, 1], vertical_alignment="center")
    with header_l:
        st.markdown("### 💬 AI 小助理", unsafe_allow_html=False)
        st.caption("查詢醫學根據的營養知識、建議攝取量，提供保健食品問答、比較與個人化推薦")
    with header_r:
        if st.button("🗑️ 清空", key="chat_page_clear", use_container_width=True):
            clear_chat()
            st.rerun()

    if err := st.session_state.pop("chat_error", None):
        st.toast(err)

    # 1. 固定高度對話歷史區域
    chat_box = st.container(height=560, border=True)
    with chat_box:
        if not st.session_state.chat_messages:
            with st.chat_message("assistant", avatar="🌿"):
                st.write(
                    "嗨！我是 NutriMatch 智慧小助理 🥸 \n\n"
                    "歡迎隨時發問！讓我幫你解答營養疑問，"
                    "陪你找到適合自己的保健食品選擇！"
                )

        for message in st.session_state.chat_messages:
            role = message.get("role", "assistant")
            avatar = "🌿" if role == "assistant" else None
            with st.chat_message(role, avatar=avatar):
                if role == "assistant" and message.get("mode") == "local_fallback":
                    st.caption("已改用本地知識庫")
                st.write(message.get("content", ""))

                chunks = message.get("chunks") or []
                if chunks:
                    with st.expander(f"🔍 臨床依據（命中 {len(chunks)} 筆切塊）", expanded=False):
                        for c_idx, c in enumerate(chunks):
                            score_pct = int(float(c.get("score", 0.0)) * 100)
                            score_color = "#198754" if score_pct >= 85 else "#d97706"
                            st.markdown(
                                f"<div style='background:#ffffff;border-left:3px solid {score_color};"
                                f"padding:6px 10px;margin-bottom:6px;border-radius:4px;font-size:12px;'>"
                                f"<div style='display:flex;justify-content:space-between;'>"
                                f"<strong>#{c_idx + 1} <code>{esc(c.get('chunk_id', ''))}</code></strong>"
                                f"<span style='color:{score_color};font-weight:700;'>相似度：{score_pct}%</span></div>"
                                f"<div style='color:#666;'>出處：{esc(c.get('document', ''))}</div>"
                                f"<div style='color:#333;margin-top:2px;'><em>\"{esc(c.get('snippet', ''))}\"</em></div>"
                                f"</div>",
                                unsafe_allow_html=True,
                            )

                for source_index, source in enumerate(message.get("sources") or []):
                    url = str(source.get("url") or "")
                    if url.startswith(("https://", "http://")):
                        st.link_button(
                            f"參考來源 {source_index + 1}：{source.get('title') or url}",
                            url,
                        )

    # 2. 下拉商品選取區
    _render_product_picker(products)

    # 3. 動態引用預覽區
    chosen_ids = [str(x) for x in st.session_state.get("chat_selected_ids", [])]
    chosen_products = [p for p in products if str(p.get("id")) in set(chosen_ids)]
    chosen_names = [p.get("name") or str(p.get("id")) for p in chosen_products]

    if chosen_names:
        with st.container(border=True):
            st.markdown("🔗 **即將協同以下商品一同送出詢問：**")
            st.write(" ｜ ".join(f"`{name}`" for name in chosen_names))
            st.button(
                "❌ 清空選取",
                key="chat_clear_selected",
                on_click=clear_selected_products,
                args=(products, False),
            )

    # 4. 底部全寬輸入框
    placeholder_text = (
        f"針對已選取的 {len(chosen_names)} 項商品提問..."
        if chosen_names
        else "輸入問題，例如：魚油跟抗凝血藥可以一起吃嗎？"
    )
    prompt = st.chat_input(placeholder_text, key="chat_page_input")
    if prompt:
        execute_query(prompt, products, attached_product_ids=chosen_ids)
        st.session_state["_pending_clear_selection"] = True
        st.rerun()
