"""畫首頁的水墨山水底圖（只在改畫面時手動執行，不在建置流程裡）。

    python3 scripts/paint-landscape.py

輸出 src/assets/landscape/*.webp：每張都是「只有透明度」的墨色遮罩（黑色＋alpha），
網頁用 CSS mask 疊上 --ink（墨）或 --paper（霧）的顏色，所以淺色、深色模式共用同一組圖。
座標用 1440 × 560 的畫面單位（和 Landscape.astro 的 SVG 一致），輸出放大 S 倍。
"""
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates

W, H, S = 1440, 560, 1.5
WATER = 440
PW, PH = int(W * S), int(H * S)
OUT = Path(__file__).resolve().parent.parent / 'src' / 'assets' / 'landscape'
rng = np.random.default_rng(20261207)

ys, xs = np.mgrid[0:PH, 0:PW].astype(np.float32) / S  # 每個像素對應的畫面座標


def noise(cell_x, cell_y, shear=0.0):
    """平滑雜訊，值域約 0–1；cell 是一格雜訊的大小（畫面單位）"""
    gw, gh = int(W / cell_x) + 4, int(H / cell_y) + 4
    grid = rng.random((gh, gw)).astype(np.float32)
    gy = ys / cell_y + 1
    gx = xs / cell_x + 1 + ys * shear / cell_x
    return map_coordinates(grid, [gy, gx], order=3, mode='wrap').clip(0, 1)


def fbm(cell_x, cell_y, octaves=4, shear=0.0):
    total, amp, norm = 0, 1.0, 0
    for _ in range(octaves):
        total = total + noise(cell_x, cell_y, shear) * amp
        norm += amp
        amp *= 0.5
        cell_x, cell_y = cell_x / 2, cell_y / 2
    return total / norm


def noise1d(cell, n=W + 1):
    pts = rng.random(int(n / cell) + 4)
    x = np.arange(n) / cell
    i = np.floor(x).astype(int)
    t = x - i
    t = t * t * (3 - 2 * t)
    return pts[i] * (1 - t) + pts[i + 1] * t


def smooth(a, b, v):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def ridge(peaks, base, rough=8, rough_cell=40):
    """山稜線 y(x)：基準線減去數個山峰（高斯形）再加一點起伏"""
    x = np.arange(W + 1, dtype=np.float32)
    y = np.full_like(x, base)
    for cx, height, width in peaks:
        y -= height * np.exp(-((x - cx) / width) ** 2)
    y += (noise1d(rough_cell) - 0.5) * rough + (noise1d(rough_cell / 4) - 0.5) * rough * 0.4
    return y


def mountain(top, bottom=WATER, decay=60, floor=0.18, edge=0.75, streak=0.5, mist=70, grain=1.0):
    """把稜線畫成一座水墨山：稜線上緣濃、往下暈開，帶皴筆紋理，底部融進霧裡"""
    ty = np.interp(xs, np.arange(W + 1), top)
    d = ys - ty
    edge_n = fbm(10, 10, 3)
    inside = smooth(-1.2, 1.2, d + (edge_n - 0.5) * 6)
    dens = floor + (1 - floor) * np.exp(-np.maximum(d, 0) / decay)
    tex = 0.55 + 0.45 * fbm(60, 60, 5) * grain + (1 - grain) * 0.2
    # 斜向的皴筆：短、粗細不一，只出現在一塊塊區域裡（不是整面下雨般的直線）
    cun = smooth(0.6, 0.9, fbm(7, 26, 3, shear=0.5)) * smooth(0.45, 0.7, fbm(90, 70, 2))
    a = dens * tex + cun * streak * np.exp(-np.maximum(d, 0) / (decay * 2.2))
    a = a + edge * np.exp(-np.maximum(d, 0) / 3.5) * (0.5 + 0.5 * edge_n)  # 稜線的筆觸
    fade = 1 - smooth(bottom - mist, bottom + 4, ys)
    return np.clip(a, 0, 1) * inside * fade


def over(*layers):
    out = np.zeros((PH, PW), np.float32)
    for a in layers:
        out = out + a * (1 - out)
    return out


def save(name, alpha):
    a = (np.clip(alpha, 0, 1) * 255).astype(np.uint8)
    rgba = np.zeros((PH, PW, 4), np.uint8)
    rgba[..., 3] = a
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f'{name}.webp'
    Image.fromarray(rgba, 'RGBA').save(path, 'WEBP', quality=72, alpha_quality=70, method=6)
    print(f'{path.name}: {path.stat().st_size // 1024} KB')
    return alpha


# 遠山：中間一座高峰（在文字和羅盤之間），兩側低緩，很淡
far = over(
    mountain(ridge([(705, 140, 62), (760, 118, 58), (645, 96, 78), (560, 64, 110), (860, 88, 100)], 330, 16, 30), decay=90, floor=0.2, edge=0.35, streak=0.3, mist=120),
    mountain(ridge([(240, 90, 160), (1180, 110, 170), (1400, 70, 120), (980, 60, 90)], 345, 12), decay=80, floor=0.25, edge=0.3, streak=0.2, mist=110) * 0.8,
)
save('far', far)

# 中山：層層山脊，帶皴紋
mid = over(
    mountain(ridge([(420, 95, 90), (520, 70, 70), (330, 60, 80)], 390, 10), decay=55, edge=0.6, streak=0.6, mist=70),
    mountain(ridge([(900, 100, 80), (1010, 80, 90), (800, 55, 70), (1120, 60, 80)], 400, 10), decay=55, edge=0.6, streak=0.6, mist=70),
)
save('mid', mid)

# 近岸：左岸山丘（竹林所在）與右岸山坡（水榭、老樹所在），濃墨
x = np.arange(W + 1, dtype=np.float32)
left_top = 440 - 190 * np.exp(-(np.abs(x - 120) / 230) ** 2.2) - 40 * np.exp(-((x - 330) / 90) ** 2) + (noise1d(30) - 0.5) * 10
left_top = np.where(x > 640, 470, left_top)
rise = np.clip((x - 1080) / 360, 0, 1)
right_top = 462 - 165 * rise ** 0.75 * (3 - 2 * rise) / 1.5 - 26 * np.exp(-((x - 1300) / 55) ** 2) + (noise1d(30) - 0.5) * 8 * rise
near = over(
    mountain(left_top, bottom=WATER + 8, decay=38, floor=0.3, edge=0.9, streak=0.8, mist=24),
    mountain(right_top, bottom=WATER + 8, decay=38, floor=0.3, edge=0.9, streak=0.8, mist=24),
)
# 水邊的小石頭
for cx, cy, rx, ry in [(560, 446, 26, 8), (610, 449, 12, 4), (1150, 447, 22, 7), (1105, 451, 9, 3)]:
    rock = smooth(1.0, 0.6, ((xs - cx) / rx) ** 2 + ((ys - cy) / ry) ** 2) * (ys < cy + 2)
    near = over(near, rock * (0.55 + 0.35 * fbm(6, 6, 2)))
save('near', near)

# 水面：山的倒影（上下翻轉、水平拉開晃動）＋一條條亮的水紋
src = over(mid * 0.7, near)
fy = 2 * WATER - ys
wob = (fbm(120, 3, 3) - 0.5) * 14
refl = map_coordinates(src, [np.clip(fy, 0, H - 1) * S, np.clip(xs + wob, 0, W - 1) * S], order=1)
refl = gaussian_filter(refl, (1.2 * S, 4 * S))
lines = smooth(0.62, 0.8, fbm(90, 2.2, 2))  # 水面反光
water = refl * 0.42 * (1 - lines * 0.85) * (ys > WATER) * (1 - smooth(WATER, H, ys) * 0.5)
water = water + (ys > WATER) * 0.05 * smooth(WATER, WATER + 30, ys)
save('water', water)

# 霧：橫向拉長的雲氣，分成山腰一層、水面一層
cloud = fbm(260, 34, 5)
fog_back = smooth(0.42, 0.72, cloud) * np.exp(-((ys - 360) / 48) ** 2)
fog_back = np.maximum(fog_back, 0.65 * np.exp(-((ys - 395) / 30) ** 2) * smooth(0.3, 0.6, fbm(200, 40, 3)))
save('fog-back', fog_back)
cloud2 = fbm(220, 28, 5)
fog_front = smooth(0.45, 0.75, cloud2) * np.exp(-((ys - 438) / 26) ** 2)
save('fog-front', fog_front)

# 整片雲霧：分成左右兩半，往下捲動時各自往兩側散開
veil = np.clip(0.45 + 0.7 * smooth(0.25, 0.72, fbm(300, 90, 5)), 0, 1) * smooth(-40, 160, ys)
save('fog-l', veil * (1 - smooth(0.4 * W, 0.62 * W, xs)))
save('fog-r', veil * smooth(0.38 * W, 0.6 * W, xs))
