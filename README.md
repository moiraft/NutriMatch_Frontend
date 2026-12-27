# NutriMatch｜保健食品 x LLM x RAG

這是一個結合 **保健食品選品** 與 **AI 藥師問答** 的網站專題，以 Python + Streamlit 打造，並串接後端 RAG 與本地四大臨床資料庫（用藥安全、小兒退燒、特殊營養、商品目錄）。

主要包含 **選品目錄、商品詳情頁、藥師衛教專區、AI 小助理** 四個部分；使用者除了可以搜尋與篩選商品、檢視用藥與族群安全提示，也能從商品詳情頁直接帶入特定商品向 AI 小助理提問，並支援多項商品勾選比較與臨床依據檢索。


```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

## 檔案介紹

| 層級 / 路徑 | 模組角色 | 說明 |
| :--- | :--- | :--- |
| `app.py` | 主控調度台 | 頁面初始化、載入樣式與商品資料、頂部導覽列、分頁路由與頁尾 |
| `style.css` | 樣式表 | 網站外部 CSS 樣式設定 |
| `config.py` | 路徑設定 | 統一管理 `BASE`、`style.css` 與 `data/products.json` 路徑 |
| `image` | 圖片資源 | 存放本地圖片素材 |
| `data/products.json` | 資料檔 | 營養選品目錄（B群、魚油等規格與成分） |
| `data/faq_general.json` | 資料檔 | 臨床用藥安全 50 問（交互作用、服藥時機、慢性病） |
| `data/pediatric_drugs.json` | 資料檔 | 小兒退燒感冒用藥（安佳熱、依普芬、體重劑量計算） |
| `data/premium_supplements.json` | 資料檔 | 特殊營養支持（速養遼/麩醯胺酸修護黏膜、褐抑定） |
| `nm_core/catalog.py` | 商品資料層 | 讀取並標準化商品 JSON（統一欄位、整理安全警示、檢查重複 ID），提供關鍵字搜尋、分類/品牌篩選與排序 |
| `nm_core/chat_service.py` | AI 助理大腦 | 串接後端與本地全文智慧檢索，負責比對提問、檢索資料庫、生成專業回答 |
| `nm_core/state.py` | 導覽與狀態管理 | 分頁切換、聊天紀錄與勾選商品狀態維護、送出提問並串接後端回覆 |
| `nm_ui/helpers.py` | 通用工具 | HTML 文字跳脫與切換分頁時自動捲動至頂端 |
| `nm_ui/components.py` | 共用 UI 元件 | 商品圖片顯示（支援外部網址與本地 SVG）與商品卡片排版 |
| `nm_views/catalog_page.py` | 選品目錄頁面 | 商品搜尋、分類與品牌篩選、排序與卡片列表 |
| `nm_views/detail_page.py` | 商品詳情頁面 | 成分、食用方式、用藥與懷孕/哺乳安全提示、過敏原標示與同分類推薦 |
| `nm_views/chat_page.py` | AI 小助理頁面 | 固定高度對話區、臨床依據切塊展開、分頁勾選協同詢問商品與輸入框 |
| `nm_views/education_page.py` | 衛教專區頁面 | 「藥師衛教與用藥安全」的 UI 排版與試算功能 |

