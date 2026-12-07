"""畫首頁的水墨湖景底圖（只在改畫面時手動執行，不在建置流程裡）。

    python3 scripts/paint-landscape.py

畫兩種構圖：wide（電腦，1440 × 810）和 tall（手機直拿，900 × 1600）。
每張都是「只有透明度」的墨色遮罩（黑色＋alpha），輸出到 src/assets/landscape/<構圖>-<圖層>.webp，
網頁用 CSS mask 填上墨色或紙色，所以淺色、深色模式共用同一組圖。
物件的位置（竹子、樹枝、水榭、小船）在 Landscape.astro 的 SCENES，兩邊的地平線、沙洲位置要一致。
"""
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates

OUT = Path(__file__).resolve().parent.parent / 'src' / 'assets' / 'landscape'

SCENES = {
    # horizon：遠山底下的水平線；spit：水榭所在的沙洲（左端 x、右端 x、y）
    'wide': dict(W=1440, H=810, S=1.5, horizon=330, peaks=[(300, 70, 180), (620, 95, 150), (820, 60, 120), (1040, 85, 170), (1300, 55, 160)],
                 back=[(150, 50, 200), (480, 70, 200), (900, 55, 220), (1200, 70, 200)], spit=(1020, 1440, 470)),
    'tall': dict(W=900, H=1600, S=1.2, horizon=470, peaks=[(160, 60, 130), (430, 110, 120), (560, 80, 90), (760, 70, 140)],
                 back=[(80, 40, 140), (330, 60, 160), (680, 55, 170)], spit=(600, 900, 712)),
}


def paint(name, W, H, S, horizon, peaks, back, spit):
    PW, PH = int(W * S), int(H * S)
    rng = np.random.default_rng(20261207)
    ys, xs = np.mgrid[0:PH, 0:PW].astype(np.float32) / S

    def noise(cx, cy, shear=0.0):
        grid = rng.random((int(H / cy) + 4, int(W / cx) + 4)).astype(np.float32)
        return map_coordinates(grid, [ys / cy + 1, xs / cx + 1 + ys * shear / cx], order=3, mode='wrap').clip(0, 1)

    def fbm(cx, cy, octaves=4, shear=0.0):
        total, amp, norm = 0, 1.0, 0
        for _ in range(octaves):
            total = total + noise(cx, cy, shear) * amp
            norm += amp
            amp *= 0.5
            cx, cy = cx / 2, cy / 2
        return total / norm

    def noise1d(cell):
        pts = rng.random(int((W + 1) / cell) + 4)
        x = np.arange(W + 1) / cell
        i = np.floor(x).astype(int)
        t = x - i
        t = t * t * (3 - 2 * t)
        return pts[i] * (1 - t) + pts[i + 1] * t

    def smooth(a, b, v):
        t = np.clip((v - a) / (b - a), 0, 1)
        return t * t * (3 - 2 * t)

    def ridge(pk, base, rough=10):
        x = np.arange(W + 1, dtype=np.float32)
        y = np.full_like(x, base)
        for cx, h, w in pk:
            y -= h * np.exp(-((x - cx) / w) ** 2)
        return y + (noise1d(38) - 0.5) * rough + (noise1d(9) - 0.5) * rough * 0.35

    def mountain(top, bottom, decay=50, floor=0.2, edge=0.6, streak=0.4, mist=40):
        ty = np.interp(xs, np.arange(W + 1), top)
        d = ys - ty
        en = fbm(9, 9, 3)
        inside = smooth(-1.2, 1.2, d + (en - 0.5) * 5)
        dens = floor + (1 - floor) * np.exp(-np.maximum(d, 0) / decay)
        tex = 0.6 + 0.4 * fbm(50, 50, 5)
        cun = smooth(0.6, 0.9, fbm(6, 22, 3, shear=0.5)) * smooth(0.45, 0.7, fbm(80, 60, 2))
        a = dens * tex + cun * streak * np.exp(-np.maximum(d, 0) / (decay * 2))
        a = a + edge * np.exp(-np.maximum(d, 0) / 3) * (0.5 + 0.5 * en)
        return np.clip(a, 0, 1) * inside * (1 - smooth(bottom - mist, bottom + 2, ys))

    def over(*layers):
        out = np.zeros((PH, PW), np.float32)
        for a in layers:
            out = out + a * (1 - out)
        return out

    def save(layer, alpha):
        rgba = np.zeros((PH, PW, 4), np.uint8)
        rgba[..., 3] = (np.clip(alpha, 0, 1) * 255).astype(np.uint8)
        OUT.mkdir(parents=True, exist_ok=True)
        path = OUT / f'{name}-{layer}.webp'
        Image.fromarray(rgba, 'RGBA').save(path, 'WEBP', quality=72, alpha_quality=70, method=6)
        print(f'{path.name}: {path.stat().st_size // 1024} KB')

    # 遠山：後面一層很淡，前面一層帶皴紋，山腳融進水平線的霧裡
    far = over(
        mountain(ridge(back, horizon - 40, 14), horizon, decay=70, floor=0.3, edge=0.25, streak=0.15, mist=60) * 0.55,
        mountain(ridge(peaks, horizon, 10), horizon + 2, decay=45, floor=0.22, edge=0.55, streak=0.45, mist=26),
    )
    save('far', far)

    # 沙洲：水榭所在的一片低岸，岸邊有幾叢草木（墨點）
    x0, x1, sy = spit
    span = x1 - x0
    lt = np.arange(W + 1, dtype=np.float32)
    rise = np.clip((lt - x0) / (span * 0.35), 0, 1)
    top = sy + 8 - 22 * rise ** 0.7 * (1 + 0.25 * np.clip((lt - x0 - span * 0.5) / span, 0, 1)) + (noise1d(14) - 0.5) * 5
    top = np.where(lt < x0, sy + 40, top)
    shore = mountain(top, sy + 16, decay=10, floor=0.35, edge=0.8, streak=0.5, mist=10)
    bush = smooth(0.5, 0.8, fbm(10, 8, 3)) * np.exp(-((ys - (sy - 14)) / 12) ** 2) * smooth(x0 + span * 0.1, x0 + span * 0.3, xs)
    shore = over(shore, bush * 0.6)
    # 對岸遠處一條淡淡的低岸
    far_bank = smooth(0.4, 0.7, fbm(60, 4, 3)) * np.exp(-((ys - (horizon + 6)) / 4) ** 2) * 0.45
    save('shore', over(shore, far_bank))

    # 水面：遠山倒影（翻轉、拉長、晃動）＋一道道橫向水紋，越近水紋越寬
    wob = (fbm(110, 3, 3) - 0.5) * 12
    fy = 2 * horizon - ys
    refl = map_coordinates(far, [np.clip(fy, 0, H - 1) * S, np.clip(xs + wob, 0, W - 1) * S], order=1)
    refl = gaussian_filter(refl, (1.4 * S, 5 * S)) * (ys > horizon) * np.exp(-np.maximum(ys - horizon, 0) / 90)
    depth = np.clip((ys - horizon) / (H - horizon), 0, 1)
    # 透視：越遠（越靠近水平線）水紋越密
    rows = np.sqrt(depth) * (H - horizon) / 2.2
    wg = rng.random((int((H - horizon) / 2.2) + 8, int(W / 140) + 6)).astype(np.float32)
    wg2 = rng.random((int((H - horizon) / 1.1) + 8, int(W / 70) + 6)).astype(np.float32)
    wv = map_coordinates(wg, [rows + 1, xs / 140 + 1], order=3, mode='wrap') * 0.65 + map_coordinates(wg2, [rows * 2 + 1, xs / 70 + 1], order=3, mode='wrap') * 0.35
    waves = smooth(0.68, 0.86, wv) * smooth(0.3, 0.6, fbm(200, 120, 2)) * (ys > horizon + 3)
    water = refl * 0.5 + waves * (0.07 + 0.08 * depth) + 0.04 * smooth(horizon, H, ys) * (ys > horizon)
    save('water', water)

    # 紙色的霧：水平線一帶、湖面上一片片
    mist = smooth(0.4, 0.7, fbm(240, 30, 5)) * np.exp(-((ys - horizon - 10) / 34) ** 2)
    mist = np.maximum(mist, 0.8 * smooth(0.48, 0.78, fbm(300, 70, 5)) * smooth(horizon + 40, H, ys) * 0.7)
    save('mist', mist)

    # 墨色的雲氣：湖面下半部一團團翻湧的深灰雲霧，分兩層各自飄
    for layer, cx, cy in (('cloud-a', 280, 140), ('cloud-b', 220, 110)):
        c = fbm(cx, cy, 6)
        lower = smooth(horizon + (H - horizon) * 0.15, horizon + (H - horizon) * 0.6, ys) * (1 - 0.6 * smooth(H * 0.88, H, ys))
        cloud = smooth(0.48, 0.78, c) * lower
        cloud = gaussian_filter(cloud, 2 * S)
        save(layer, cloud * 0.95)

    # 整片紙色雲霧（左右兩半）：開場蓋住整幅畫，往下捲動時往兩側散開
    veil = np.clip(0.45 + 0.7 * smooth(0.25, 0.72, fbm(W / 5, H / 9, 5)), 0, 1)
    save('veil-l', veil * (1 - smooth(0.4 * W, 0.62 * W, xs)))
    save('veil-r', veil * smooth(0.38 * W, 0.6 * W, xs))


for old in OUT.glob('*.webp'):
    old.unlink()
for scene, cfg in SCENES.items():
    paint(scene, **cfg)
