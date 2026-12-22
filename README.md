# mingli

Astro 靜態網站。推到 `main` 後，GitHub Actions 會自動檢查、建置並部署到 GitHub Pages。

## 開發

需要 Node 22 以上。

```bash
npm install
npm run dev
```

## 修改內容

文字內容都在 `src/data/`，不用動程式：

| 檔案 | 內容 |
| --- | --- |
| `site.json` | 名稱、標語、時間、聯絡方式、頁尾資訊 |
| `services.json` | 各項目的說明與價格 |
| `faq.json` | 常見問題 |

- 聯絡方式填空字串（`""`）就不會顯示
- 只要寫繁體，簡體在建置時自動轉出（`scripts/zh-hans.mjs`）

## 部署

repo 的 **Settings → Pages** 來源選 **GitHub Actions**，之後每次推到 `main` 就會更新。改用自己的網域時，在 `.github/workflows/deploy.yml` 把 `SITE_URL` 改成網域、`BASE_PATH` 改成 `/`。

## 自動檢查

任何一步失敗就不會部署，線上維持上一版：

1. `npm audit`：套件漏洞
2. `npm run check`：型別檢查
3. `npm run build`：建置 → 繁簡轉換 → 加上內容安全政策（`scripts/csp.mjs`）→ 檢查連結與設定（`scripts/verify.mjs`）

在舊的執行紀錄按「重新執行」只會檢查、不會部署；要重新部署請對 `main` 按「Run workflow」。

> 寫新元件時不要用 `style="..."` 或 `onclick="..."`，內容安全政策會擋，建置也會失敗。

## 圖像素材

圖是用 `scripts/` 裡的 Python 腳本畫的（需要 numpy、scipy、Pillow），不在建置流程裡，要改圖時才手動執行：

- `paint-landscape.py`、`paint-clouds.py` → `bake-landscape.py`：首頁背景與動畫，輸出到 `src/assets/landscape/`
- `paint-footer.py`：頁尾的圖，輸出到 `src/assets/footer/`
- `make-og.py`：分享預覽圖 `public/og.jpg`（另外需要 Playwright）
