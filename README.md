# NutriMatch 商品前端

這份專案包含 **商品首頁、商品列表、商品詳細頁**，以及可在所有商品頁使用的 **側邊欄聊天室**。
保留奶油白、深綠、藥劑師風格。所有功能都用 Python + Streamlit 製作。

## 第一次開啟（Windows）

需要 Python 3.10 或以上。

1. 把 ZIP 解壓縮，不要直接在壓縮檔內執行。
2. 用 VS Code 開啟解壓縮後的 `NutriMatch` 資料夾。
3. 選上方「終端機 → 新增終端機」。確認目前位置在有 `app.py` 的資料夾。
4. 依序輸入：

```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

瀏覽器會開啟 `http://localhost:8501`。終端機請保持開啟；按 `Ctrl+C` 才會停止。
若電腦使用 `py` 指令，將上面的 `python` 換成 `py`。
已安裝 Python 的 Windows 電腦也可雙擊 `start_windows.bat`。

## 已完成的操作

- 商品首頁：主視覺、分類入口、商品精選、三段服務介紹。
- 商品列表：商品卡片、成分／商品名稱搜尋、分類與品牌篩選、價格／名稱排序。
- 商品詳細頁：圖片、價格、規格，與商品介紹／成分／食用方式／注意事項分頁。
- 同分類商品，以及返回列表。
- 商品網址包含識別碼，例如 `?page=detail&product=fish-oil`，重新整理仍會停在該商品。
- 找不到商品、沒有搜尋結果、缺少圖片與商品資料錯誤都有對應提示。

## 檔案各自做什麼

| 檔案 | 用途 |
| --- | --- |
| `app.py` | 三個頁面的畫面與按鈕 |
| `catalog.py` | 讀取、整理、篩選商品資料；未來的資料串接位置 |
| `style.css` | 網站顏色與版型 |
| `data/products.json` | 商品資料 |
| `images/` | 隨附示意圖，可替換成自己的照片 |
| `.streamlit/config.toml` | Streamlit 原生元件的配色 |
