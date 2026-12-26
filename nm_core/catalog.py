import json
from pathlib import Path


def text(value):
    return "" if value is None else str(value).strip()


def normalize(record, index):
    def get(*names, default=""):
        for name in names:
            if name in record and record[name] is not None:
                return record[name]
        return default

    def to_list(value):
        if isinstance(value, list):
            return [text(x) for x in value if text(x)]
        cleaned = text(value)
        return [cleaned] if cleaned else []

    raw_id = get("_id", "id", "product_id", "code", default=f"product-{index}")
    if isinstance(raw_id, dict):
        raw_id = raw_id.get("$oid", f"product-{index}")

    raw_safety = get("safety_guardrails", default={})
    if not isinstance(raw_safety, dict):
        raw_safety = {}

    safety_guardrails = {
        "pregnancy_safe": text(raw_safety.get("pregnancy_safe")),
        "breastfeeding_safe": text(raw_safety.get("breastfeeding_safe")),
        "anticoagulant_warning": bool(raw_safety.get("anticoagulant_warning", False)),
        "hypoglycemic_warning": bool(raw_safety.get("hypoglycemic_warning", False)),
        "antibiotic_interval": bool(raw_safety.get("antibiotic_interval", False)),
        "kidney_caution": bool(raw_safety.get("kidney_caution", False)),
        "allergens": to_list(raw_safety.get("allergens", [])),
    }

    return {
        # 後端識別用（UI 渲染時不要顯示）
        "id": text(raw_id),
        # 指定顯示欄位
        "brand": text(get("brand", "品牌", default="其他品牌")),
        "name": text(get("name", "product_name", "商品名稱", default="未命名商品")),
        "category": text(get("category", "分類", default="其他分類")),
        "description": text(get("description", "商品介紹")),
        "ingredients": to_list(get("ingredients", "成分", "主要成分", default=[])),
        "usage": text(get("usage", "ritual", "食用方式")),
        "recommended_time": text(get("recommended_time")),
        "recommended": text(get("recommended")),
        "image_url": text(get("image_url", "image", "圖片連結")),
        "safety_guardrails": safety_guardrails,
        "precautions": to_list(get("precautions", "warnings", "注意事項", default=[])),
        "consumption_timing": to_list(get("consumption_timing", default=[])),
        "dosage_form": text(get("dosage_form")),
    }


def load_products(path):
    p = Path(path)
    data = json.loads(p.read_text(encoding="utf-8-sig"))
    if isinstance(data, dict):
        data = data.get("products", data.get("data"))
    if not isinstance(data, list):
        raise ValueError("JSON 必須是商品陣列，或包含 products 陣列的物件。")
    if not all(isinstance(item, dict) for item in data):
        raise ValueError("每項商品必須是 JSON 物件。")

    products = [normalize(item, i) for i, item in enumerate(data)]
    seen = set()
    duplicates = []
    for item in products:
        pid = item["id"]
        if pid in seen:
            duplicates.append(pid)
        seen.add(pid)
    if duplicates:
        raise ValueError(f"商品 id 重複：{', '.join(sorted(set(duplicates)))}")
    return products


def filter_products(products, query="", category="全部分類", brand="全部品牌", order="預設順序"):
    terms = query.casefold().split()
    items = [p for p in products
             if (category == "全部分類" or p["category"] == category)
             and (brand == "全部品牌" or p["brand"] == brand)
             and all(term in " ".join([p["name"], p["brand"], p["category"], *p["ingredients"]]).casefold() for term in terms)]
    if order == "商品名稱":
        items.sort(key=lambda p: p["name"])
    return items