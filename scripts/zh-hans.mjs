// 建置後執行：把 dist 裡每個繁體頁面轉成簡體，放到 dist/zh-hans/ 底下。
// 內容只要維護繁體版，簡體版每次建置自動產生。
import { readFile, writeFile, mkdir, readdir } from 'node:fs/promises';
import { join, dirname, relative } from 'node:path';
import OpenCC from 'opencc-js';

const DIST = 'dist';
const HANS = 'zh-hans';
const base = (process.env.BASE_PATH || '/').replace(/\/$/, '');
const site = (process.env.SITE_URL || 'https://hankdragon.github.io').replace(/\/$/, '');
const convert = OpenCC.Converter({ from: 'twp', to: 'cn' });

const esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

async function htmlFiles(dir) {
  const out = [];
  for (const e of await readdir(dir, { withFileTypes: true })) {
    const p = join(dir, e.name);
    if (e.isDirectory()) { if (e.name !== HANS && e.name !== '_astro') out.push(...(await htmlFiles(p))); }
    else if (e.name.endsWith('.html') && e.name !== '404.html') out.push(p);
  }
  return out;
}

// 站內「頁面」網址加上 /zh-hans；圖片、favicon、sitemap 等檔案不動
const pageUrl = new RegExp(`(["'(])((?:${esc(site)})?${esc(base)})/(?!${HANS}/)([^"'()\\s]*)`, 'g');
const isAsset = (path) => /\.[a-z0-9]+(?:[?#].*)?$/i.test(path.split('#')[0]) || path.startsWith('_astro/');

function rewriteLinks(html) {
  // 先把 hreflang 標籤（語言對照、切換按鈕）保護起來，不要改到
  const kept = [];
  html = html.replace(/<[^>]*hreflang=[^>]*>/g, (tag) => `\u0000${kept.push(tag) - 1}\u0000`);
  html = html.replace(pageUrl, (m, q, prefix, path) => (isAsset(path) ? m : `${q}${prefix}/${HANS}/${path}`));
  return html.replace(/\u0000(\d+)\u0000/g, (_, i) => kept[+i]);
}

const files = await htmlFiles(DIST);
const urls = [];
for (const file of files) {
  const rel = relative(DIST, file);
  let html = convert(await readFile(file, 'utf8'));
  html = rewriteLinks(html)
    .replace('<html lang="zh-Hant-TW">', '<html lang="zh-Hans">')
    .replace('content="zh_TW"', 'content="zh_CN"');

  // 切換按鈕改成指回繁體版
  const hantPath = `${base}/${rel.replace(/index\.html$/, '')}`;
  html = html.replace(/<a[^>]*data-lang-toggle[^>]*>[^<]*<\/a>/, (tag) =>
    tag
      .replace(/href="[^"]*"/, `href="${hantPath}"`)
      .replace(/hreflang="[^"]*"/, 'hreflang="zh-Hant"')
      .replace(/ lang="[^"]*"/, ' lang="zh-Hant"')
      .replace(/title="[^"]*"/, 'title="切換為繁體中文"')
      .replace(/aria-label="[^"]*"/, 'aria-label="切換為繁體中文"')
      .replace(/>[^<]*<\/a>$/, '>繁</a>')
  );

  // canonical 指向簡體版自己
  const hansUrl = `${site}${base}/${HANS}/${rel.replace(/index\.html$/, '')}`;
  html = html.replace(/<link rel="canonical" href="[^"]*"/, `<link rel="canonical" href="${hansUrl}"`);

  const target = join(DIST, HANS, rel);
  await mkdir(dirname(target), { recursive: true });
  await writeFile(target, html);
  urls.push(hansUrl);
}

// 把簡體網址加進 sitemap
const sm = join(DIST, 'sitemap-0.xml');
try {
  let xml = await readFile(sm, 'utf8');
  xml = xml.replace('</urlset>', urls.map((u) => `<url><loc>${u}</loc></url>`).join('') + '</urlset>');
  await writeFile(sm, xml);
} catch {}

console.log(`[zh-hans] 產生 ${urls.length} 個簡體頁面`);
