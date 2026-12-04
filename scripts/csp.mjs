// 建置後執行（在 zh-hans.mjs 之後）：為每個頁面加上內容安全政策（CSP）。
// GitHub Pages 不能自訂 HTTP 標頭，所以用 <meta http-equiv>。
// 只允許本站檔案與頁面裡「目前這幾段」內嵌程式／樣式執行：計算每段的 SHA-256，
// 之後若有人在頁面插入其他程式碼，瀏覽器會直接拒絕執行。
import { readFile, writeFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import { DIST, htmlFiles } from './lib.mjs';

const sha = (s) => `'sha256-${createHash('sha256').update(s, 'utf8').digest('base64')}'`;


// 不會執行的資料型 script（JSON、結構化資料）不需要雜湊
const DATA_TYPES = /type="application\/(?:ld\+)?json"/;

let count = 0;
for (const file of await htmlFiles(DIST)) {
  let html = await readFile(file, 'utf8');
  if (html.includes('http-equiv="Content-Security-Policy"')) throw new Error(`${file} 已經有 CSP，請檢查建置流程`);

  const scripts = new Set();
  for (const [, attrs, body] of html.matchAll(/<script([^>]*)>([\s\S]*?)<\/script>/g)) {
    if (/\ssrc=/.test(attrs) || DATA_TYPES.test(attrs)) continue;
    scripts.add(sha(body));
  }
  const styles = new Set();
  for (const [, body] of html.matchAll(/<style[^>]*>([\s\S]*?)<\/style>/g)) styles.add(sha(body));
  if (/\sstyle="/.test(html)) throw new Error(`${file} 有 style 屬性，CSP 會擋掉；請改用 class`);
  if (/\son[a-z]+="/.test(html)) throw new Error(`${file} 有 inline 事件（onclick 等），CSP 會擋掉；請改用 addEventListener`);

  const policy = [
    "default-src 'none'",
    // 'unsafe-inline' 只給不支援雜湊的老舊瀏覽器用；新瀏覽器看到雜湊就會忽略它
    `script-src 'self' 'unsafe-inline' ${[...scripts].join(' ')}`,
    `style-src 'self' ${[...styles].join(' ')}`,
    "img-src 'self'",
    "font-src 'self'",
    "connect-src 'self'",
    "manifest-src 'self'",
    "base-uri 'none'",
    "form-action 'none'",
    'upgrade-insecure-requests',
    // Trusted Types：禁止程式用 innerHTML 等方式把字串當成網頁內容塞進去（防 DOM 型 XSS）
    "require-trusted-types-for 'script'",
    "trusted-types 'none'",
  ].join('; ');

  const meta =
    `<meta http-equiv="Content-Security-Policy" content="${policy}">` +
    `<meta name="referrer" content="strict-origin-when-cross-origin">`;
  // 必須放在所有 script 之前才會生效
  const next = html.replace(/<meta charset="utf-8"\s*\/?>/i, (m) => m + meta);
  if (next === html) throw new Error(`${file} 找不到 <meta charset>，無法插入 CSP`);
  await writeFile(file, next);
  count++;
}
console.log(`[csp] ${count} 個頁面已加入內容安全政策`);
