"""藥師衛教與用藥安全專區模組（含 RAG 資料溯源標籤與官方指引跳轉）。"""
import html
import json
from pathlib import Path
import streamlit as st

from config import FAQS_PATH, PEDIATRICS_PATH, PREMIUMS_PATH



def _esc(value) -> str:
    return html.escape(str(value or ""))


def _safe_url(url) -> str:
    raw = str(url or "").strip()
    if raw.startswith(("https://", "http://")):
        return html.escape(raw, quote=True)
    return "#"


@st.cache_data
def load_education_data():
    def load_json(p: Path):
        if p.exists():
            try:
                return json.loads(p.read_text(encoding="utf-8-sig"))
            except Exception:
                return []
        return []

    return (
        load_json(FAQS_PATH),
        load_json(PEDIATRICS_PATH),
        load_json(PREMIUMS_PATH),
    )


def render_education_page():
    st.markdown('<div class="eyebrow">PHARMACIST CLINICAL CARE & RAG GROUNDING</div>', unsafe_allow_html=True)
    st.title("藥師衛教與用藥安全專區")
    st.write("彙整臨床藥師常見諮詢、小兒退燒感冒劑量即時試算，以及特殊營養品使用禁忌。所有內容均錨定官方指引與法規文號。")
    st.info("⚠️ 衛教聲明：本專區內容僅供一般衛教參考，不能取代專業醫師、藥師之診斷或處方。若有急性症狀請儘速就醫。")

    faqs, peds, supps = load_education_data()
    tab_faq, tab_ped, tab_supp = st.tabs(["💡 常見用藥安全 50 問", "👶 小兒用藥劑量試算", "🛡️ 特殊營養與銀髮支持"])

    # ---------------- 頁籤一：常見用藥安全 50 問 ----------------
    with tab_faq:
        categories = ["全部分類"] + sorted(list(set(f.get("category", "其他") for f in faqs)))
        col_c, col_s = st.columns([1, 2])
        chosen_cat = col_c.selectbox("問答類別", categories, key="faq_cat")
        search_kw = col_s.text_input("搜尋用藥問題或關鍵字", placeholder="例如：葡萄柚、忘記吃藥、空腹...", key="faq_search")

        filtered = [
            f for f in faqs
            if (chosen_cat == "全部分類" or f.get("category") == chosen_cat)
            and (not search_kw or any(search_kw.lower() in str(f.get(k, "")).lower() for k in ["question", "answer", "keywords"]))
        ]

        st.caption(f"共找到 {len(filtered)} 筆常見問答（具備官方溯源依據）")
        for item in filtered:
            with st.expander(f"【{item.get('category', '一般')}】{item.get('question')}"):
                st.write(str(item.get("answer") or "").replace("~", "～"))
                if item.get("keywords"):
                    st.caption(f"關鍵字標籤：{', '.join(str(k) for k in item['keywords'])}")

                # RAG 資料溯源標籤
                link_html = (
                    f'<a href="{_safe_url(item.get("url"))}" target="_blank" rel="noopener noreferrer" '
                    f'style="flex:0 0 auto; white-space:nowrap; color:#1a73e8; text-decoration:none;">官方指引 ↗</a>'
                    if item.get("url")
                    else ""
                )
                
                st.markdown(
                    f"""
                    <div style="box-sizing:border-box; width:100%; margin-top:-6px; padding-top:14px; padding-bottom:8px;
                    border-top:1px dashed #e0e0e0; font-size:12px; color:#666; display:flex; flex-wrap:wrap;
                    justify-content:space-between; align-items:center; gap:6px 12px; overflow-wrap:anywhere;">
                        <span style="flex:1 1 260px; min-width:0;">📚 <strong>來源機構</strong>：{_esc(item.get('source', '官方衛教指引'))} ｜
                        <strong>依據文號</strong>：{_esc(item.get('reference_no', '臨床通則'))}</span>
                        {link_html}
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    # ---------------- 頁籤二：小兒用藥劑量試算機 ----------------
    with tab_ped:
        st.subheader("小兒感冒常用藥品即時試算")
        st.caption("體重是小兒給藥的第一依據；請輸入小朋友目前公斤數以取得單次建議 ml 數。所有劑量均參照食藥署核准仿單。")

        c1, c2 = st.columns([1, 2])
        weight = c1.number_input("請輸入兒童體重 (kg)", min_value=3.0, max_value=60.0, value=12.0, step=0.5)
        fever_type = c2.radio("若為退燒藥（如依普芬），請確認體溫狀態：", ["未滿 39℃ (低燒)", "達到或超過 39℃ (高燒)"], horizontal=True)

        st.divider()
        st.markdown(f"#### 體重 **{weight:.1f} kg** 之常用劑量換算清單：")

        for d in peds:
            factor = d.get("calc_factor", 0.25)
            if "Ibuprofen" in str(d.get("generic", "")) and "超過 39℃" in fever_type:
                dose_ml = round(weight * 0.5, 1)
            else:
                dose_ml = round(weight * factor, 1)

            with st.container(border=True):
                top_l, top_r = st.columns([2.5, 1])
                top_l.markdown(f"**{_esc(d.get('name'))}**（{_esc(d.get('generic'))} · {_esc(d.get('spec'))}）")
                top_r.markdown(
                    f"單次建議劑量：<span style='color:#b23b2a; font-size:18px; font-weight:bold;'>{dose_ml} ml</span>",
                    unsafe_allow_html=True,
                )
                st.write(f"• **使用頻率/上限**：{str(d.get('frequency') or '').replace('~', '～')}")
                st.markdown(
                    f"<span style='color:#a83232;'>⚠️ <strong>重要禁忌與警示</strong>：{_esc(d.get('warnings'))}</span>",
                    unsafe_allow_html=True,
                )

                # RAG 仿單文號與權威機構
                st.markdown(
                    f"""
                    <div style="box-sizing:border-box; width:100%; margin-top:-6px; padding-top:14px; padding-bottom:8px;
                    border-top:1px dashed #e0e0e0; font-size:12px; color:#666; display:flex; flex-wrap:wrap;
                    justify-content:space-between; align-items:center; gap:6px 12px; overflow-wrap:anywhere;">
                        <span style="flex:1 1 260px; min-width:0;">🏛️ <strong>核准單位</strong>：{_esc(d.get('source'))} ｜
                        <strong>許可證/指引</strong>：{_esc(d.get('reference_no'))}</span>
                        <a href="{_safe_url(d.get('url'))}" target="_blank" rel="noopener noreferrer"
                        style="flex:0 0 auto; white-space:nowrap; color:#1a73e8; text-decoration:none;">查詢仿單/指引 ↗</a>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )



    # ---------------- 頁籤三：特殊營養與銀髮支持 ----------------
    with tab_supp:
        st.subheader("高資費／銀髮族／特殊療程營養支持")
        st.caption("評估高單價保健品（如褐藻醣膠、速養遼、高純度 EPA）的使用族群與交互作用。")

        target_tags = ["全部族群", "放化療癌友", "銀髮關節/肌少", "心血管保護", "腸道修復"]
        chosen_tag = st.selectbox("依需求或族群篩選：", target_tags)

        supp_filtered = [
            s for s in supps
            if chosen_tag == "全部族群" or chosen_tag in s.get("tags", [])
        ]

        for s in supp_filtered:
            with st.container(border=True):
                st.markdown(f"### {_esc(s.get('name'))}")
                st.caption(f"主要成分：{s.get('ingredient')} ｜ 適用情境：{s.get('target')}")
                st.write(f"• **建議用法**：{str(s.get('usage') or '').replace('~', '～')}")
                st.markdown(
                    f"<span style='color:#b23b2a;'>⛔ <strong>禁忌族群與交互作用</strong>：{_esc(s.get('contraindications'))}</span>",
                    unsafe_allow_html=True,
                )
                st.info(f"💡 **藥師衛教觀點**：{str(s.get('pharmacist_note') or '').replace('~', '～')}")

                # RAG 文獻審查出處
                st.markdown(
                    f"""
                    <div style="box-sizing:border-box; width:100%; margin-top:-6px; padding-top:14px; padding-bottom:8px;
                    border-top:1px dashed #e0e0e0; font-size:12px; color:#666; display:flex; flex-wrap:wrap;
                    justify-content:space-between; align-items:center; gap:6px 12px; overflow-wrap:anywhere;">
                        <span style="flex:1 1 260px; min-width:0;">🔬 <strong>醫學指引出處</strong>：{_esc(s.get('source'))} ｜
                        <strong>實證研究</strong>：{_esc(s.get('reference_no'))}</span>
                        <a href="{_safe_url(s.get('url'))}" target="_blank" rel="noopener noreferrer"
                        style="flex:0 0 auto; white-space:nowrap; color:#1a73e8; text-decoration:none;">查閱醫學文獻 ↗</a>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
