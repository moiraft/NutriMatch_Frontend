import json
from pathlib import Path
import requests
from config import FAQS_PATH, PEDIATRICS_PATH, PREMIUMS_PATH, NUTRI_CHAT_ENDPOINT

FALLBACK_ERROR_CODES = {"TIMEOUT", "NETWORK_ERROR", "HTTP_ERROR"}

class ChatError(Exception):
    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        code: str = "CHAT_ERROR",
        retryable: bool = False,
        detail: str | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code
        self.retryable = retryable
        self.detail = detail

    def to_user_message(self) -> str:
        prefix = "⚠️ 服務暫時無法回應" if self.retryable else "❌ 請求無法完成"
        suffix = f"（HTTP {self.status_code}）" if self.status_code else ""
        return f"{prefix}{suffix}：{self.message}"


def settings() -> str:
    return NUTRI_CHAT_ENDPOINT

def load_json_safe(path: Path):
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if isinstance(data, list):
            return data
        for k in ["drugs", "faqs", "supplements", "items", "data"]:
            if isinstance(data, dict) and isinstance(data.get(k), list):
                return data[k]
        return [data]
    except Exception:
        return []


# 預加載三大核心衛教庫
FAQS = load_json_safe(FAQS_PATH)
PEDIATRICS = load_json_safe(PEDIATRICS_PATH)
PREMIUMS = load_json_safe(PREMIUMS_PATH)


def text_similarity(q: str, target: str) -> float:
    """計算中文連續 2 字元組（Bi-gram）重疊相似度"""
    if not q or not target:
        return 0.0
    q_bi = {q[i : i + 2] for i in range(len(q) - 1)}
    t_bi = {target[i : i + 2] for i in range(len(target) - 1)}
    if not q_bi or not t_bi:
        return 1.0 if q in target or target in q else 0.0
    intersection = q_bi & t_bi
    return len(intersection) / len(q_bi)


def _flatten_text(val) -> str:
    if isinstance(val, list):
        return " ".join(str(x) for x in val if x)
    return str(val) if val is not None else ""


def _extract_doc_fields(item: dict) -> dict:
    doc_id = _flatten_text(item.get("id") or "ITEM")
    title = _flatten_text(item.get("name") or item.get("question") or "")

    cats = [
        _flatten_text(item.get("category")),
        _flatten_text(item.get("spec")),
        _flatten_text(item.get("target")),
        _flatten_text(item.get("tags")),
        _flatten_text(item.get("keywords")),
    ]
    category_text = " ".join(c for c in cats if c)

    detail_parts = []
    if item.get("generic"):
        detail_parts.append(f"成分：{item['generic']}")
    if item.get("ingredient"):
        detail_parts.append(f"主成分：{item['ingredient']}")
    if item.get("calc_factor") is not None:
        detail_parts.append(f"體重換算係數：{item['calc_factor']} ml/kg")
    if item.get("frequency"):
        detail_parts.append(f"頻率：{item['frequency']}")
    if item.get("usage"):
        detail_parts.append(f"用法：{item['usage']}")
    if item.get("answer"):
        detail_parts.append(str(item["answer"]))
    if item.get("pharmacist_note"):
        detail_parts.append(f"藥師叮嚀：{item['pharmacist_note']}")

    warning_text = _flatten_text(item.get("warnings") or item.get("contraindications") or "")
    body_text = " ".join(detail_parts + ([warning_text] if warning_text else []))

    return {
        "id": doc_id,
        "title": title,
        "category": _flatten_text(item.get("category") or item.get("spec") or ""),
        "category_text": category_text,
        "body": body_text,
        "warning": warning_text,
        "source": _flatten_text(item.get("source") or ""),
        "reference_no": _flatten_text(item.get("reference_no") or ""),
        "url": _flatten_text(item.get("url") or "https://www.fda.gov.tw"),
    }


def search_knowledge_base(
    query: str,
    items: list[dict],
    keywords: list[str] | None = None,
    top_k: int = 2,
    min_score: float = 0.15,
):
    q_low = query.lower()
    results = []

    for item in items:
        if not isinstance(item, dict):
            continue
        doc = _extract_doc_fields(item)
        haystack_low = f"{doc['title']} {doc['category_text']} {doc['body']}".lower()

        score = (
            text_similarity(query, doc["title"]) * 0.55
            + text_similarity(query, doc["category_text"]) * 0.25
            + text_similarity(query, doc["body"]) * 0.20
        )

        if keywords:
            hits = sum(1 for kw in keywords if kw.lower() in q_low and kw.lower() in haystack_low)
            score += min(0.45, hits * 0.15)

        if score >= min_score:
            results.append((score, doc))

    results.sort(key=lambda x: x[0], reverse=True)
    return results[:top_k]



def _normalize_reply(
    data: dict,
    fallback_history: list,
    *,
    mode: str,
    fallback_error: ChatError | None = None,
) -> dict:
    history = data.get("chat_history")
    return {
        "status": data.get("status", "success"),
        "answer": str(data.get("answer") or ""),
        "recommend_products":  data.get("recommend_products") if isinstance(data.get("recommend_products"), list) else [],
        "chat_history": history if isinstance(history, list) else fallback_history,
        "sources": data.get("sources") if isinstance(data.get("sources"), list) else [],
        "chunks": data.get("chunks") if isinstance(data.get("chunks"), list) else [],
        "mode": mode,
        "fallback_error": fallback_error,
    }


def get_remote_reply(url: str, msg: str, history: list) -> dict:
    """呼叫遠端後端 RAG API，並將例外統一轉為 ChatError。"""
    payload = {
        "message": msg,
        "chat_history": history,
    }
    try:
        resp = requests.post(url, json=payload, timeout=90)
    except requests.exceptions.Timeout as e:
        raise ChatError(
            "後端回應逾時，請稍後再試\n若第一次執行請稍後再試，機器正在喚醒",
            code="TIMEOUT",
            retryable=True,
            detail=str(e),
        ) from e
    except requests.exceptions.RequestException as e:
        raise ChatError(
            "無法連線至後端服務，請檢查網路或服務狀態",
            code="NETWORK_ERROR",
            retryable=True,
            detail=str(e),
        ) from e

    if resp.status_code != 200:
        retryable = resp.status_code in {408, 429, 500, 502, 503, 504}
        raise ChatError(
            "後端服務回傳異常狀態",
            status_code=resp.status_code,
            code="HTTP_ERROR",
            retryable=retryable,
            detail=resp.text[:500],
        )

    try:
        data = resp.json()
    except ValueError as e:
        raise ChatError(
            "後端回應格式不是有效的 JSON",
            status_code=resp.status_code,
            code="INVALID_JSON",
            retryable=False,
            detail=resp.text[:500],
        ) from e

    if not isinstance(data, dict):
        raise ChatError(
            "後端回應結構不符預期",
            status_code=resp.status_code,
            code="INVALID_PAYLOAD",
            retryable=False,
        )

    if data.get("status") not in (None, "success"):
        raise ChatError(
            str(data.get("message") or data.get("error") or "後端處理失敗"),
            status_code=resp.status_code,
            code="API_STATUS_ERROR",
            retryable=False,
            detail=str(data)[:500],
        )

    return _normalize_reply(data, history, mode="remote", fallback_error=None)


def get_local_rag_reply(
    msg: str,
    history: list,
    products: list[dict],
    *,
    mode: str = "local",
    fallback_error: ChatError | None = None,
) -> dict:
    """使用本地 JSON 知識庫進行檢索與組裝回覆。"""
    q = (msg or "").strip()
    norm_q = q.replace("甚麼", "什麼").replace("？", "").replace("?", "").strip()
    products = products or []

    # ---------------- 🎯 模組 1：小兒用藥動態檢索 ----------------
    pedi_keywords = [
        "嬰幼兒", "幼兒", "小兒", "兒童", "小孩", "發燒",
        "退燒", "退熱", "安佳熱", "依普芬", "小兒感冒", "劑量",
    ]
    if any(k in norm_q for k in pedi_keywords):
        hits = search_knowledge_base(norm_q, PEDIATRICS, keywords=pedi_keywords, top_k=2)
        if hits:
            lines = ["檢索到 **小兒臨床用藥資料庫（pediatric_drugs.json）** 相關條目：\n"]
            chunks = []
            for idx, (score, doc) in enumerate(hits, start=1):
                badge = f"【{doc['category']}】" if doc["category"] else ""
                lines.append(f"{idx}. **{badge}{doc['title'] or doc['id']}**：{doc['body']}")
                chunks.append({
                    "chunk_id": doc["id"],
                    "document": "pediatric_drugs.json",
                    "snippet": doc["body"][:140],
                    "score": round(min(0.99, max(0.5, score)), 2),
                })
            lines.append("\n🚨 **就醫警訊**：未滿 3 個月嬰兒發燒、體溫超過 39°C 伴隨抽搐、呼吸急促或活動力顯著低下，請立即送小兒急診！")
            return _normalize_reply(
                {
                    "answer": "\n".join(lines),
                    "recommend_products": [],
                    "sources": [{"title": "台灣兒科醫學會：兒童發燒處置與退燒藥使用臨床建議", "url": "https://www.pediatr.org.tw"}],
                    "chunks": chunks,
                },
                history,
                mode=mode,
                fallback_error=fallback_error,
            )
        return _normalize_reply(
            {
                "answer": "未在本地小兒用藥庫命中精準條目；未滿 3 個月嬰兒發燒或伴隨抽搐、嗜睡、呼吸急促請立即就醫。",
                "recommend_products": [],
                "sources": [{"title": "台灣兒科醫學會", "url": "https://www.pediatr.org.tw"}],
                "chunks": [],
            },
            history,
            mode=mode,
            fallback_error=fallback_error,
        )

    # ---------------- 🎯 模組 2：特殊營養動態檢索 ----------------
    prem_keywords = [
        "胃不好", "胃炎", "胃潰瘍", "消化道", "黏膜",
        "速養遼", "麩醯胺酸", "長輩胃口", "食慾", "長輩胃", "褐藻",
    ]
    if any(k in norm_q for k in prem_keywords):
        hits = search_knowledge_base(norm_q, PREMIUMS, keywords=prem_keywords, top_k=2)
        match_pids = [
            str(p["id"])
            for p in products
            if p.get("id") is not None
            and any(
                k in (f"{p.get('name', '')} {p.get('summary') or p.get('description') or ''}")
                for k in ["益生菌", "酵母", "B群", "粉包"]
            )
        ]
        if hits:
            lines = ["檢索到 **特殊營養支持資料庫（premium_supplements.json）** 相關條目：\n"]
            chunks = []
            for idx, (score, doc) in enumerate(hits, start=1):
                badge = f"【{doc['category']}】" if doc["category"] else ""
                lines.append(f"{idx}. **{badge}{doc['title'] or doc['id']}**：{doc['body']}")
                chunks.append({
                    "chunk_id": doc["id"],
                    "document": "premium_supplements.json",
                    "snippet": doc["body"][:140],
                    "score": round(min(0.99, max(0.5, score)), 2),
                })
            lines.append("\n⚠️ *用藥安全注意：若正在服用制酸劑或抗生素，建議間隔 2 小時以上；若有劇烈胃痛或黑便請儘速就醫。*")
            return _normalize_reply(
                {
                    "answer": "\n".join(lines),
                    "recommend_products": match_pids[:2],
                    "sources": [{"title": "國民健康署：長者消化機能維護與特殊營養補充手冊", "url": "https://www.hpa.gov.tw"}],
                    "chunks": chunks,
                },
                history,
                mode=mode,
                fallback_error=fallback_error,
            )
        return _normalize_reply(
            {
                "answer": "未在本地特殊營養庫命中精準條目；若有制酸劑、抗凝血劑或慢性病用藥，建議先與藥師或醫師確認。",
                "recommend_products": match_pids[:2],
                "sources": [{"title": "國民健康署", "url": "https://www.hpa.gov.tw"}],
                "chunks": [],
            },
            history,
            mode=mode,
            fallback_error=fallback_error,
        )

    # ---------------- 🎯 模組 3：用藥安全問答 ----------------
    DOMAIN_BOOST_RULES = [
        (["止痛藥", "止痛", "普拿疼", "安眠藥"], 0.5),
        (["酒", "喝酒", "酒精"], 0.4),
        (["氣喘", "吸入劑"], 0.6),
        (["糖尿病", "血糖"], 0.6),
    ]

    best_faq = None
    best_score = -1.0
    q_clean = norm_q.replace("怎麼吃", "").replace("要怎麼吃", "").replace("如何吃", "").strip()

    for f_item in FAQS:
        if not isinstance(f_item, dict):
            continue

        f_id = str(f_item.get("id") or "MATCH")
        f_q = str(f_item.get("question") or f_item.get("q") or f_item.get("title") or "")
        f_a = str(f_item.get("answer") or f_item.get("a") or f_item.get("content") or "")
        cat = str(f_item.get("category") or f_item.get("type") or "")
        raw_kws = f_item.get("keywords") or []
        f_kws = [str(k).strip() for k in raw_kws if k] if isinstance(raw_kws, list) else []

        f_source = str(f_item.get("source") or "衛生福利部食品藥物管理署 (TFDA)")
        f_ref = str(f_item.get("reference_no") or "").strip()
        f_url = str(f_item.get("url") or "https://www.fda.gov.tw")

        score = 0.0
        if len(q_clean) >= 2 and q_clean in f_q:
            score += 0.6

        kw_hits = sum(1 for kw in f_kws if kw and kw.lower() in norm_q.lower())
        if kw_hits:
            score += min(0.75, kw_hits * 0.25)

        faq_head_text = f_q + " " + " ".join(f_kws)
        for terms, boost in DOMAIN_BOOST_RULES:
            if any(t in norm_q for t in terms) and any(t in faq_head_text for t in terms):
                score += boost

        sim_q = text_similarity(norm_q, f_q)
        sim_a = text_similarity(norm_q, f_a)
        sim_kw = text_similarity(norm_q, " ".join(f_kws) + " " + cat)
        score += sim_q * 0.6 + sim_a * 0.25 + sim_kw * 0.15

        if score > best_score:
            best_score = score
            best_faq = {
                "id": f_id,
                "question": f_q,
                "answer": f_a,
                "category": cat,
                "source": f_source,
                "reference_no": f_ref,
                "url": f_url,
            }

    if best_faq and best_score >= 0.35:
        cat_badge = f"【{best_faq['category']}】" if best_faq["category"] else ""
        ref_suffix = f"（{best_faq['reference_no']}）" if best_faq["reference_no"] else ""
        source_title = f"{best_faq['source']}{ref_suffix}"
        return _normalize_reply(
            {
                "answer": (
                    f"檢索到 **藥師用藥安全指引庫（faq_general.json）** 衛教解答：\n\n"
                    f"**相關臨床主題：{cat_badge}{best_faq['question']}**\n\n"
                    f"{best_faq['answer']}\n\n"
                    f"📄 *資料來源：{source_title}*\n"
                    f"⚠️ *臨床提醒：用藥請務必遵照醫囑或藥師指示，若有任何不適或急性症狀請儘速就醫。*"
                ),
                "recommend_products": [],
                "sources": [{"title": source_title, "url": best_faq["url"]}],
                "chunks": [
                    {
                        "chunk_id": f"FAQ-{best_faq['id']}",
                        "document": "faq_general.json",
                        "snippet": f"{cat_badge}{best_faq['question']} 臨床解答：{best_faq['answer'][:120]}...",
                        "score": round(min(0.99, best_score), 2),
                    }
                ],
            },
            history,
            mode=mode,
            fallback_error=fallback_error,
        )

    # ---------------- 🎯 模組 4：商品目錄比對 ----------------
    matched_products = [
        p
        for p in products
        if p.get("id") is not None
        and any(
            k
            in (
                f"{p.get('name', '')} {p.get('summary') or p.get('description') or ''} "
                f"{' '.join(p.get('ingredients') or [])}"
            ).lower()
            for k in norm_q.lower().split()
            if len(k) >= 2
        )
    ]
    if matched_products:
      top_products = matched_products[:3]
      prod_ids = [str(p["id"]) for p in top_products]
      prod_names = [
          str(p.get("name") or f"商品 {p['id']}") for p in top_products
      ]

      return _normalize_reply(
          {
              "answer": (
                  "已為您在營養選品目錄中檢索到匹配選品：\n"
                  + "\n\n".join(f"• {name}" for name in prod_names)
                  + "\n\n您可以點擊下方卡片查看詳細規格與成分。"
              ),
              "recommend_products": prod_ids,  # 維持給前端用的 ID
              "sources": [{
                  "title": "NutriMatch 選品臨床資料庫",
                  "url": "https://www.fda.gov.tw",
              }],
              "chunks": [{
                  "chunk_id": "PROD-DIR-01",
                  "document": "products.json",
                  "snippet": f"命中選品: {', '.join(prod_names)}",  # 這裡改成顯示名稱
                  "score": 0.90,
              }],
          },
          history,
          mode=mode,
          fallback_error=fallback_error,
      )

    # ---------------- 預設通用引導 ----------------
    return _normalize_reply(
        {
            "answer": (
                "您好！我是 NutriMatch AI 藥師助理。\n\n"
                "本地四大臨床資料庫已全面連動，您可以隨時詢問：\n\n"
                "• **交互作用與飲食禁忌**（如：止痛藥配酒、降血壓藥吃柚子、四環黴素配牛奶）\n\n"
                "• **慢性病與用藥安全**（如：氣喘吸入劑漱口、糖尿病漏餐吃藥、心絞痛舌下片）\n\n"
                "• **特殊營養品調理**（如：速養遼修護胃黏膜、褐藻醣膠、長輩胃口改善）\n\n"
                "• **小兒退燒感冒**（如：安佳熱體重劑量計算、退燒藥水安全）\n\n"
                "• **關鍵字查詢商品**（如：魚油、B 群、葉黃素、益生菌）\n\n"
                "請直接輸入您的問題，我會為您即時比對檢索！"
            ),
            "recommend_products": [],
            "sources": [{"title": "NutriMatch 臨床知識庫", "url": "https://www.fda.gov.tw"}],
            "chunks": [
                {
                    "chunk_id": "SYS-INDEX-ALL",
                    "document": "faq_general / pediatric_drugs / premium_supplements",
                    "snippet": "本地臨床知識庫全庫上線支援。",
                    "score": 0.88,
                }
            ],
        },
        history,
        mode=mode,
        fallback_error=fallback_error,
    )


def get_reply(msg, history, products):
    """前端統一入口：遠端優先；符合可重試或指定錯誤碼時自動降級到本地 RAG。"""
    url = settings()
    if not url:
        return get_local_rag_reply(msg, history, products, mode="local", fallback_error=None)

    try:
        return get_remote_reply(url, msg, history)
    except ChatError as err:
        should_fallback = bool(err.retryable) or (err.code in FALLBACK_ERROR_CODES)
        if not should_fallback:
            raise
        return get_local_rag_reply(
            msg,
            history,
            products,
            mode="local_fallback",
            fallback_error=err,
        )
