// 建置後腳本共用的小工具
import { readdir } from 'node:fs/promises';
import { join } from 'node:path';

export const DIST = 'dist';

/** 列出資料夾裡所有 .html（遞迴），可略過指定的子資料夾 */
export async function htmlFiles(dir = DIST, skip = []) {
  const out = [];
  for (const e of await readdir(dir, { withFileTypes: true })) {
    const p = join(dir, e.name);
    if (e.isDirectory()) { if (!skip.includes(e.name)) out.push(...(await htmlFiles(p, skip))); }
    else if (e.name.endsWith('.html')) out.push(p);
  }
  return out;
}
