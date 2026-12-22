<p align="center">
  <img src="public/og.jpg" alt="易善堂易經堪輿命理：八字論命、文王卦占卜、易經解卦、風水地理、命名擇日" width="720">
</p>

# 易善堂易經堪輿命理｜官方網站

易老師的命理諮詢網站。服務有**八字論命、文王卦占卜、易經解卦、風水地理、命名擇日**，台灣與中國都可以線上諮詢，風水可到全台現場勘察。

**網站：<https://hankdragon.github.io/mingli/>**

這裡放的是網站的原始碼。要預約諮詢，請到網站的〈[預約與聯絡](https://hankdragon.github.io/mingli/contact/)〉頁，用 LINE 或微信聯絡易老師。

## 畫面

![電腦版首頁：水墨山水開場，中間是「易善堂　易經堪輿命理」和預約按鈕](.github/screenshots/desktop.jpg)

| 手機版首頁 | 服務介紹（八字論命） | 深色模式 |
| :---: | :---: | :---: |
| ![手機版首頁](.github/screenshots/mobile-home.jpg) | ![八字論命服務介紹頁](.github/screenshots/mobile-service.jpg) | ![深色模式的首頁](.github/screenshots/mobile-dark.jpg) |

## 網站有哪些頁面

| 頁面 | 網址 | 內容 |
| --- | --- | --- |
| 首頁 | [`/`](https://hankdragon.github.io/mingli/) | 水墨山水開場、服務項目、預約流程、常見問題、聯絡方式 |
| 服務介紹 | [`/services/bazi/`](https://hankdragon.github.io/mingli/services/bazi/) 等五頁 | 每項服務適合什麼情況、會看哪些內容、要準備什麼、形式、時間與費用 |
| 預約與聯絡 | [`/contact/`](https://hankdragon.github.io/mingli/contact/) | LINE、微信 QR Code，電話、Email，服務時間 |
| 隱私權與個資告知 | [`/privacy/`](https://hankdragon.github.io/mingli/privacy/) | 蒐集哪些資料、怎麼使用與保存、可以行使的權利 |

五項服務的網址：`/services/bazi/`（八字論命）、`/services/liuyao/`（文王卦占卜）、`/services/yijing/`（易經解卦）、`/services/fengshui/`（風水地理）、`/services/naming/`（命名擇日）。

## 使用起來

- **繁體／簡體**：右上角按「简」就地切換，同一個網址，會記住選擇
- **淺色／深色／跟隨系統**三種外觀
- **字體大小**：按「字」可以放大到 112.5% 或 125%，方便長輩閱讀
- **手機版**：頂部有選單，底部固定「LINE 預約」和撥號按鈕
- 手機或電腦開了「減少動態效果」，山水動畫會停下來
- 沒有廣告，也沒有任何追蹤碼或第三方程式

---

## 給維護網站的人

### 改文字內容

大部分內容都在這三個檔案，不用動程式：

| 檔案 | 內容 |
| --- | --- |
| [`src/data/site.json`](src/data/site.json) | 名稱、標語、服務時間、服務方式、**聯絡方式**、隱私權資料保存期限、頁尾的網站製作者（`credit`） |
| [`src/data/services.json`](src/data/services.json) | 五項服務的說明、適合對象、內容、準備資料、形式、時間、**價格** |
| [`src/data/faq.json`](src/data/faq.json) | 常見問題 |

- 聯絡方式填空字串（`""`）就不會顯示
- `booking.primary` 決定主要的預約按鈕用哪一種（`line`、`phone`、`mail`）
- 只要寫繁體，簡體是建置時自動轉出來的（OpenCC，含詞彙轉換）

改完推到 `main`，網站會自動更新。

### 在自己的電腦預覽

需要 Node 22 以上。

```bash
npm install
npm run dev          # 開 http://localhost:4321/
```

### 部署

推到 `main` 後，GitHub Actions 會自動檢查、建置，部署到 GitHub Pages（repo 的 **Settings → Pages** 來源要選 **GitHub Actions**）。

要改用自己的網域時，在 [`.github/workflows/deploy.yml`](.github/workflows/deploy.yml) 把 `SITE_URL` 改成網域、`BASE_PATH` 改成 `/`。

### 每次部署前的自動檢查

任何一步失敗就**不會部署**，線上網站維持上一版：

1. `npm audit`：套件有沒有已知的高風險漏洞
2. `npm run check`：TypeScript 嚴格模式型別檢查
3. `npm run build`：
   - `astro build` 產生網站
   - [`scripts/zh-hans.mjs`](scripts/zh-hans.mjs) 加入繁簡切換
   - [`scripts/csp.mjs`](scripts/csp.mjs) 為每頁加上內容安全政策（CSP），只准本站的檔案和這幾段內嵌程式執行，被插入的惡意程式會被瀏覽器拒絕
   - [`scripts/verify.mjs`](scripts/verify.mjs) 檢查站內連結與錨點、SEO 標籤、殘留的假資料、外部連結的 `noopener`、設定檔格式

其他設定：

- 在舊的執行紀錄按「重新執行」只會檢查、不會部署，避免舊網站蓋掉新網站；要重新部署，請在 Actions 頁面對 `main` 按「Run workflow」
- Actions 預設沒有權限，建置只能讀、部署只能寫 Pages；PR 只檢查不部署
- [`.github/dependabot.yml`](.github/dependabot.yml) 每週檢查套件與 Actions 更新，自動開 PR

> **寫新元件時**不要用 `style="..."` 或 `onclick="..."`：CSP 會擋，建置也會直接失敗。樣式寫在 `<style>` 裡，事件用 `addEventListener`。

### 圖像素材

圖都是用程式畫的，素材腳本不在建置流程裡，要改畫面時才手動執行（需要 Python 與 numpy、scipy、Pillow）：

| 畫面 | 怎麼產生 |
| --- | --- |
| 首頁山水（遠山、湖面、水榭、竹林、老樹） | `python3 scripts/paint-landscape.py` 畫墨色遮罩 → `python3 scripts/bake-landscape.py` 依淺色／深色上色，輸出到 `src/assets/landscape/` |
| 首頁往下捲時散開的雲霧 | `python3 scripts/paint-clouds.py`，再執行一次 `bake-landscape.py` |
| 頁尾的遠山與橫筆分隔線 | `python3 scripts/paint-footer.py`，輸出到 `src/assets/footer/` |
| 分享到 LINE／Facebook 的預覽圖 `public/og.jpg` | `python3 scripts/make-og.py`（另外需要 Playwright）；改了名稱、服務或山水畫時重新產生 |

小船、飛鳥、落葉和捲動時的動畫在 [`src/components/Landscape.astro`](src/components/Landscape.astro)；「易善堂」三個字由干支、卦象聚成的動畫在 [`src/components/Gather.astro`](src/components/Gather.astro)。

### 資料夾

```
src/
  data/         網站文字內容（上面那三個 JSON）
  pages/        各頁面：首頁、服務介紹、預約與聯絡、隱私權、404
  components/   頁首、頁尾、山水、羅盤、標誌、聯絡方式、QR Code
  layouts/      共用的 HTML 外框（SEO、Open Graph、結構化資料）
  styles/       全站樣式與淺色／深色配色
  assets/       山水與頁尾的圖
public/         標誌圖示、QR Code、分享預覽圖
scripts/        建置用的檢查程式，以及畫圖用的 Python 腳本
```

## 製作

網站設計與製作：[Nerox](https://hankdragon.github.io/nerox/)

© 2026 易善堂易經堪輿命理
