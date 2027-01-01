from uuid import uuid4
import streamlit as st

from .chat_service import ChatError, get_reply, settings


def go(page, product_id=None, category=None):
    st.query_params.clear()
    st.query_params["page"] = page
    if product_id:
        st.query_params["product"] = str(product_id)
    if category:
        st.session_state["category_filter"] = category
    elif page == "catalog":
        st.session_state["category_filter"] = "全部分類"

    if page in ("detail", "chat"):
        st.session_state["scroll_top_nonce"] = st.session_state.get("scroll_top_nonce", 0) + 1


def bump_picker_reset_nonce():
    st.session_state["chat_picker_reset_nonce"] = (
        st.session_state.get("chat_picker_reset_nonce", 0) + 1
    )


def reset_checkbox_states(products=None):
    old_ids = [str(x) for x in st.session_state.get("chat_selected_ids", [])]
    rec_ids = [str(x) for x in st.session_state.get("chat_recommended_ids", [])]
    nonce = st.session_state.get("chat_picker_reset_nonce", 0)

    for pid in set(old_ids + rec_ids):
        if pid:
            st.session_state.pop(f"chat_chk_{pid}", None)
            st.session_state.pop(f"chat_chk_{nonce}_{pid}", None)

    if products:
        for p in products:
            pid = str(p.get("id", "")).strip()
            if pid:
                st.session_state.pop(f"chat_chk_{pid}", None)
                st.session_state.pop(f"chat_chk_{nonce}_{pid}", None)

    bump_picker_reset_nonce()


def ask_about(product_id, products=None):
    pid = str(product_id or "").strip()
    reset_checkbox_states(products)
    nonce = st.session_state.get("chat_picker_reset_nonce", 0)
    st.session_state.pop("chat_product", None)
    st.session_state["chat_recommended_ids"] = []
    st.session_state["chat_picker_mode"] = "detail" if pid else None
    if pid:
        st.session_state["chat_selected_ids"] = [pid]
        st.session_state[f"chat_chk_{nonce}_{pid}"] = True
    else:
        st.session_state["chat_selected_ids"] = []
    go("chat")


def clear_selected_products(products=None, hide_picker=True):
    reset_checkbox_states(products)
    st.session_state["chat_selected_ids"] = []
    st.session_state.pop("chat_product", None)
    if hide_picker:
        st.session_state["chat_picker_mode"] = None
        st.session_state["chat_recommended_ids"] = []


def apply_pending_clear_selection(products):
    if st.session_state.pop("_pending_clear_selection", False):
        clear_selected_products(products, hide_picker=False)


def clear_chat(products=None):
    reset_checkbox_states(products)
    st.session_state["chat_messages"] = []
    st.session_state["chat_session"] = str(uuid4())
    st.session_state["chat_selected_ids"] = []
    st.session_state["chat_recommended_ids"] = []
    st.session_state["chat_picker_mode"] = None
    st.session_state["chat_picker_page"] = 0
    st.session_state.pop("_pending_chat_prompt", None)
    st.session_state.pop("_pending_attached_ids", None)
    st.session_state.pop("_pending_clear_selection", None)
    st.session_state.pop("chat_error", None)
    st.session_state.pop("_chat_scroll_nonce", None)

def ensure_chat_state():
    env_endpoint = settings()
    st.session_state.setdefault("api_endpoint", env_endpoint)
    st.session_state.setdefault("chat_selected_ids", [])
    st.session_state.setdefault("chat_recommended_ids", [])
    st.session_state.setdefault("chat_picker_mode", None)
    st.session_state.setdefault("chat_picker_page", 0)
    st.session_state.setdefault("chat_picker_reset_nonce", 0)

    if "chat_messages" not in st.session_state or "chat_session" not in st.session_state:
        clear_chat()


def execute_query(user_query, products, attached_product_ids=None, append_user_message=True):
    """送出問題（可附帶多項勾選商品）至後端 API 服務並寫回對話紀錄。"""
    ensure_chat_state()
    q = (user_query or "").strip()
    attached_ids = [str(pid).strip() for pid in (attached_product_ids or []) if str(pid).strip()]
    product_map = {str(p.get("id")): p for p in products if p.get("id") is not None}
    attached_products = [product_map[pid] for pid in attached_ids if pid in product_map]
    attached_names = [p.get("name") or str(p.get("id")) for p in attached_products]

    if not q:
        st.session_state["chat_error"] = "⚠️ 請先輸入問題再送出。"
        return

    display_parts = []
    if attached_names:
        prod_list = "\n\n".join(f"\u3000\u3000• {name}" for name in attached_names)
        display_parts.append(f"🎯 **針對以下商品詢問：**\n\n{prod_list}")
    display_parts.append(f"💬 **我的問題：**\n{q}")
    display_text = "\n\n".join(display_parts)

    st.session_state.pop("chat_error", None)
    if append_user_message:
        st.session_state.chat_messages.append({"role": "user", "content": display_text})
        history = [{"role": m["role"], "content": m["content"]} for m in st.session_state.chat_messages[:-1]]
    else:
        history = [{"role": m["role"], "content": m["content"]} for m in st.session_state.chat_messages[:-1]]

    if attached_ids and q:
        msg_to_send = f"指定詢問的商品ID：{', '.join(attached_ids)}；問題：{q}"
    else:
        msg_to_send = q

    try:
        reply = get_reply(msg_to_send, history, products)
    except ChatError as error:
        err_msg = error.to_user_message()
        st.session_state["chat_error"] = err_msg
        st.session_state.chat_messages.append(
            {"role": "assistant", "content": f"⚠️ {err_msg}", "mode": "error"}
        )
        return
    except Exception as error:
        err_msg = f"連線或處理失敗：{error}"
        st.session_state["chat_error"] = err_msg
        st.session_state.chat_messages.append(
            {"role": "assistant", "content": f"⚠️ {err_msg}", "mode": "error"}
        )
        return

    mode = reply.get("mode", "remote")
    fallback_err = reply.get("fallback_error")
    answer = str(reply.get("answer") or "")

    if mode == "local_fallback":
        err_prefix = (
            fallback_err.to_user_message()
            if isinstance(fallback_err, ChatError)
            else "⚠️ 遠端服務暫時無法連線"
        )
        st.session_state["chat_error"] = f"{err_prefix}（已改用本地知識庫）"

    raw_recs = reply.get("recommend_products") or []
    rec_ids = [str(pid).strip() for pid in raw_recs if pid is not None and str(pid).strip()]

    st.session_state.chat_messages.append(
        {
            "role": "assistant",
            "content": answer,
            "mode": mode,
            "recommend_products": rec_ids,
            "sources": reply.get("sources", []),
            "chunks": reply.get("chunks", []),
        }
    )

    if rec_ids:
        st.session_state["chat_recommended_ids"] = rec_ids
        st.session_state["chat_picker_mode"] = "ai"
    else:
        st.session_state["chat_recommended_ids"] = []
        if st.session_state.get("chat_picker_mode") == "ai":
            st.session_state["chat_picker_mode"] = None
