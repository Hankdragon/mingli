# 命理諮詢｜命理服務網站

八字論命、文王卦、易經解卦、風水地理的服務宣傳網站。Astro 靜態網站，推上 GitHub 後由 GitHub Actions 自動部署到 GitHub Pages。

## 要改內容，只需要改這三個檔案

| 檔案 | 內容 |
| --- | --- |
| `src/data/site.json` | 網站名稱、印章字、標語、服務時間、地點、**聯絡方式**、頁尾的網站製作者（`credit`） |
| `src/data/services.json` | 四項服務的說明、適合對象、準備資料、形式、時間、**價格** |
| `src/data/faq.json` | 常見問題 |

聯絡方式留空字串（`""`）就不會顯示。`booking.primary` 決定主要預約按鈕用哪一種（`line`、`phone`、`mail`）。

分享到 LINE／Facebook 時的預覽圖是 `public/og.png`，改了名稱記得換一張。

## 本機預覽

```bash
npm install
npm run dev
```

## 部署到 GitHub Pages

1. 在 GitHub 建立一個新的 repo，把這個資料夾推上去（`main` 分支）。
2. 到 repo 的 **Settings → Pages**，Source 選 **GitHub Actions**。
3. 之後每次推到 `main`，網站會自動更新，網址是 `https://<帳號>.github.io/<repo 名稱>/`。

改用自己的網域時，在 `.github/workflows/deploy.yml` 把 `SITE_URL` 改成你的網域、`BASE_PATH` 改成 `/`。

## 網站結構

- `/` 首頁：羅盤主視覺、服務項目、預約流程、常見問題、聯絡方式
- `/services/bazi/`、`/services/liuyao/`、`/services/yijing/`、`/services/fengshui/` 各服務介紹
- `/contact/` 預約與聯絡
- 繁體／簡體：同一個網址，按「简」就地切換並記住選擇。只要維護繁體內容，建置時 `scripts/zh-hans.mjs` 會自動產生對照表（OpenCC 轉換，含詞彙轉換）
- 淺色／深色／跟隨系統三種外觀，手機版底部有固定的預約按鈕
- SEO：sitemap、robots.txt、Open Graph、結構化資料（ProfessionalService、FAQPage、BreadcrumbList）
