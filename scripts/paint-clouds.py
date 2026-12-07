"""畫湖上翻湧的雲霧（只在改畫面時手動執行，不在建置流程裡）。

    python3 scripts/paint-clouds.py && python3 scripts/bake-landscape.py

像一團團從湖面升起的水墨雲：每一朵雲由大雲團堆底，上面再長出一層層較小的雲頭（像花椰菜），
後畫的雲頭蓋在前面的上面，所以雲頭頂端淡（透光、近白）、雲頭之間的凹處深，看起來有體積；
雲腳化進湖面的白霧裡，雲的邊緣再用細碎的雜訊磨毛。

輸出兩張遮罩到 scripts/landscape-masks/：
- <構圖>-cloud-A：雲的濃淡（蓋住多少）
- <構圖>-cloud-L：雲的明暗（0 = 濃墨、1 = 紙白）
"""
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates

OUT = Path(__file__).resolve().parent / 'landscape-masks'

# 每一朵雲：中心 x、雲腳 y、寬、高（畫面座標）。
# 均勻散在整幅畫上：遠山山腳一排小雲，往下每一排越來越大，左右交錯，雲與雲之間留出湖面。
SCENES = {
    'wide': dict(W=1440, H=810, S=1.5, clouds=[
        (170, 335, 230, 90), (560, 330, 200, 80), (930, 338, 240, 95), (1330, 332, 200, 80),   # 遠山山腳
        (360, 470, 280, 150), (780, 478, 260, 140), (1080, 465, 200, 110),                     # 湖心
        (120, 620, 320, 200), (560, 628, 300, 190), (950, 615, 300, 180), (1380, 625, 300, 190),  # 近處
        (330, 790, 360, 230), (790, 800, 340, 220), (1190, 795, 340, 220),                     # 最前面（雲腳在畫面外）
    ]),
    'tall': dict(W=900, H=1600, S=1.2, clouds=[
        (140, 482, 240, 100), (560, 478, 260, 110),                 # 遠山山腳
        (300, 800, 320, 220), (860, 860, 220, 150),                 # 湖心（避開水榭）
        (110, 1090, 340, 280), (620, 1110, 360, 300),               # 中段
        (370, 1390, 400, 340), (880, 1380, 340, 300),               # 近處
        (90, 1640, 420, 360), (620, 1650, 440, 380),                # 最前面（雲腳在畫面外）
    ]),
}


def paint(name, W, H, S, clouds):
    PW, PH = int(W * S), int(H * S)
    rng = np.random.default_rng(42)
    ys, xs = np.mgrid[0:PH, 0:PW].astype(np.float32) / S

    def fbm(cx, cy, octaves=4):
        total, amp, norm = 0, 1.0, 0
        for _ in range(octaves):
            grid = rng.random((int(H / cy) + 4, int(W / cx) + 4)).astype(np.float32)
            total = total + map_coordinates(grid, [ys / cy + 1, xs / cx + 1], order=3, mode='wrap').clip(0, 1) * amp
            norm += amp
            amp *= 0.5
            cx, cy = cx / 2, cy / 2
        return total / norm

    def smooth(a, b, v):
        t = np.clip((v - a) / (b - a), 0, 1)
        return t * t * (3 - 2 * t)

    edge_big = fbm(40, 40, 3)    # 雲頭輪廓的大起伏
    edge_mid = fbm(18, 18, 3)
    edge_fine = fbm(9, 9, 3)     # 輪廓磨毛
    tone_n = fbm(30, 24, 3)      # 雲裡的濃淡斑駁

    A = np.zeros((PH, PW), np.float32)
    L = np.ones((PH, PW), np.float32)

    def puff(cx, cy, r, dark, light, alpha):
        """一個雲頭：圓形、邊緣扭曲磨毛；上半淡、下半深"""
        # 範圍要夠大：邊緣被雜訊推出去時才不會被切出一條直線
        x0, x1 = max(0, int((cx - r * 2) * S)), min(PW, int((cx + r * 2) * S))
        y0, y1 = max(0, int((cy - r * 2) * S)), min(PH, int((cy + r * 2) * S))
        if x1 <= x0 or y1 <= y0:
            return
        gx, gy = xs[y0:y1, x0:x1], ys[y0:y1, x0:x1]
        dx, dy = (gx - cx) / r, (gy - cy) / r
        d = (np.sqrt(dx * dx + dy * dy) + (edge_big[y0:y1, x0:x1] - 0.5) * 0.55
             + (edge_mid[y0:y1, x0:x1] - 0.5) * 0.3 + (edge_fine[y0:y1, x0:x1] - 0.5) * 0.2)
        a = smooth(1.05, 0.4, d) * alpha  # 邊緣柔、但看得出一個個雲頭
        # 明暗：頂端（dy < 0）亮、往下變深；中心略亮，像有體積
        lum = light + (dark - light) * smooth(-0.85, 0.75, dy)
        lum = lum + (tone_n[y0:y1, x0:x1] - 0.5) * 0.18
        sa, sl = A[y0:y1, x0:x1], L[y0:y1, x0:x1]
        na = a + sa * (1 - a)
        L[y0:y1, x0:x1] = (lum * a + sl * sa * (1 - a)) / np.maximum(na, 1e-5)
        A[y0:y1, x0:x1] = na

    rs = np.random.default_rng(7)
    # 先畫遠（小、淡）再畫近（大、深）：依雲腳 y 排序
    for cx, base, w, h in sorted(clouds, key=lambda c: c[1]):
        # 第一層：雲底一排大雲團
        layers = []
        n0 = max(3, int(w / (h * 0.45)))
        level0 = []
        for i in range(n0):
            f = (i + 0.5) / n0
            r = h * rs.uniform(0.32, 0.45) * (0.75 + 0.35 * np.sin(np.pi * f))
            px = cx - w / 2 + f * w + rs.uniform(-0.05, 0.05) * w
            py = base - r * rs.uniform(0.55, 0.9)
            level0.append((px, py, r))
        layers.append(level0)
        # 往上長兩層較小的雲頭，長在下一層雲頭的上緣
        prev = level0
        for lv in range(3):
            nxt = []
            for (px, py, r) in prev:
                for _ in range(int(rs.integers(1, 4))):
                    ang = rs.uniform(-np.pi * 0.9, -np.pi * 0.1)
                    nr = r * rs.uniform(0.45, 0.75)
                    nx, ny = px + np.cos(ang) * r * 0.62, py + np.sin(ang) * r * 0.62
                    if ny - nr > base - h * 1.05:  # 不超過這朵雲的高度
                        nxt.append((nx, ny, nr))
            layers.append(nxt)
            prev = nxt
        for lv, level in enumerate(layers):
            for (px, py, r) in level:
                # 越上層越亮（頂端近白），下層深
                dark = rs.uniform(0.32, 0.46) + lv * 0.06
                light = rs.uniform(0.84, 0.95)
                puff(px, py, r, dark, light, rs.uniform(0.62, 0.88))

    # 整體柔化，雲的周圍再拉出扭曲的煙絲
    A = gaussian_filter(A, 1.1 * S)
    L = gaussian_filter(L, 0.9 * S)
    # 雲腳化進畫面底部的白霧
    A = A * (1 - smooth(H * 0.88, H * 1.0, ys))
    wx = (fbm(60, 50, 3) - 0.5) * 50
    wy = (fbm(55, 45, 3) - 0.5) * 30
    smoke_src = fbm(45, 30, 5)
    smoke = map_coordinates(smoke_src, [np.clip(ys + wy, 0, H - 1) * S, np.clip(xs + wx, 0, W - 1) * S], order=1)
    near = np.clip(gaussian_filter(A, 14 * S) * 2.2, 0, 1)
    wisp = smooth(0.52, 0.8, smoke) * near * 0.28 * (1 - A)
    L = (L * A + 0.78 * wisp) / np.maximum(A + wisp, 1e-5)
    A = np.clip(A + wisp, 0, 1) * (0.85 + 0.15 * edge_fine)

    OUT.mkdir(parents=True, exist_ok=True)
    for layer, arr in (('cloud-A', A), ('cloud-L', L)):
        rgba = np.zeros((PH, PW, 4), np.uint8)
        rgba[..., 3] = (np.clip(arr, 0, 1) * 255).astype(np.uint8)
        path = OUT / f'{name}-{layer}.webp'
        Image.fromarray(rgba, 'RGBA').save(path, 'WEBP', quality=80, alpha_quality=80, method=6)
        print(f'{path.name}: {path.stat().st_size // 1024} KB')


for scene, cfg in SCENES.items():
    paint(scene, **cfg)
