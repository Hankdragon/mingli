"""產生分享到 LINE／Facebook 時的預覽圖 public/og.jpg（1200 × 630）。改了網站名稱、服務或山水畫時手動執行：

    python3 scripts/make-og.py

用瀏覽器（Playwright）把首頁的水墨湖景、標誌和文字排好再截圖，字型、標誌和網站上一模一樣。
重要的字都放在中間，LINE、Facebook 把兩側裁掉一點也看得到。
"""
import json
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
LS = ROOT / 'src' / 'assets' / 'landscape'
site = json.loads((ROOT / 'src' / 'data' / 'site.json').read_text(encoding='utf-8'))
logo = (ROOT / 'src' / 'assets' / 'logo.svg').read_text(encoding='utf-8')
boxes = json.loads((LS / 'boxes.json').read_text(encoding='utf-8'))


def img(name):
    return (LS / f'wide-light-{name}.webp').as_uri()


def box(name):
    x, y, w, h = boxes[f'wide-{name}']
    return f'left:{x * 100}%;top:{y * 100}%;width:{w * 100}%;height:{h * 100}%'


html = f'''<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><style>
  html, body {{ margin: 0; }}
  .card {{ position: relative; width: 1200px; height: 630px; overflow: hidden; background: #f4f2ef;
    font-family: "Noto Serif CJK TC", "Noto Serif TC", serif; color: #1a1a1a; }}
  /* 畫：和首頁同一幅（1440 × 810 的比例），寬度撐滿、往上移一點讓遠山和水榭都進到畫面 */
  .scene {{ position: absolute; left: 0; top: -20px; width: 1200px; height: 675px; }}
  .scene > div {{ position: absolute; background: no-repeat center / 100% 100%; }}
  .bg {{ inset: 0; background-image: url("{img('bg')}") !important; }}
  .fog-l {{ inset: 0 -6%; background-image: url("{img('fog-lf')}") !important; opacity: .55; }}
  .fog-r {{ inset: 0 -6%; background-image: url("{img('fog-rf')}") !important; opacity: .55; }}
  .fog-n {{ inset: 0 -6%; background-image: url("{img('fog-ln')}") !important; opacity: .45; }}
  .bamboo {{ {box('bamboo')}; background-image: url("{img('bamboo')}") !important; }}
  .branch {{ {box('branch')}; background-image: url("{img('branch')}") !important; }}
  /* 文字底下一片淡霧，字才清楚 */
  .mist {{ position: absolute; left: 50%; top: 57%; width: 860px; height: 470px; translate: -50% -50%;
    background: radial-gradient(closest-side, rgb(244 242 239 / .92) 40%, rgb(244 242 239 / .6) 70%, transparent); }}
  .text {{ position: absolute; inset: 0; display: grid; place-content: center; justify-items: center; text-align: center; padding-top: 84px; }}
  .row {{ display: flex; align-items: center; gap: 34px; }}
  .logo {{ width: 150px; color: #1a1a1a; }}
  .logo svg {{ display: block; width: 100%; height: auto; }}
  h1 {{ margin: 0; font-weight: 900; font-size: 128px; line-height: 1; letter-spacing: .14em; margin-right: -.14em; }}
  .sub {{ margin: 20px 0 0; font-weight: 600; font-size: 38px; letter-spacing: .62em; margin-right: -.62em; color: #7d5f25; }}
  .rule {{ width: 64px; height: 2px; margin: 26px 0 22px; background: #c8b089; }}
  .svc {{ margin: 0; font-family: "Noto Sans CJK TC", sans-serif; font-weight: 500; font-size: 29px; letter-spacing: .1em; color: #333; }}
  .mode {{ margin: 12px 0 0; font-family: "Noto Sans CJK TC", sans-serif; font-size: 23px; letter-spacing: .16em; color: #6b6b6b; }}
</style></head><body><div class="card">
  <div class="scene"><div class="bg"></div><div class="fog-l"></div><div class="fog-r"></div><div class="fog-n"></div><div class="branch"></div><div class="bamboo"></div></div>
  <div class="mist"></div>
  <div class="text">
    <div class="row"><div class="logo">{logo}</div><h1>{site['name']}</h1></div>
    <p class="sub">{site['subtitle']}</p>
    <div class="rule"></div>
    <p class="svc">{site['teacher']}親自諮詢｜八字、文王卦、易經、風水、命名擇日</p>
    <p class="mode">{site['serviceMode']}｜LINE 預約</p>
  </div>
</div></body></html>'''

tmp = ROOT / 'scripts' / '.og.html'
tmp.write_text(html, encoding='utf-8')
png = ROOT / 'scripts' / '.og.png'
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 1200, 'height': 630}, device_scale_factor=1)
    pg.goto(tmp.as_uri())
    pg.wait_for_timeout(800)
    pg.screenshot(path=str(png), clip={'x': 0, 'y': 0, 'width': 1200, 'height': 630})
    b.close()
out = ROOT / 'public' / 'og.jpg'
Image.open(png).convert('RGB').save(out, 'JPEG', quality=86, optimize=True, progressive=True)
tmp.unlink()
png.unlink()
print(f'{out.relative_to(ROOT)}: {out.stat().st_size // 1024} KB')
