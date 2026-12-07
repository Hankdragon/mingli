"""畫湖上的煙霧（只在改畫面時手動執行，不在建置流程裡）。

    python3 scripts/paint-clouds.py && python3 scripts/bake-landscape.py

像水墨畫裡的煙嵐：半透明、一層疊一層的灰色煙霧，上緣淡而捲、下緣化開，裡面有濃淡流動的紋理。
霧帶左右交錯：一條從左邊伸進來、下一條從右邊伸進來，由遠（細、淡、靠近遠山）到近（寬、濃、靠近畫面下方）。
往下捲時，左邊的霧往左、右邊的霧往右散開，近處的散得快、遠處的散得慢。

輸出到 scripts/landscape-masks/：每一組霧兩張遮罩
- <構圖>-fog-<組>-A：濃淡（蓋住多少）
- <構圖>-fog-<組>-L：明暗（0 = 濃墨、1 = 紙白）
組：lf（左、遠）、ln（左、近）、rf（右、遠）、rn（右、近）
"""
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates

OUT = Path(__file__).resolve().parent / 'landscape-masks'

# 霧帶：(組, 中心 y, 厚度, 伸到畫面的哪裡 0–1, 濃度)。左邊的霧從左緣伸到這個比例，右邊的從右緣伸到這個比例
SCENES = {
    'wide': dict(W=1440, H=810, S=1.2, horizon=330, bands=[
        ('lf', 380, 80, 0.55, 0.7), ('rf', 460, 120, 0.52, 0.8), ('lf', 560, 160, 0.62, 0.88),
        ('rf', 650, 180, 0.6, 0.9), ('ln', 740, 220, 0.68, 0.95), ('rn', 820, 240, 0.66, 1.0),
    ]),
    'tall': dict(W=900, H=1600, S=1.0, horizon=470, bands=[
        ('lf', 540, 110, 0.62, 0.7), ('rf', 740, 190, 0.58, 0.8), ('lf', 960, 240, 0.7, 0.88),
        ('rf', 1180, 280, 0.68, 0.92), ('ln', 1400, 320, 0.78, 0.95), ('rn', 1600, 340, 0.75, 1.0),
    ]),
}


def paint(name, W, H, S, horizon, bands):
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

    def warp(field, ax, ay):
        return map_coordinates(field, [np.clip(ys + ay, 0, H - 1) * S, np.clip(xs + ax, 0, W - 1) * S], order=1)

    def smooth(a, b, v):
        t = np.clip((v - a) / (b - a), 0, 1)
        return t * t * (3 - 2 * t)

    # 煙的紋理：雜訊扭兩次，像墨在水裡化開的流動感
    base = fbm(120, 105, 6)  # 接近等比例，煙團往上翻湧而不是一條條橫紋
    q1x, q1y = (fbm(220, 140, 4) - 0.5) * 140, (fbm(200, 120, 4) - 0.5) * 70
    r1 = warp(base, q1x, q1y)
    q2x, q2y = (fbm(90, 60, 4) - 0.5) * 60, (fbm(80, 55, 4) - 0.5) * 30
    smoke = warp(r1, q2x, q2y)
    smoke = (smoke - smoke.min()) / (smoke.max() - smoke.min())
    edge = fbm(60, 40, 4)        # 霧帶上緣的起伏
    tone = fbm(70, 50, 4)        # 霧裡的濃淡
    fine = fbm(12, 9, 3)

    groups = {}
    for g, yc, th, reach, dens in bands:
        left = g[0] == 'l'
        # 橫向：從自己那一側伸進來，伸到 reach 的地方慢慢淡掉
        u = xs / W if left else 1 - xs / W
        horiz = 1 - smooth(reach * 0.55, reach + 0.12, u + (edge - 0.5) * 0.25)
        # 縱向：上緣捲曲（被雜訊推高推低），下緣化開
        top = yc - th * (0.55 + 1.1 * (edge - 0.5) + 0.7 * (smoke - 0.5))  # 上緣高低起伏大，像煙團往上冒
        vert = smooth(top - th * 0.15, top + th * 0.35, ys) * (1 - smooth(yc + th * 0.1, yc + th * 0.9, ys))
        env = horiz * vert
        a = env * smooth(0.1, 0.62, smoke * 0.7 + env * 0.4) * dens
        # 明暗：上緣淡（透光），中段較深，裡面有流動的濃淡
        lum = 0.5 + 0.34 * (1 - smooth(top, top + th * 0.8, ys)) + (tone - 0.5) * 0.4 + (smoke - 0.5) * 0.3
        lum = np.clip(lum, 0.25, 0.98)
        A, L = groups.setdefault(g, (np.zeros((PH, PW), np.float32), np.ones((PH, PW), np.float32)))
        na = a + A * (1 - a)
        L[:] = (lum * a + L * A * (1 - a)) / np.maximum(na, 1e-5)
        A[:] = na

    OUT.mkdir(parents=True, exist_ok=True)
    for g, (A, L) in groups.items():
        A = gaussian_filter(A, 1.6 * S) * (0.88 + 0.12 * fine)
        A = A * (1 - smooth(H * 0.9, H * 1.0, ys) * 0.5)
        L = gaussian_filter(L, 1.2 * S)
        for layer, arr in (('A', A), ('L', L)):
            rgba = np.zeros((PH, PW, 4), np.uint8)
            rgba[..., 3] = (np.clip(arr, 0, 1) * 255).astype(np.uint8)
            path = OUT / f'{name}-fog-{g}-{layer}.webp'
            Image.fromarray(rgba, 'RGBA').save(path, 'WEBP', quality=80, alpha_quality=80, method=6)
            print(f'{path.name}: {path.stat().st_size // 1024} KB')


for scene, cfg in SCENES.items():
    paint(scene, **cfg)
