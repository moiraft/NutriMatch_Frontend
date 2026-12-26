import base64
import streamlit as st

from config import BASE
from nm_core import go
from .helpers import esc


def picture(product):
    image = str(product.get("image_url", ""))
    if image.startswith(("https://", "http://")):
        st.image(image, use_container_width=True)
        return
    local = (BASE / image).resolve() if image else None
    if local and local.is_relative_to(BASE) and local.is_file():
        if local.suffix.lower() == ".svg":
            encoded = base64.b64encode(local.read_bytes()).decode()
            st.markdown(
                f'<img class="product-image" src="data:image/svg+xml;base64,{encoded}" alt="{esc(product.get("name", ""))}">',
                unsafe_allow_html=True,
            )
        else:
            st.image(str(local), use_container_width=True)
    else:
        st.markdown('<div class="missing-image">🌿<br>商品圖片待補</div>', unsafe_allow_html=True)


def cards(items, prefix, is_compact=False):
    columns_count = 2 if is_compact else 3
    for start in range(0, len(items), columns_count):
        columns = st.columns(columns_count, gap="medium" if is_compact else "large")
        for col, product in zip(columns, items[start : start + columns_count]):
            brand = esc(product.get("brand") or "其他品牌")
            category = esc(product.get("category") or "其他分類")
            name = esc(product.get("name") or "未命名商品")
            desc = esc(product.get("description") or "")
            dosage = esc(product.get("dosage_form") or "規格待補")

            with col, st.container(border=True):
                picture(product)
                st.markdown(
                    f'<div class="line-clamp-1" style="font-size:0.82rem;color:#6b7c74;">{brand} / {category}</div>',
                    unsafe_allow_html=True,
                )
                st.markdown(f'<h4 class="card-title">{name}</h4>', unsafe_allow_html=True)
                st.markdown(f'<div class="card-desc">{desc}</div>', unsafe_allow_html=True)
                st.markdown(
                    f'<div class="line-clamp-1" style="font-size:0.82rem;color:#6b7c74;margin-bottom:8px;">{dosage}</div>',
                    unsafe_allow_html=True,
                )
                st.button(
                    "查看商品  ↗",
                    key=f'{prefix}_{product.get("id")}',
                    use_container_width=True,
                    on_click=go,
                    args=("detail", product.get("id")),
                )
