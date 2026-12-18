"""畫頁尾的水墨遠山與一道橫筆（只在改畫面時手動執行，不在建置流程裡）。

    python3 scripts/paint-footer.py

首頁從霧氣籠罩的湖面開始，頁尾用一抹淡淡的遠山收尾：山腳隱入霧裡，和頁尾的底色接在一起。
- footer-mountains-<模式>.webp：遠山（兩層：後面淡、前面稍濃，山腰橫著一帶雲）。
  寬 7.2 : 1；手機只看得到中間一段，所以主峰放在中間偏右。上方留了空，畫面裁掉一點天空也不會切到山頭。
- footer-stroke-<模式>.webp：分隔用的一道橫筆（起筆重、收筆輕，尾端帶飛白），取代原本的細線。
淺色、深色各一組，輸出到 src/assets/footer/。顏色和首頁山水一致（scripts/bake-landscape.py 的 far）。
"""
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates

OUT = Path(__file__).resolve().parent.parent / 'src' / 'assets' / 'footer'


def hexrgb(h):
    h = h.lstrip('#')
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32) / 255


def mix(a, b, t):
    return a * (1 - t) + b * t


THEMES = {
    'light': dict(mount=mix(hexrgb('#000000'), hexrgb('#3e5d78'), 0.38), o_mount=0.5, stroke=hexrgb('#000000'), o_stroke=0.36),
    'dark': dict(mount=mix(hexrgb('#eceff2'), hexrgb('#8fb0cc'), 0.3), o_mount=0.34, stroke=hexrgb('#eceff2'), o_stroke=0.3),
}


def smooth(a, b, v):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def save(path, color, a, quality=74):
    out = np.zeros(a.shape + (4,), np.uint8)
    out[..., :3] = (np.clip(color, 0, 1) * 255).astype(np.uint8)
    out[..., 3] = (np.clip(a, 0, 1) * 255).astype(np.uint8)
    Image.fromarray(out, 'RGBA').save(path, 'WEBP', quality=quality, alpha_quality=72, method=6)
    print(f'{path.name}: {out.shape[1]}×{out.shape[0]}, {path.stat().st_size // 1024} KB')


class Paper:
    """一張畫布：邏輯座標 W × H，實際像素放大 S 倍；附雜訊工具"""

    def __init__(self, W, H, S, seed):
        self.W, self.H, self.S = W, H, S
        self.PW, self.PH = int(W * S), int(H * S)
        self.rng = np.random.default_rng(seed)
        self.ys, self.xs = np.mgrid[0:self.PH, 0:self.PW].astype(np.float32) / S

    def noise(self, cx, cy, shear=0.0):
        grid = self.rng.random((int(self.H / cy) + 4, int(self.W / cx) + 4)).astype(np.float32)
        return map_coordinates(grid, [self.ys / cy + 1, self.xs / cx + 1 + self.ys * shear / cx], order=3, mode='wrap').clip(0, 1)

    def fbm(self, cx, cy, octaves=4, shear=0.0):
        total, amp, norm = 0, 1.0, 0
        for _ in range(octaves):
            total = total + self.noise(cx, cy, shear) * amp
            norm += amp
            amp *= 0.5
            cx, cy = cx / 2, cy / 2
        return total / norm

    def noise1d(self, cell):
        pts = self.rng.random(int((self.W + 1) / cell) + 4)
        x = np.arange(self.W + 1) / cell
        i = np.floor(x).astype(int)
        t = x - i
        t = t * t * (3 - 2 * t)
        return pts[i] * (1 - t) + pts[i + 1] * t


def over(*layers):
    out = np.zeros_like(layers[0])
    for a in layers:
        out = out + a * (1 - out)
    return out


# ---------- 遠山 ----------
P = Paper(W=1440, H=200, S=1.6, seed=20261218)
ys, xs = P.ys, P.xs


def ridge(peaks, base, rough):
    x = np.arange(P.W + 1, dtype=np.float32)
    y = np.full_like(x, base)
    for cx, h, w in peaks:
        y -= h * np.exp(-((x - cx) / w) ** 2)
    return y + (P.noise1d(36) - 0.5) * rough + (P.noise1d(8) - 0.5) * rough * 0.35


def mountain(top, decay, floor, edge, streak, fade_from, fade_to):
    """山形 top 以下上墨：稜線最濃、往下漸淡，帶披麻皴；fade_from → fade_to 之間隱入霧裡"""
    ty = np.interp(xs, np.arange(P.W + 1), top)
    d = ys - ty
    en = P.fbm(9, 9, 3)
    inside = smooth(-1.2, 1.2, d + (en - 0.5) * 5)
    dens = floor + (1 - floor) * np.exp(-np.maximum(d, 0) / decay)
    tex = 0.6 + 0.4 * P.fbm(50, 50, 5)
    cun = smooth(0.58, 0.88, P.fbm(4, 30, 3, shear=0.35)) * smooth(0.4, 0.7, P.fbm(80, 60, 2))
    a = dens * tex + cun * streak * np.exp(-np.maximum(d, 0) / (decay * 2))
    a = a + edge * np.exp(-np.maximum(d, 0) / 3) * (0.5 + 0.5 * en)
    return np.clip(a, 0, 1) * inside * (1 - smooth(fade_from, fade_to, ys + (P.fbm(120, 10, 3) - 0.5) * 24))


back = mountain(ridge([(90, 55, 200), (360, 70, 170), (760, 92, 210), (1120, 78, 220), (1400, 58, 160)], 150, 12),
                decay=60, floor=0.3, edge=0.25, streak=0.08, fade_from=88, fade_to=158)
front = mountain(ridge([(170, 38, 120), (470, 78, 105), (650, 118, 92), (805, 66, 78), (1010, 50, 130), (1255, 92, 118)], 168, 9),
                 decay=40, floor=0.2, edge=0.6, streak=0.18, fade_from=108, fade_to=176)
# 山腰一帶橫雲：把那一段的墨推淡
cloud = smooth(0.42, 0.72, P.fbm(150, 12, 3)) * np.exp(-((ys - 128) / 16) ** 2)
# 最下緣一定淡到全透明，接到頁尾底色時看不出圖的邊
mount = over(back * 0.5, front) * (1 - 0.75 * cloud) * (1 - smooth(P.H - 36, P.H - 6, ys))

# ---------- 一道橫筆 ----------
Q = Paper(W=1200, H=16, S=2, seed=7)
L = Q.W - 28
v = (Q.xs - 10) / L                       # 0 起筆 → 1 收筆
vc = np.clip(v, 0, 1)
cy = Q.H / 2 + 1.2 * np.sin(vc * np.pi * 1.3) - 0.8 * vc       # 微微起伏
hw = 0.5 * (8.5 * np.exp(-vc * 14) + 5.2 * (1 - vc) ** 0.55 + 1.4)  # 起筆一按，往後漸細
fiber = Q.rng.random((512, 512)).astype(np.float32)
jag = (map_coordinates(fiber, [np.mod(Q.xs * 0.6, 511), np.full_like(Q.xs, 40)], order=1) - 0.5) * 0.9
# 起筆：筆尖從左上斜切入紙、一按（頭部斜、略偏下），不是圓頭
hw = hw * smooth(-0.002, 0.016, v) ** 0.5
cy = cy + 1.6 * np.exp(-vc * 60) + (Q.xs - 10 - 12) * -0.06 * np.exp(-vc * 60)
s = np.abs(Q.ys - cy)
inside = smooth(hw + 0.6 + jag * 0.4, hw - 0.4 + jag * 0.4, s) * smooth(1.0, 0.97, v)
u = np.minimum(s / np.maximum(hw, 0.4), 1)
tone = (0.72 + 0.28 * u ** 2) * (1 + 0.5 * np.exp(-vc * 30))      # 兩側略濃，起筆處最濃
streak = map_coordinates(fiber, [np.mod((Q.ys - cy + 8) * 1.1, 511), np.mod(Q.xs / 70, 511)], order=1)
dry = 0.2 + 0.8 * smooth(0.35, 0.95, vc)                             # 越到收筆越乾，飛白越多
tone = tone * (1 - dry * smooth(0.4, 0.7, streak)) * (0.88 + 0.24 * (Q.fbm(30, 6, 3) - 0.5))
stroke = np.clip(tone, 0, 1) * inside

OUT.mkdir(parents=True, exist_ok=True)
for theme, t in THEMES.items():
    save(OUT / f'footer-mountains-{theme}.webp', np.broadcast_to(t['mount'], mount.shape + (3,)), mount * t['o_mount'])
    save(OUT / f'footer-stroke-{theme}.webp', np.broadcast_to(t['stroke'], stroke.shape + (3,)), stroke * t['o_stroke'], quality=80)
