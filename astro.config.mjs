import { defineConfig } from 'astro/config';
import sitemap from '@astrojs/sitemap';

// GitHub Actions 會自動帶入 SITE_URL 與 BASE_PATH（見 .github/workflows/deploy.yml）。
// 之後若改用自己的網域，把 BASE_PATH 設成 "/" 即可。
// 本機 npm run dev 沒有這兩個變數，就用下面的預設值。
const site = process.env.SITE_URL || 'https://hankdragon.github.io';
const base = process.env.BASE_PATH || '/';

export default defineConfig({
  site,
  base,
  trailingSlash: 'ignore',
  integrations: [sitemap()],
  build: { inlineStylesheets: 'always' },
});
