// 建置最後一步：檢查 dist，有任何問題就讓建置失敗，GitHub Actions 便不會部署壞掉的網站。
import { readFile, access } from 'node:fs/promises';
import { join, relative } from 'node:path';
import { DIST, htmlFiles } from './lib.mjs';

const base = (process.env.BASE_PATH || '/').replace(/\/$/, '');
const errors = [];
const fail = (file, msg) => errors.push(`${relative(DIST, file) || file}：${msg}`);
const exists = (p) => access(p).then(() => true, () => false);


// 1. 設定檔
const site = JSON.parse(await readFile('src/data/site.json', 'utf8'));
for (const [k, v] of Object.entries(site.contacts)) {
  const url = typeof v === 'object' ? v?.url : null;
  if (url && !url.startsWith('https://')) fail('site.json', `contacts.${k}.url 必須是 https:// 開頭`);
}
for (const key of ['phone', 'phoneCn']) {
  const n = site.contacts[key];
  if (n && !/^(\+\d{1,3}[ -]?)?0?\d{2,4}[ -]?\d{3,4}[ -]?\d{3,4}$/.test(n)) fail('site.json', `${key} 格式看起來不對：${n}`);
}
if (site.contacts.email && !/^[^@\s]+@[^@\s]+\.[a-z]{2,}$/i.test(site.contacts.email)) fail('site.json', `Email 格式看起來不對：${site.contacts.email}`);
if (site.credit?.url && !site.credit.url.startsWith('https://')) fail('site.json', 'credit.url 必須是 https:// 開頭');

// 2. 每個頁面
const files = await htmlFiles(DIST);
const pages = new Map();
for (const f of files) pages.set(f, await readFile(f, 'utf8'));

const PLACEHOLDERS = ['your-line-id', 'example.com', 'your-account', 'your-page', 'TODO', 'lorem'];
const idsOf = (html) => new Set([...html.matchAll(/\sid="([^"]+)"/g)].map((m) => m[1]));

for (const [file, html] of pages) {
  const is404 = file.endsWith('404.html');
  if (!/<html lang="[^"]+"/.test(html)) fail(file, '缺少 <html lang>');
  if (!/<title>[^<]+<\/title>/.test(html)) fail(file, '缺少 <title>');
  if (!/<meta name="description" content="[^"]+"/.test(html)) fail(file, '缺少 meta description');
  if (!is404 && !/<link rel="canonical" href="https:\/\//.test(html)) fail(file, '缺少 canonical');
  if (!html.includes('http-equiv="Content-Security-Policy"')) fail(file, '缺少 CSP');
  const h1 = (html.match(/<h1[\s>]/g) || []).length;
  if (h1 !== 1) fail(file, `應該剛好一個 <h1>，目前 ${h1} 個`);

  const visible = html.replace(/<(script|style)\b[\s\S]*?<\/\1>/gi, '');
  for (const p of PLACEHOLDERS) if (visible.toLowerCase().includes(p.toLowerCase())) fail(file, `還有假資料「${p}」`);

  // 另開新視窗的外部連結一定要有 noopener
  for (const [tag] of html.matchAll(/<a\b[^>]*target="_blank"[^>]*>/g)) {
    if (!/rel="[^"]*noopener/.test(tag)) fail(file, `target=_blank 缺少 rel="noopener"：${tag.slice(0, 80)}`);
  }
  // 外部資源（圖片、程式、樣式）不應該從別的網站載入
  const ownHost = new URL(process.env.SITE_URL || 'https://hankdragon.github.io').host;
  for (const [tag, url] of html.matchAll(/<(?:img|script|link|iframe)\b[^>]*\s(?:src|href)="(https?:\/\/[^"]+)"[^>]*>/g)) {
    if (/rel="(canonical|alternate)"/.test(tag)) continue;
    if (new URL(url).host !== ownHost) fail(file, `載入外部資源：${url}`);
  }

  // 站內連結都要存在。站內連結一律寫成相對路徑；完整網址（https://…）視為外部連結，
  // 只有 canonical 是我們自己產生的完整網址，另外檢查。
  const canon = html.match(/<link rel="canonical" href="([^"]+)"/)?.[1];
  if (canon) {
    // 用 URL 正規化（網域不分大小寫：Hankdragon.github.io = hankdragon.github.io）
    const own = new URL(base + '/', process.env.SITE_URL || 'https://hankdragon.github.io').href;
    if (!canon.startsWith(own)) fail(file, `canonical 不是本站網址：${canon}`);
    else {
      const rel = canon.slice(own.length);
      if (!(await exists(join(DIST, rel.endsWith('/') || rel === '' ? join(rel, 'index.html') : rel)))) fail(file, `canonical 指向不存在的頁面：${canon}`);
    }
  }
  for (const [, attr, raw] of html.matchAll(/\s(href|src)="([^"]+)"/g)) {
    const url = raw;
    if (/^(https?:|mailto:|tel:|data:)/.test(url) || /rel="canonical"/.test(url)) continue;
    const [pathAndQuery, hash] = url.split('#');
    const path = pathAndQuery.split('?')[0];
    let target, targetHtml;
    if (path === '') {
      targetHtml = html;
    } else {
      if (!path.startsWith(base + '/')) { fail(file, `${attr} 沒有使用網站路徑 ${base}：${raw}`); continue; }
      const rel = decodeURIComponent(path.slice(base.length + 1));
      target = join(DIST, rel.endsWith('/') || rel === '' ? join(rel, 'index.html') : rel);
      if (!(await exists(target))) { fail(file, `連結指向不存在的檔案：${raw}`); continue; }
      targetHtml = pages.get(target);
    }
    if (hash && targetHtml && !idsOf(targetHtml).has(hash)) fail(file, `找不到錨點 #${hash}：${raw}`);
  }
}

// 3. 必要檔案
for (const f of ['robots.txt', 'sitemap-index.xml', 'favicon.svg', 'og.jpg', '404.html']) {
  if (!(await exists(join(DIST, f)))) fail(f, '檔案不存在');
}

if (errors.length) {
  console.error(`\n[verify] 發現 ${errors.length} 個問題，停止部署：\n- ` + errors.join('\n- ') + '\n');
  process.exit(1);
}
console.log(`[verify] ${pages.size} 個頁面檢查通過`);
