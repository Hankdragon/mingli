"""畫首頁的水墨湖景（只在改畫面時手動執行，不在建置流程裡）。

    python3 scripts/paint-landscape.py

畫兩種構圖：wide（電腦，1440 × 810）和 tall（手機直拿，900 × 1600）。
每張都是「只有濃淡」的墨色遮罩（黑色＋alpha），輸出到 scripts/landscape-masks/<構圖>-<圖層>.webp；
再由 scripts/bake-landscape.py 依淺色、深色分別上色、合併成網頁用的圖。

筆觸的畫法：
- 竹竿一節一筆：兩側濃、中間淡，起筆收筆處較濃，帶飛白（乾筆拖出的白絲）；節上一道濃墨橫點。
- 竹葉一片一筆：起筆粗、收筆尖，每片濃淡不同，三五片聚成一叢下垂。
- 樹枝乾筆拖出，邊緣濃；葉子寬、有葉脈。
- 雲氣用扭曲的雜訊，邊緣積墨較濃，像墨在宣紙上暈開。
小船、落葉、漣漪、飛鳥是 Landscape.astro 裡的 SVG；落葉的起點要對得上這裡印出的枝頭位置。
"""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter, map_coordinates

# 遮罩是畫的原稿，放在 scripts/landscape-masks；網頁用的是 bake-landscape.py 上好色的圖
OUT = Path(__file__).resolve().parent / 'landscape-masks'

SCENES = {
    'wide': dict(
        W=1440, H=810, S=1.5, horizon=330,
        peaks=[(300, 70, 180), (620, 95, 150), (820, 60, 120), (1040, 85, 170), (1300, 55, 160)],
        back=[(150, 50, 200), (480, 70, 200), (900, 55, 220), (1200, 70, 200)],
        spit=(1020, 1440, 470),
        # 竹子：x、根部 y、頂端 y、粗細、傾斜；前兩根是前景（濃），後面是後景（淡）
        bamboo=[(78, 860, -40, 17, -14), (128, 860, 40, 13, 10), (170, 860, 170, 9, 22), (40, 860, 280, 8, -10), (210, 860, 330, 6, 30)],
        branch=[(1480, 60, 9), (1430, 88, 7.5), (1378, 124, 6), (1326, 164, 4.8), (1276, 200, 3.8), (1228, 234, 2.8), (1188, 258, 1.9), (1156, 274, 0.6)],
        pavilion=(1262, 470, 1.15), trees=(1140, 456, 1.1),
    ),
    'tall': dict(
        W=900, H=1600, S=1.2, horizon=470,
        peaks=[(160, 60, 130), (430, 110, 120), (560, 80, 90), (760, 70, 140)],
        back=[(80, 40, 140), (330, 60, 160), (680, 55, 170)],
        spit=(600, 900, 712),
        bamboo=[(90, 1640, -60, 22, -12), (150, 1650, 90, 16, 10), (200, 1640, 400, 11, 22), (46, 1650, 640, 9, -6), (240, 1650, 760, 7, 30)],
        branch=[(940, 220, 10), (890, 252, 8), (838, 290, 6.2), (788, 330, 4.8), (742, 368, 3.6), (702, 400, 2.6), (668, 426, 1.7), (644, 442, 0.6)],
        pavilion=(752, 712, 1.5), trees=(606, 706, 1.35),
    ),
}


def paint(name, W, H, S, horizon, peaks, back, spit, bamboo, branch, pavilion, trees):
    PW, PH = int(W * S), int(H * S)
    rng = np.random.default_rng(20261207)
    R = np.random.default_rng(7)  # 筆觸用的亂數（和雜訊分開，改筆觸不影響山形）
    ys, xs = np.mgrid[0:PH, 0:PW].astype(np.float32) / S

    # ---------- 雜訊 ----------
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
        Image.fromarray(rgba, 'RGBA').save(path, 'WEBP', quality=70, alpha_quality=66, method=6)
        print(f'{path.name}: {path.stat().st_size // 1024} KB')

    grain = fbm(3, 3, 2)  # 宣紙的細紋
    FIBER = R.random((512, 512)).astype(np.float32)  # 飛白用：沿筆勢拉長取樣

    # ---------- 筆觸 ----------
    def stamp(canvas, patch, x0, y0):
        """把一小塊濃淡（patch）疊到畫布上，墨疊墨會更濃"""
        h, w = patch.shape
        X0, Y0 = max(0, x0), max(0, y0)
        X1, Y1 = min(PW, x0 + w), min(PH, y0 + h)
        if X1 <= X0 or Y1 <= Y0:
            return
        sub = patch[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0]
        c = canvas[Y0:Y1, X0:X1]
        canvas[Y0:Y1, X0:X1] = c + sub * (1 - c)

    def box(xa, ya, xb, yb, pad):
        x0 = int((min(xa, xb) - pad) * S)
        y0 = int((min(ya, yb) - pad) * S)
        x1 = int((max(xa, xb) + pad) * S) + 2
        y1 = int((max(ya, yb) + pad) * S) + 2
        gy, gx = np.mgrid[y0:y1, x0:x1].astype(np.float32) / S
        return x0, y0, gx, gy

    def paper_at(x0, y0, shape):
        """取出這一塊位置的宣紙紋（超出畫布的部分補 0.5）"""
        out = np.full(shape, 0.5, np.float32)
        X0, Y0 = max(0, x0), max(0, y0)
        X1, Y1 = min(PW, x0 + shape[1]), min(PH, y0 + shape[0])
        if X1 > X0 and Y1 > Y0:
            out[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0] = grain[Y0:Y1, X0:X1]
        return out

    def stroke(canvas, p0, p1, w0, w1, ink=0.9, edge=0.45, ends=0.35, dry=0.5, rough=0.6, bend=0.0):
        """一筆：從 p0 拖到 p1，粗細 w0→w1；兩側（edge）與起收筆（ends）較濃，dry 是飛白的多寡"""
        (xa, ya), (xb, yb) = p0, p1
        L = max(float(np.hypot(xb - xa, yb - ya)), 1e-3)
        ux, uy = (xb - xa) / L, (yb - ya) / L
        x0, y0, gx, gy = box(xa, ya, xb, yb, max(w0, w1) + abs(bend) + 3)
        dx, dy = gx - xa, gy - ya
        v = (dx * ux + dy * uy) / L
        s = -dx * uy + dy * ux - bend * 4 * v * (1 - v)
        hw = (w0 + (w1 - w0) * np.clip(v, 0, 1)) / 2
        jag = (map_coordinates(FIBER, [np.mod(v * L * 0.35, 511), np.mod(np.sign(s) * 37 + 200, 511)], order=1) - 0.5) * rough
        u = np.abs(s) / np.maximum(hw, 0.3)
        soft = 0.6 / np.maximum(hw, 0.6)
        inside = smooth(1.0 + soft, 1.0 - soft, u - jag * 0.25)
        inside = inside * smooth(-0.6 / L, 0.4 / L, v) * smooth(1 + 0.6 / L, 1 - 0.4 / L, v)
        tone = ink * (1 - edge + edge * np.minimum(u, 1) ** 2.2) * (1 + ends * (np.exp(-np.clip(v, 0, 1) * L / 4) + np.exp(-(1 - np.clip(v, 0, 1)) * L / 6)))
        streak = map_coordinates(FIBER, [np.mod((s + 3) * 1.8 * S, 511), np.mod(v * L / 9, 511)], order=1)
        tone = tone * (1 - dry * smooth(0.5, 0.85, streak))
        tone = tone * (0.85 + 0.3 * (paper_at(x0, y0, gx.shape) - 0.5))
        stamp(canvas, np.clip(tone, 0, 1) * inside, x0, y0)

    def leaf(canvas, x, y, ang, L, wid, ink, curve=0.12, vein=0.0, flat=False):
        """一片葉子：起筆粗、收筆尖，略帶彎；ang 是角度（度，0 = 朝右，90 = 朝下）"""
        a = np.radians(ang)
        ca, sa = np.cos(a), np.sin(a)
        x0, y0, gx, gy = box(x, y, x + ca * L, y + sa * L, wid + L * abs(curve) + 3)
        dx, dy = gx - x, gy - y
        t = (dx * ca + dy * sa) / L
        s = -dx * sa + dy * ca - curve * L * t * t
        tc = np.clip(t, 0, 1)
        hw = wid * (tc ** 0.55) * (1 - tc) ** 0.85 / 0.37
        inside = smooth(hw + 0.7, hw - 0.5, np.abs(s)) * (t > 0) * (t < 1)
        if flat:  # 竹葉：一筆濃墨，起筆最濃、往葉尖略淡
            tone = ink * (1.1 - 0.35 * tc) * (0.9 + 0.2 * (paper_at(x0, y0, gx.shape) - 0.5))
        else:
            tone = ink * (1.05 - 0.3 * tc) * (0.85 + 0.25 * np.minimum(np.abs(s) / np.maximum(hw, 0.4), 1) ** 3)
        if vein:
            tone = tone * (1 - vein * np.exp(-(s / 0.7) ** 2) * (tc < 0.85))
        stamp(canvas, np.clip(tone, 0, 1) * inside, x0, y0)

    def poly(canvas, pts, ink, blur=0.5):
        """填一塊形狀（水榭的屋頂、欄杆），邊緣稍微毛一點"""
        xs_, ys_ = [p[0] for p in pts], [p[1] for p in pts]
        x0, y0 = int((min(xs_) - 3) * S), int((min(ys_) - 3) * S)
        w, h = int((max(xs_) - min(xs_) + 6) * S) + 2, int((max(ys_) - min(ys_) + 6) * S) + 2
        k = 4
        img = Image.new('L', (w * k, h * k), 0)
        ImageDraw.Draw(img).polygon([((px * S - x0) * k, (py * S - y0) * k) for px, py in pts], fill=255)
        m = np.asarray(img.resize((w, h), Image.LANCZOS), np.float32) / 255
        m = gaussian_filter(m, blur * S * 0.5)
        tex = 0.85 + 0.3 * (paper_at(x0, y0, m.shape) - 0.5)
        stamp(canvas, np.clip(m * ink * tex, 0, 1), x0, y0)

    # ---------- 遠山 ----------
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
        # 披麻皴：從稜線往下的長線條
        cun = smooth(0.58, 0.88, fbm(4, 30, 3, shear=0.35)) * smooth(0.4, 0.7, fbm(80, 60, 2))
        a = dens * tex + cun * streak * np.exp(-np.maximum(d, 0) / (decay * 2))
        a = a + edge * np.exp(-np.maximum(d, 0) / 3) * (0.5 + 0.5 * en)
        return np.clip(a, 0, 1) * inside * (1 - smooth(bottom - mist, bottom + 2, ys))

    far = over(
        mountain(ridge(back, horizon - 40, 14), horizon, decay=70, floor=0.3, edge=0.25, streak=0.2, mist=60) * 0.55,
        mountain(ridge(peaks, horizon, 10), horizon + 2, decay=45, floor=0.22, edge=0.6, streak=0.55, mist=26),
    )
    save('far', far)

    # ---------- 沙洲、水榭、岸邊樹 ----------
    x0s, x1s, sy = spit
    span = x1s - x0s
    lt = np.arange(W + 1, dtype=np.float32)
    rise = np.clip((lt - x0s) / (span * 0.35), 0, 1)
    top = sy + 8 - 22 * rise ** 0.7 * (1 + 0.25 * np.clip((lt - x0s - span * 0.5) / span, 0, 1)) + (noise1d(14) - 0.5) * 5
    top = np.where(lt < x0s, sy + 40, top)
    shore = mountain(top, sy + 16, decay=10, floor=0.35, edge=0.85, streak=0.6, mist=10)
    far_bank = smooth(0.4, 0.7, fbm(60, 4, 3)) * np.exp(-((ys - (horizon + 6)) / 4) ** 2) * 0.45
    canvas = over(shore, far_bank)

    # 岸邊的柳樹：樹幹、垂下的細枝、點點葉子
    tx, ty, ts = trees
    stroke(canvas, (tx, ty), (tx - 6 * ts, ty - 60 * ts), 5 * ts, 2.5 * ts, ink=0.8, dry=0.4, bend=4)
    stroke(canvas, (tx - 6 * ts, ty - 60 * ts), (tx - 26 * ts, ty - 92 * ts), 2.5 * ts, 1 * ts, ink=0.75, dry=0.3)
    stroke(canvas, (tx - 4 * ts, ty - 50 * ts), (tx + 24 * ts, ty - 84 * ts), 2.2 * ts, 0.8 * ts, ink=0.75, dry=0.3)
    for _ in range(56):
        a = R.uniform(-1.4, 1.2)
        sx = tx - 6 * ts + np.sin(a) * 48 * ts
        sy0 = ty - 92 * ts + (1 - np.cos(a)) * 30 * ts + R.uniform(-6, 6) * ts
        length = R.uniform(30, 64) * ts
        bend = R.uniform(-6, 6)
        stroke(canvas, (sx, sy0), (sx + bend, sy0 + length), 0.8 * ts, 0.3 * ts, ink=0.35, edge=0.1, dry=0.2, bend=bend * 0.5, rough=0.2)
        for j in range(6):
            f = (j + 1) / 7
            leaf(canvas, sx + bend * f, sy0 + length * f, 90 + R.uniform(-40, 40), R.uniform(4, 7) * ts, 1.1 * ts, ink=R.uniform(0.2, 0.5), curve=0.05)
    px_, py_, ps_ = pavilion

    # 水榭：翹角屋頂、柱子、欄杆、架在水上的平台與木樁，再加一個淡淡的倒影
    def pav(cv, flip=False, ink=1.0):
        def P(x, y):
            return (px_ + x * ps_, py_ + ((-y * 0.6 + 8) if flip else y) * ps_)
        top_edge = [(x, -92 + 36 * (abs(x) / 40) ** 0.62) if abs(x) <= 40 else (x, -56 - 5 * ((abs(x) - 40) / 22) ** 1.6) for x in np.linspace(-62, 62, 41)]
        bottom_edge = [(x, -54 - (4 * ((abs(x) - 44) / 18) ** 2 if abs(x) > 44 else 0)) for x in np.linspace(62, -62, 31)]
        poly(cv, [P(x, y) for x, y in top_edge + bottom_edge], 0.92 * ink)
        poly(cv, [P(-1.4, -92), P(1.4, -92), P(1.4, -101), P(-1.4, -101)], 0.9 * ink)
        poly(cv, [P(-46, -54), P(46, -54), P(46, -50), P(-46, -50)], 0.85 * ink)
        for x, wdt, k in ((-40, 3.4, 0.9), (37, 3.4, 0.9), (-14, 2.2, 0.5), (12, 2.2, 0.5)):
            poly(cv, [P(x, -50), P(x + wdt, -50), P(x + wdt, -12), P(x, -12)], k * ink)
        for y in (-22, -17):
            poly(cv, [P(-40, y), P(40, y), P(40, y + 1.4), P(-40, y + 1.4)], 0.8 * ink)
        for x in (-26, -8, 8, 26):
            poly(cv, [P(x, -22), P(x + 1.4, -22), P(x + 1.4, -12), P(x, -12)], 0.7 * ink)
        poly(cv, [P(-54, -12), P(66, -12), P(66, -8), P(-54, -8)], 0.9 * ink)
        for x in (-48, -14, 22, 58):
            poly(cv, [P(x, -8), P(x + 2.4, -8), P(x + 2.4, 4), P(x, 4)], 0.85 * ink)

    pav(canvas)
    refl = np.zeros_like(canvas)
    pav(refl, flip=True, ink=0.5)
    wob = (fbm(40, 2, 2) - 0.5) * 5
    refl = map_coordinates(refl, [ys * S, np.clip(xs + wob, 0, W - 1) * S], order=1) * (0.5 + 0.5 * smooth(0.4, 0.7, fbm(80, 3, 2)))
    canvas = over(canvas, refl * 0.35)
    save('shore', canvas)

    # ---------- 水面：遠山倒影＋橫拖的乾筆水紋（遠處短細、近處長粗） ----------
    wob = (fbm(110, 3, 3) - 0.5) * 12
    fy = 2 * horizon - ys
    rf = map_coordinates(far, [np.clip(fy, 0, H - 1) * S, np.clip(xs + wob, 0, W - 1) * S], order=1)
    rf = gaussian_filter(rf, (1.4 * S, 5 * S)) * (ys > horizon) * np.exp(-np.maximum(ys - horizon, 0) / 90)
    water = (rf * 0.5 + 0.04 * smooth(horizon, H, ys) * (ys > horizon)).astype(np.float32)
    for _ in range(int(W * (H - horizon) / 3200)):
        dep = R.random() ** 1.6
        y = horizon + 6 + dep * (H - horizon - 10)
        x = R.uniform(-40, W)
        L = 18 + dep * 220 * R.uniform(0.5, 1.2)
        w = 0.5 + dep * 2.6
        stroke(water, (x, y), (x + L, y + R.uniform(-1, 1)), w, w * 0.5, ink=R.uniform(0.12, 0.3) * (0.6 + 0.4 * dep), edge=0.1, ends=0.2, dry=0.65, rough=0.4)
    save('water', water)

    # ---------- 紙色的霧 ----------
    mist = smooth(0.4, 0.7, fbm(240, 30, 5)) * np.exp(-((ys - horizon - 10) / 34) ** 2)
    mist = np.maximum(mist, 0.8 * smooth(0.48, 0.78, fbm(300, 70, 5)) * smooth(horizon + 40, H, ys) * 0.7)
    save('mist', mist)

    # ---------- 墨色雲氣：一團團像墨滴進水裡暈開的雲 ----------
    # 每一團是壓扁的圓，邊緣用雜訊扭成捲曲的雲頭；上緣淡（留白透光）、下緣濃；
    # 團與團疊起來墨會加深，輪廓上再積一點墨，最後拉出幾縷淡淡的煙絲。
    warp = fbm(70, 45, 4)
    fine = fbm(16, 11, 3)
    wisp_src = fbm(150, 26, 5)
    lake = H - horizon

    warp2 = fbm(24, 18, 3)

    def ink_clouds(seed, banks, dens):
        """banks：一條條雲帶（中心 y、左端 x、長度、雲頭大小）。每條雲帶由一串雲頭連成，
        雲頭上緣捲曲、下緣平而淡，像山水畫裡橫在湖上的雲。"""
        rs = np.random.default_rng(seed)
        A = np.zeros((PH, PW), np.float32)
        for by, bx, blen, br in banks:
            x = bx
            while x < bx + blen:
                f = (x - bx) / blen
                r = br * rs.uniform(0.6, 1.15) * (0.55 + 0.45 * np.sin(np.pi * f))  # 兩端小、中間大
                rx, ry = r * rs.uniform(1.0, 1.5), r * rs.uniform(0.8, 1.15)
                cx, cy = x, by - r * 0.35 + rs.uniform(-0.3, 0.15) * br
                x += r * rs.uniform(0.4, 0.75)  # 雲頭彼此重疊，連成一片
                x0, y0p = max(0, int((cx - rx * 1.6) * S)), max(0, int((cy - ry * 1.6) * S))
                x1, y1p = min(PW, int((cx + rx * 1.6) * S)), min(PH, int((cy + ry * 2.6) * S))
                if x1 <= x0 or y1p <= y0p:
                    continue
                gx, gy = xs[y0p:y1p, x0:x1], ys[y0p:y1p, x0:x1]
                dx, dy = (gx - cx) / rx, (gy - cy) / ry
                dyy = np.where(dy > 0, dy * 0.45, dy)  # 下半部拉長、慢慢淡掉
                d = np.sqrt(dx * dx + dyy * dyy) + (warp[y0p:y1p, x0:x1] - 0.5) * 0.7 + (warp2[y0p:y1p, x0:x1] - 0.5) * 0.35
                core = smooth(1.0, 0.25, d)
                shade = 0.35 + 0.65 * smooth(-0.95, 0.5, dy)  # 雲頭上緣淡（留白透光）、裡面濃
                bottom = 1 - smooth(0.15, 1.5, dy)             # 雲底慢慢化進水氣
                a = core * shade * bottom * rs.uniform(0.3, 0.75) * dens
                sub = A[y0p:y1p, x0:x1]
                A[y0p:y1p, x0:x1] = sub + a * (1 - sub)
        # 輪廓積墨：濃淡變化最快的地方再加深一點，像墨在宣紙上暈開的水痕
        gy_, gx_ = np.gradient(gaussian_filter(A, 1.5 * S))
        rim = np.sqrt(gx_ ** 2 + gy_ ** 2) * S * 26
        A = np.clip(A * (0.72 + 0.28 * fine) + np.clip(rim, 0, 1) * 0.25 * (A > 0.03), 0, 1)
        # 煙絲：雲帶附近拉出幾縷橫向的淡煙
        near = gaussian_filter(A, 18 * S)
        wisps = smooth(0.55, 0.8, wisp_src) * np.clip(near * 3, 0, 1) * 0.3
        return np.clip(A + wisps * (1 - A), 0, 1) * (1 - 0.5 * smooth(H * 0.92, H, ys))

    def bands(seed, count, y0, y1, r0, r1):
        rs = np.random.default_rng(seed)
        out = []
        for i in range(count):
            t = (i + rs.uniform(0.1, 0.9)) / count  # 由遠到近
            y = y0 + t * (y1 - y0)
            length = W * rs.uniform(0.35, 0.75)
            x = rs.uniform(-0.25 * W, W - length * 0.6)
            out.append((y, x, length, r0 + t * (r1 - r0)))
        return out

    # 前景：大團雲帶、靠近畫面下方；中景：細長的雲帶、靠近湖心
    save('cloud-a', ink_clouds(11, bands(5, 4, horizon + lake * 0.55, H * 0.98, lake * 0.1, lake * 0.17), 0.85))
    save('cloud-b', ink_clouds(23, bands(9, 4, horizon + lake * 0.3, horizon + lake * 0.62, lake * 0.04, lake * 0.08), 0.7))

    # ---------- 籠罩湖面的霧：貼著水面一層層橫向的白霧，遠處（水平線一帶）最濃 ----------
    lt_ = np.clip((ys - horizon) / lake, -1, 1)
    haze = 0.18 + 0.22 * fbm(260, 60, 4)  # 整片薄霧
    haze = haze * smooth(-0.15, 0.05, lt_)  # 從水平線往下
    rs_h = np.random.default_rng(31)
    for band_t in (0.03, 0.17, 0.33, 0.5, 0.68, 0.86):
        thick = (0.035 + 0.06 * band_t) * rs_h.uniform(0.8, 1.3)
        y_c = band_t + rs_h.uniform(-0.03, 0.03)
        breakup = smooth(0.35, 0.7, fbm(rs_h.uniform(220, 380), 10 + 30 * band_t, 4))  # 霧帶斷斷續續
        band = np.exp(-((lt_ - y_c) / thick) ** 2) * breakup * (0.95 - 0.35 * band_t)
        haze = haze + band * (1 - haze)
    haze = haze * (1 - 0.6 * smooth(0.92, 1.0, ys / H))
    save('haze', np.clip(gaussian_filter(haze, 1.5 * S), 0, 1))

    # ---------- 竹子 ----------
    def bamboo_layer(stalks, scale):
        cv = np.zeros((PH, PW), np.float32)
        for (bx, base, topy, bw, lean), ink in stalks:
            height = base - topy
            nodes = max(4, round(height / (92 * scale)))
            seg = height / nodes

            def at(y):
                return bx + lean * (base - y) / height

            def cluster(x, y, side, count, size):
                """一叢竹葉：從同一點散開往下垂，濃淡、長短各不同"""
                for k in range(count):
                    a = (28 + k * 22 + R.uniform(-8, 8)) if side > 0 else (152 - k * 22 - R.uniform(-8, 8))
                    L = size * R.uniform(0.75, 1.15)
                    leaf(cv, x, y, a, L, L * 0.095, ink=ink * R.uniform(0.7, 1.05), curve=R.uniform(0.04, 0.14) * side, flat=True)

            for i in range(nodes):
                y0 = base - i * seg
                y1 = y0 - seg + 3.5
                w = bw * (1 - (i / nodes) * 0.4)
                stroke(cv, (at(y0), y0 - 1), (at(y1), y1), w, w * 0.96, ink=ink * 0.95, edge=0.4, ends=0.45, dry=0.5, rough=0.5)
                nx = at(y1)
                stroke(cv, (nx - w * 0.75, y1 + 0.5), (nx + w * 0.75, y1 + 0.5), w * 0.32, w * 0.26, ink=min(1, ink * 1.2), edge=0.2, ends=0.6, dry=0.15, bend=-1.2)
                if i < nodes * 0.25:
                    continue
                # 節上長出一兩根細枝，枝上兩處、枝梢一處長葉
                for _ in range(1 if R.random() < 0.55 else 2):
                    side = -1 if R.random() < 0.5 else 1
                    mx, my = nx + side * R.uniform(14, 26) * scale, y1 - R.uniform(10, 20) * scale
                    ex, ey = mx + side * R.uniform(14, 30) * scale, my - R.uniform(2, 14) * scale
                    stroke(cv, (nx, y1), (mx, my), 2.0 * scale, 1.4 * scale, ink=ink * 0.9, edge=0.1, dry=0.25)
                    stroke(cv, (mx, my), (ex, ey), 1.4 * scale, 0.6 * scale, ink=ink * 0.9, edge=0.1, dry=0.25)
                    size = 46 * scale
                    cluster(mx, my, side, int(R.integers(2, 4)), size * 0.85)
                    cluster(ex, ey, side, int(R.integers(3, 5)), size)
            tx_ = at(topy)
            for a in (30, 62, 96, 124, 152):
                L = 40 * scale * R.uniform(0.8, 1.1)
                leaf(cv, tx_, topy + 6, a + R.uniform(-8, 8), L, L * 0.095, ink=ink * R.uniform(0.75, 1.0), curve=0.1, flat=True)
        return cv

    bs = 1.35 if H > W else 1.0  # 直幅（手機）的竹子畫大一點
    save('bamboo', bamboo_layer([(b, 0.95 if i == 0 else 0.85) for i, b in enumerate(bamboo[:2])], bs))
    save('bamboo-back', bamboo_layer([(b, 0.5 - i * 0.06) for i, b in enumerate(bamboo[2:])], bs * 0.85))

    # ---------- 右上垂枝：乾筆的枝、帶葉脈的寬葉 ----------
    bl = 1.45 if H > W else 1.0  # 直幅（手機）的枝葉畫大一點
    wood = np.zeros((PH, PW), np.float32)
    leaves = np.zeros((PH, PW), np.float32)
    n = len(branch) - 1
    pts = [(x, y + np.sin(i / n * np.pi) * 14 - np.sin(i / n * np.pi * 2.2) * 6, w * bl) for i, (x, y, w) in enumerate(branch)]
    for (xa, ya, wa), (xb, yb, wb) in zip(pts, pts[1:]):
        stroke(wood, (xa, ya), (xb, yb), wa * 2.5, wb * 2.5, ink=0.92, edge=0.6, ends=0.15, dry=0.6, rough=0.9, bend=1.5)
    for i in range(1, len(pts) - 1):
        x, y, w = pts[i]
        dx, dy = -R.uniform(18, 42) * bl, R.uniform(14, 38) * bl
        stroke(wood, (x, y), (x + dx * 0.5, y + dy * 0.6), w * 0.9, w * 0.5, ink=0.8, dry=0.5, bend=2)
        stroke(wood, (x + dx * 0.5, y + dy * 0.6), (x + dx, y + dy), w * 0.5, 0.6, ink=0.75, dry=0.4)
        for k in range(3):
            leaf(leaves, x + dx, y + dy, 50 + k * 42 + R.uniform(-12, 12), R.uniform(28, 42) * bl, R.uniform(8, 10.5) * bl, ink=R.uniform(0.6, 0.95), curve=0.12, vein=0.55)
        leaf(leaves, x + dx * 0.5, y + dy * 0.6, R.uniform(140, 190), R.uniform(26, 34) * bl, 8 * bl, ink=R.uniform(0.55, 0.9), curve=0.1, vein=0.55)
        leaf(leaves, x, y, R.uniform(200, 250) if R.random() < 0.5 else R.uniform(20, 60), R.uniform(24, 32) * bl, 7.5 * bl, ink=R.uniform(0.5, 0.85), curve=0.1, vein=0.5)
    ex, ey, _ = pts[-1]
    leaf(leaves, ex, ey, 150, 30 * bl, 8.5 * bl, ink=0.8, vein=0.5)
    leaf(leaves, ex, ey, 105, 28 * bl, 8 * bl, ink=0.7, vein=0.5)
    save('branch', wood)
    save('branch-leaves', leaves)

    # ---------- 整片紙色雲霧（左右兩半），往下捲動時散開 ----------
    veil = np.clip(0.45 + 0.7 * smooth(0.25, 0.72, fbm(W / 5, H / 9, 5)), 0, 1)
    save('veil-l', veil * (1 - smooth(0.4 * W, 0.62 * W, xs)))
    save('veil-r', veil * smooth(0.38 * W, 0.6 * W, xs))

    print(name, 'branch points:', [(round(p[0]), round(p[1])) for p in pts])


for old in OUT.glob('*.webp'):
    old.unlink()
for scene, cfg in SCENES.items():
    paint(scene, **cfg)

# 宣紙紋理（一小塊，網頁上重複鋪滿）
r1 = np.random.default_rng(3).random((256, 256)).astype(np.float32)
r2 = np.random.default_rng(4).random((256, 256)).astype(np.float32)
paper = gaussian_filter(r1, 0.6, mode='wrap') * 0.6 + gaussian_filter(r2, (0.5, 4), mode='wrap') * 0.4
paper = np.clip((paper - paper.mean()) * 3 + 0.5, 0, 1)
rgba = np.zeros((256, 256, 4), np.uint8)
rgba[..., 3] = (paper * 255).astype(np.uint8)
Image.fromarray(rgba, 'RGBA').save(OUT / 'paper.webp', 'WEBP', quality=60, alpha_quality=60, method=6)
print('paper.webp:', (OUT / 'paper.webp').stat().st_size // 1024, 'KB')
