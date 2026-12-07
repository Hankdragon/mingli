"""把水墨遮罩上色、合併成網頁直接用的圖（改了畫或顏色時手動執行，不在建置流程裡）。

    python3 scripts/bake-landscape.py

為什麼要先合併：手機上每一層「CSS 遮罩」都要即時運算，十幾層疊在一起會卡。
這裡先把不會動的部分（遠山、湖面、霧、沙洲水榭、宣紙紋）合成一張不透明的底圖，
會動的部分只剩四張已經上好色的透明圖：左右兩半雲霧、竹林、垂枝（會動的層越少，手機越順）。
淺色、深色各一組，網頁只載入目前模式用到的那一組。

輸入 scripts/landscape-masks/，輸出 src/assets/landscape/<構圖>-<模式>-<圖層>.webp，
以及竹林、垂枝在畫裡的位置 boxes.json。
"""
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent
MASKS = ROOT / 'landscape-masks'
OUT = ROOT.parent / 'src' / 'assets' / 'landscape'


def hexrgb(h):
    h = h.lstrip('#')
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32) / 255


def mix(a, b, t):
    """a 和 b 依比例 t（b 佔的比例）混色"""
    return a * (1 - t) + b * t


# 各模式的顏色與濃淡（和網站的配色一致）
THEMES = {
    'light': dict(paper=hexrgb('#f4f2ef'), ink=hexrgb('#000000'), far=mix(hexrgb('#000000'), hexrgb('#3e5d78'), 0.38), leaf=hexrgb('#6c7d55'),
                  o_far=0.55, o_water=0.62, o_shore=0.8, o_cloud=1.0, o_bamboo=1.0, o_leaf=0.9, o_mist=0.85, o_veil=0.08, o_haze=0.6, o_grain=0.035),
    'dark': dict(paper=hexrgb('#202429'), ink=hexrgb('#eceff2'), far=mix(hexrgb('#eceff2'), hexrgb('#8fb0cc'), 0.3), leaf=hexrgb('#8fa27a'),
                 o_far=0.32, o_water=0.42, o_shore=0.55, o_cloud=0.75, o_bamboo=0.7, o_leaf=0.9, o_mist=0.85, o_veil=0.08, o_haze=0.55, o_grain=0.03),
}


def alpha(name):
    return np.asarray(Image.open(MASKS / f'{name}.webp'), np.float32)[..., 3] / 255


def save_rgba(path, rgb, a, quality=72):
    out = np.zeros(a.shape + (4,), np.uint8)
    out[..., :3] = (np.clip(rgb, 0, 1) * 255).astype(np.uint8)
    out[..., 3] = (np.clip(a, 0, 1) * 255).astype(np.uint8)
    Image.fromarray(out, 'RGBA').save(path, 'WEBP', quality=quality, alpha_quality=70, method=6)
    print(f'{path.name}: {path.stat().st_size // 1024} KB')


def layer(color, a):
    """單色透明層：顏色鋪滿，只有 alpha 不同"""
    return np.broadcast_to(color, a.shape + (3,)), a


def over(top, bottom):
    """把 top 疊在 bottom 上（兩者都是 (rgb, a)）"""
    (ct, at), (cb, ab) = top, bottom
    a = at + ab * (1 - at)
    c = (ct * at[..., None] + cb * (ab * (1 - at))[..., None]) / np.maximum(a, 1e-6)[..., None]
    return c, a


def save_cropped(path, rgb, a, key, quality=80):
    """只留有畫到的範圍（竹林、垂枝只佔畫面一角，切小了手機搖動時才省力），並記下它在整幅畫裡的位置（比例）"""
    ys, xs = np.nonzero(a > 0.004)
    H, W = a.shape
    pad = 6
    y0, y1 = max(0, ys.min() - pad), min(H, ys.max() + pad + 1)
    x0, x1 = max(0, xs.min() - pad), min(W, xs.max() + pad + 1)
    save_rgba(path, np.asarray(rgb)[y0:y1, x0:x1], a[y0:y1, x0:x1], quality)
    BOXES[key] = [round(x0 / W, 5), round(y0 / H, 5), round((x1 - x0) / W, 5), round((y1 - y0) / H, 5)]


BOXES = {}


def smooth(a, b, v):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


OUT.mkdir(parents=True, exist_ok=True)
for old in OUT.glob('*.webp'):
    old.unlink()

paper_tile = np.asarray(Image.open(MASKS / 'paper.webp'), np.float32)[..., 3] / 255

for scene in ('wide', 'tall'):
    m = {n: alpha(f'{scene}-{n}') for n in ('far', 'water', 'mist', 'shore', 'haze', 'bamboo', 'bamboo-back', 'branch', 'branch-leaves')}
    H, W = m['far'].shape
    xs = np.arange(W, dtype=np.float32)[None, :] / W
    grain = np.tile(paper_tile, (H // 256 + 1, W // 256 + 1))[:H, :W]
    for theme, t in THEMES.items():
        name = f'{scene}-{theme}'
        # 底圖：紙 → 遠山 → 湖面 → 霧 → 沙洲水榭 → 宣紙紋，合成一張不透明的圖
        img = np.broadcast_to(t['paper'], (H, W, 3)).copy()
        for color, a in ((t['far'], m['far'] * t['o_far']), (t['ink'], m['water'] * t['o_water']), (t['paper'], m['mist'] * t['o_mist']),
                         (t['ink'], m['shore'] * t['o_shore']), (t['ink'], grain * t['o_grain'])):
            img = img * (1 - a[..., None]) + color * a[..., None]
        path = OUT / f'{name}-bg.webp'
        Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8), 'RGB').save(path, 'WEBP', quality=80, method=6)
        print(f'{path.name}: {path.stat().st_size // 1024} KB')

        # 雲霧：墨色雲氣（兩層合一）上面再蓋一層紙色雲霧，從中間分成左右兩半（中間 40%–60% 漸變交疊）。
        # 往下捲時左半往左、右半往右散開。
        # 煙霧：四組（左遠、左近、右遠、右近），每組有明暗（L：0 濃墨、1 紙白）與濃淡（A）。
        # 遠的兩組底下再墊一層貼著湖面的白霧（左半給左邊、右半給右邊），散開時一起帶走。
        for g in ('lf', 'ln', 'rf', 'rn'):
            A = alpha(f'{scene}-fog-{g}-A')
            Lm = alpha(f'{scene}-fog-{g}-L')
            fh, fw = A.shape
            rgb = t['ink'] * (1 - Lm[..., None]) + t['paper'] * Lm[..., None]
            c, a = rgb, A * t['o_cloud']
            if g[1] == 'f':
                hz = np.asarray(Image.fromarray((m['haze'] * 255).astype(np.uint8)).resize((fw, fh), Image.BILINEAR), np.float32) / 255
                fx = np.arange(fw, dtype=np.float32)[None, :] / fw
                ramp = 1 - smooth(0.4, 0.6, fx) if g[0] == 'l' else smooth(0.4, 0.6, fx)
                c, a = over((c, a), layer(t['paper'], hz * ramp * t['o_haze']))
            save_rgba(OUT / f'{name}-fog-{g}.webp', c, a)

        # 竹林：後景（淡）與前景（濃）合成一張，一起隨風搖
        c, a = over(layer(t['ink'], m['bamboo'] * t['o_bamboo']), layer(t['ink'], m['bamboo-back'] * t['o_bamboo']))
        save_cropped(OUT / f'{name}-bamboo.webp', c, a, f'{scene}-bamboo')

        # 垂枝：枝（墨色）上疊葉子（葉色）
        c, a = over(layer(t['leaf'], m['branch-leaves'] * t['o_leaf']), layer(t['ink'], m['branch'] * t['o_bamboo']))
        save_cropped(OUT / f'{name}-branch.webp', c, a, f'{scene}-branch')

# 竹林、垂枝在整幅畫裡的位置（左、上、寬、高，都是比例），給 Landscape.astro 排版用
import json
(OUT / 'boxes.json').write_text(json.dumps(BOXES, indent=2) + '\n', encoding='utf-8')
print('boxes:', BOXES)
