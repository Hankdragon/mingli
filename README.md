# 命理諮詢｜命理服務網站

八字論命、文王卦、易經解卦、風水地理的服務宣傳網站。Astro 靜態網站，推上 GitHub 後由 GitHub Actions 自動部署到 GitHub Pages。

## 要改內容，只需要改這三個檔案

| 檔案 | 內容 |
| --- | --- |
| `src/data/site.json` | 網站名稱、印章字、標語、服務時間、地點、**聯絡方式**、頁尾的網站製作者（`credit`） |
| `src/data/services.json` | 四項服務的說明、適合對象、準備資料、形式、時間、**價格** |
| `src/data/faq.json` | 常見問題 |

聯絡方式留空字串（`""`）就不會顯示。`booking.primary` 決定主要預約按鈕用哪一種（`line`、`phone`、`mail`）。

分享到 LINE／Facebook 時的預覽圖是 `public/og.jpg`，由 `python3 scripts/make-og.py` 產生（用首頁的水墨湖景、標誌和文字排好再截圖）；改了名稱、服務或山水畫時重新執行一次。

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
- 首頁山水動畫：底圖是 `scripts/paint-landscape.py` 畫的墨色遮罩（`src/assets/landscape/`），竹林、老樹、水榭、小船、飛鳥、落葉在 `src/components/Landscape.astro`。要改山形或霧時改 Python 檔再執行 `python3 scripts/paint-landscape.py`（需要 numpy、scipy、Pillow），不在建置流程裡
- 頁尾的水墨遠山和分隔橫筆：`python3 scripts/paint-footer.py` 畫的（淺色、深色各一張，在 `src/assets/footer/`），用在 `src/components/Footer.astro`；改山形時改 Python 檔再執行一次，不在建置流程裡
- 繁體／簡體：同一個網址，按「简」就地切換並記住選擇。只要維護繁體內容，建置時 `scripts/zh-hans.mjs` 會自動產生對照表（OpenCC 轉換，含詞彙轉換）
- 動態效果：首頁文字依序淡入、羅盤緩慢轉動、捲動時內容浮現（標記 `data-reveal`）、滑鼠互動；手機開「減少動態效果」時全部關閉
- 字體大小：右上角「字」按鈕，標準 → 大（112.5%）→ 特大（125%），會記住選擇；頁首固定大小不跟著放大
- 淺色／深色／跟隨系統三種外觀，手機版底部有固定的預約按鈕
- SEO：sitemap、robots.txt、Open Graph、結構化資料（ProfessionalService、FAQPage、BreadcrumbList）

## 資安與穩定

每次推上 `main`，GitHub Actions 會依序執行，任何一步失敗就**不會部署**，線上網站維持上一版：

1. `npm audit`：檢查套件有沒有已知的高風險漏洞
2. `npm run check`：TypeScript 嚴格模式型別檢查
3. `npm run build`：
   - `astro build` 產生網站
   - `scripts/zh-hans.mjs` 加入繁簡切換
   - `scripts/csp.mjs` 為每頁加上內容安全政策（CSP）：只允許本站的檔案與目前這幾段內嵌程式執行，被插入的惡意程式會被瀏覽器拒絕
   - `scripts/verify.mjs` 檢查站內連結、錨點、SEO 標籤、假資料、外部連結的 `noopener`、設定檔格式

其他設定：

- 在舊的執行紀錄按「重新執行」只會做檢查、不會部署，避免舊網站蓋掉新網站；要重新部署請在 Actions 頁面對 main 按「Run workflow」
- Actions 預設沒有任何權限，建置只能讀、部署只能寫 Pages；PR 只檢查不部署
- `.github/dependabot.yml` 每週檢查套件與 Actions 更新，自動開 PR
- `.nvmrc` 鎖定 Node 22

注意：寫新元件時不要用 `style="..."` 或 `onclick="..."`，CSP 會擋掉，`csp.mjs` 也會直接讓建置失敗。
