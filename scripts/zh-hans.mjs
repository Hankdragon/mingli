// 建置後執行：為每個頁面產生「繁體 → 簡體」對照表，嵌在頁面最後。
// 訪客按「简」時，就地把頁面文字換成簡體，網址不變；選擇會記在瀏覽器裡。
// 內容只要維護繁體版。
import { readFile, writeFile } from 'node:fs/promises';
import OpenCC from 'opencc-js';
import { DIST, htmlFiles } from './lib.mjs';

const opencc = OpenCC.Converter({ from: 'twp', to: 'cn' });
// OpenCC 詞彙轉換在這個網站不合適的地方：這裡的「資料」是個人資料，不是電腦的「數據」
const FIXES = [['数据', '资料']];
const convert = (s) => FIXES.reduce((t, [a, b]) => t.replaceAll(a, b), opencc(s));
const CJK = /[㐀-鿿]/;

const decode = (s) =>
  s.replace(/&(amp|lt|gt|quot|#39|#x27);/g, (_, e) => ({ amp: '&', lt: '<', gt: '>', quot: '"', '#39': "'", '#x27': "'" })[e]);


// 在瀏覽器執行：依對照表替換文字節點與 title / aria-label
const runtime = `(function () {
  var map = JSON.parse(document.getElementById('hans-map').textContent);
  var root = document.documentElement;
  var ATTRS = ['title', 'aria-label', 'alt', 'placeholder'];
  var orig = [];
  function swap(toHans) {
    if (toHans) {
      var w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
        acceptNode: function (n) {
          var p = n.parentNode && n.parentNode.nodeName;
          return p === 'SCRIPT' || p === 'STYLE' ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT;
        }
      });
      var n;
      while ((n = w.nextNode())) {
        var t = n.nodeValue, k = t.trim(), v = map[k];
        if (v) { orig.push([n, null, t]); n.nodeValue = t.replace(k, v); }
      }
      root.querySelectorAll('[title],[aria-label],[alt],[placeholder]').forEach(function (el) {
        ATTRS.forEach(function (a) {
          var val = el.getAttribute(a);
          if (val && map[val]) { orig.push([el, a, val]); el.setAttribute(a, map[val]); }
        });
      });
      root.lang = 'zh-Hans';
    } else {
      orig.forEach(function (o) { if (o[1]) o[0].setAttribute(o[1], o[2]); else o[0].nodeValue = o[2]; });
      orig = [];
      root.lang = 'zh-Hant-TW';
    }
    document.querySelectorAll('[data-script-toggle]').forEach(function (b) {
      b.textContent = toHans ? '繁' : '简';
      b.setAttribute('aria-label', toHans ? '切換為繁體中文' : '切换为简体中文');
      b.setAttribute('title', toHans ? '切換為繁體中文' : '切换为简体中文');
      b.setAttribute('lang', toHans ? 'zh-Hant' : 'zh-Hans');
    });
  }
  var hans = false;
  try { hans = localStorage.getItem('script') === 'hans'; } catch (e) {}
  if (hans) swap(true);
  document.querySelectorAll('[data-script-toggle]').forEach(function (b) {
    b.addEventListener('click', function () {
      hans = !hans;
      swap(hans);
      try { localStorage.setItem('script', hans ? 'hans' : 'hant'); } catch (e) {}
    });
  });
})();`;

let pages = 0;
for (const file of await htmlFiles(DIST)) {
  const html = await readFile(file, 'utf8');
  const map = {};
  const add = (s) => {
    const k = decode(s).trim();
    if (!k || !CJK.test(k) || map[k]) return;
    const v = convert(k);
    if (v !== k) map[k] = v;
  };
  const visible = html.replace(/<(script|style)\b[\s\S]*?<\/\1>/gi, '');
  for (const [, t] of visible.matchAll(/>([^<]+)</g)) add(t);
  for (const [, , v] of visible.matchAll(/\s(title|aria-label|alt|placeholder)="([^"]*)"/g)) add(v);

  const json = JSON.stringify(map).replace(/</g, '\\u003c');
  const out = html.replace(
    '</body>',
    `<script type="application/json" id="hans-map">${json}</script><script>${runtime}</script></body>`
  );
  await writeFile(file, out);
  pages++;
}
console.log(`[zh-hans] ${pages} 個頁面已加入繁簡切換`);
