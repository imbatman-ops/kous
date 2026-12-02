#!/usr/bin/env python3
"""
Romantic ASCII rose bouquet animation  -  "I LOVE U ANOKHI"

Run in a dark terminal (best: 100x38 or larger, a 256-colour terminal):
    python3 rose_bouquet.py
Press Ctrl+C to exit.
"""
import math
import os
import random
import shutil
import sys
import time

random.seed(14)

# ----------------------------------------------------------------- layout --
LW, LH = 100, 38                      # logical layout grid (scaled to terminal)
ANCHOR = (50, 25)                     # where all stems meet

PAL = {                               # dark -> light, 256-colour codes
    "red":     [52, 88, 124, 160, 196, 203],
    "pink":    [89, 125, 162, 198, 205, 218],
    "magenta": [53, 90, 127, 164, 201, 207],
    "rose":    [52, 89, 125, 161, 197, 211],
}
# x, y, radius(rows), bloom delay(s), palette      (list order = draw order)
ROSES = [
    (50, 6, 5, 3.2, "pink"),
    (35, 9, 5, 4.6, "magenta"),
    (65, 9, 5, 5.2, "red"),
    (22, 13, 5, 6.2, "rose"),
    (78, 13, 5, 6.8, "pink"),
    (50, 11, 6, 0.6, "magenta"),
    (37, 16, 5, 1.9, "red"),
    (63, 16, 5, 2.5, "pink"),
    (14, 19, 4, 7.6, "magenta"),
    (86, 19, 4, 8.2, "rose"),
    (27, 20, 4, 7.0, "pink"),
    (73, 20, 4, 7.3, "red"),
    (50, 18, 5, 1.2, "rose"),
]
LEAVES = [(8, 16), (92, 16), (14, 24), (86, 24), (30, 4), (70, 4),
          (5, 9), (95, 9), (40, 23), (60, 23)]
LEAF = [" .-~-. ", "<=====>", " `-~-' "]
LEAF_COL = [34, 28, 22]
BOW = [" .--.   .--. ",
       "(  ♥ \\ / ♥  )",
       " `--( @ )--' ",
       "     /|\\     ",
       "    / | \\    "]

BLOOM_TIME = 4.5
MSG_START = 10.0
MSG_STEP = 0.13
MSG_WORDS = ["I", "LOVE", "U", "ANOKHI"]
SHIMMER = [196, 197, 198, 199, 200, 201, 207, 213, 219, 213, 207, 201, 200, 199, 198, 197]
HEART_PULSE = [88, 124, 160, 196, 203, 210, 217, 210, 203, 196, 160, 124]
TWINKLE = [53, 96, 139, 182, 225, 231]


def smooth(x):
    x = 0.0 if x < 0 else 1.0 if x > 1 else x
    return x * x * (3 - 2 * x)


def line(x0, y0, x1, y1):
    n = max(abs(x1 - x0), abs(y1 - y0))
    if n == 0:
        return [(x0, y0)]
    return [(round(x0 + (x1 - x0) * i / n), round(y0 + (y1 - y0) * i / n))
            for i in range(n + 1)]


# ----------------------------------------------------------------- canvas --
class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.clear()

    def clear(self):
        self.ch = [[" "] * self.w for _ in range(self.h)]
        self.co = [[0] * self.w for _ in range(self.h)]

    def put(self, x, y, c, col):
        if 0 <= x < self.w and 0 <= y < self.h and c != " ":
            self.ch[y][x] = c
            self.co[y][x] = col

    def render_rows(self):
        rows = []
        for y in range(self.h):
            out, last = [], -1
            chs, cos = self.ch[y], self.co[y]
            for x in range(self.w):
                c = chs[x]
                if c == " ":
                    out.append(" ")
                    continue
                col = cos[x]
                if col != last:
                    out.append(f"\x1b[1;38;5;{col - 1000}m" if col >= 1000
                               else f"\x1b[22;38;5;{col}m")
                    last = col
                out.append(c)
            rows.append("".join(out))
        return rows


# ------------------------------------------------------------------ scene --
class Scene:
    def __init__(self, cols, rows):
        self.W = min(cols - 1, 110)
        self.H = min(rows - 1, 44)
        self.unit = min(self.W / LW, self.H / LH)
        self.ox = (self.W - LW * self.unit) / 2
        self.oy = (self.H - LH * self.unit) / 2
        self.padl = " " * ((cols - self.W) // 2)
        self.padt = (rows - 1 - self.H) // 2
        self.cv = Canvas(self.W, self.H)
        u = self.unit

        self.ax, self.ay = self.T(*ANCHOR)
        self.roses = []
        for i, (x, y, R, d, p) in enumerate(ROSES):
            cx, cy = self.T(x, y)
            self.roses.append(dict(cx=cx, cy=cy, R=max(2.0, R * u), delay=d,
                                   pal=PAL[p], ph=i * 1.7))

        # message geometry
        spaced = "   ".join(" ".join(w) for w in MSG_WORDS) + "   ♥"
        self.msg = spaced
        self.mx = (self.W - len(spaced)) // 2
        self.my = min(self.H - 3, self.T(0, 35)[1])

        # twinkling stars
        self.stars = [(random.randrange(self.W), random.randrange(self.H),
                       random.uniform(0, 6.3), random.uniform(0.8, 2.4))
                      for _ in range(int(self.W * self.H / 45))]
        # baby's-breath filler behind the roses
        self.breath = []
        for _ in range(int(55 * u * u + 20)):
            a = random.uniform(0, 6.283)
            r = math.sqrt(random.random())
            bx, by = self.T(50 + math.cos(a) * 47 * r, 12 + math.sin(a) * 15 * r)
            self.breath.append((bx, by, random.choice("*.·'o"), random.uniform(0, 6.3)))
        # falling petals
        self.petals = [dict(x=random.uniform(0, self.W), y=random.uniform(0, self.H + 2),
                            vy=random.uniform(1.4, 3.4), amp=random.uniform(1.5, 5),
                            f=random.uniform(0.6, 1.6), ph=random.uniform(0, 6.3),
                            drift=random.uniform(-0.6, 0.9),
                            ch=random.choice(",\"~)(`'"), col=random.choice([162, 168, 175, 205, 211, 218, 198, 126]))
                       for _ in range(int(self.W * self.H / 130) + 8)]
        # floating hearts
        self.hearts = [dict(x=random.uniform(self.W * 0.08, self.W * 0.92),
                            y=random.uniform(0, self.H), vy=random.uniform(1.2, 2.8),
                            f=random.uniform(0.7, 1.7), ph=random.uniform(0, 6.3),
                            ch=random.choice("♥♥♥♡"))
                       for _ in range(14)]

    def T(self, x, y):
        return int(round(self.ox + x * self.unit)), int(round(self.oy + y * self.unit))

    # ---- pieces ----------------------------------------------------------
    def draw_stars(self, t):
        cv = self.cv
        for x, y, ph, sp in self.stars:
            b = (math.sin(t * sp + ph) + 1) / 2
            if b > 0.55:
                i = int((b - 0.55) / 0.45 * 5.99)
                cv.put(x, y, ".·+✦*✧"[min(5, i)], TWINKLE[i])

    def draw_breath(self, t):
        for x, y, c, ph in self.breath:
            col = 231 if math.sin(t * 1.3 + ph) > -0.3 else 225
            self.cv.put(x, y, c, col)

    def draw_stem(self, r, t):
        f = smooth((t - r["delay"] + 0.9) / 0.9)
        if f <= 0:
            return
        hx, hy = r["hx"], r["hy"]
        pts = line(self.ax, self.ay, hx, hy)
        n = max(1, int(len(pts) * f))
        dx, dy = hx - self.ax, hy - self.ay
        if abs(dx) <= abs(dy) * 0.35:
            c = "|"
        else:
            c = "/" if dx > 0 else "\\"
        for i, (x, y) in enumerate(pts[:n]):
            self.cv.put(x, y, c, (28, 34, 22)[i % 3])

    def draw_leaves(self, t):
        if t < 1.5:
            return
        k = smooth((t - 1.5) / 2)
        for i, (lx, ly) in enumerate(LEAVES):
            x, y = self.T(lx, ly)
            x += int(round(math.sin(t * 0.9 + i) * 0.8))
            for j, row in enumerate(LEAF):
                if k < 0.5 and j != 1:
                    continue
                for q, c in enumerate(row):
                    self.cv.put(x - 3 + q, y - 1 + j, c, LEAF_COL[j])

    def draw_wrapper(self, t):
        cv, u = self.cv, self.unit
        y0, y1 = self.T(0, 23)[1], self.T(0, 32)[1]
        cx = self.T(50, 0)[0]
        top_hw, bot_hw = 29 * u, 4 * u
        span = max(1, y1 - y0)
        for y in range(y0, y1 + 1):
            f = (y - y0) / span
            hw = top_hw + (bot_hw - top_hw) * f
            xl, xr = int(round(cx - hw)), int(round(cx + hw))
            for x in range(xl, xr + 1):
                if y == y0:
                    cv.put(x, y, "~" if (x + int(t * 3)) % 3 else "=", 218)
                elif x in (xl, xl + 1) or x in (xr, xr - 1):
                    cv.put(x, y, "\\" if x <= cx else "/", 218 if x in (xl, xr) else 175)
                elif (x + 2 * y) % 7 == 0:
                    cv.put(x, y, "♥", HEART_PULSE[int(t * 2 + x * 0.3) % len(HEART_PULSE)])
                else:
                    cv.put(x, y, "░", 90 if (x + y) % 2 else 54)

    def draw_bow(self, t):
        bx, by = self.T(50, 29)
        cols = [207, 201, 213, 177, 171]
        for j, row in enumerate(BOW):
            for q, c in enumerate(row):
                self.cv.put(bx - 6 + q, by - 2 + j, c, cols[j] if c != "♥" else 196)

    def draw_rose(self, r, t):
        cv = self.cv
        e = smooth((t - r["delay"]) / BLOOM_TIME)
        if t < r["delay"]:
            return
        cx, cy, ph, pal = r["hx"], r["hy"], r["ph"], r["pal"]
        Re = r["R"] * (0.30 + 0.70 * e) * (1 + 0.025 * math.sin(t * 2.1 + ph))
        Re = max(Re, 1.3)
        ry, rx = int(Re) + 1, int(Re * 2) + 2
        tight = 1.3 + 2.2 * e
        ripple = 0.10 * math.sin(t * 1.5 + ph)
        for dy in range(-ry, ry + 1):
            for dx in range(-rx, rx + 1):
                ex = dx * 0.5
                d = math.hypot(ex, dy) / Re
                if d > 1.0:
                    continue
                a = math.atan2(dy, ex)
                sp = (d * tight - a / 6.2831853 + ripple) % 1.0
                light = (-ex * 0.5 - dy) / Re
                v = 0.55 * (0.5 + 0.5 * light) + 0.25 * d + 0.25 * (1 - sp)
                idx = max(0, min(5, int(v * 5.2)))
                if d < 0.2:
                    ch, idx = "@", max(0, idx - 1)
                elif d > 0.9:
                    if abs(dy) > abs(ex) * 0.9:
                        ch = "_" if dy > 0 else "-"
                    else:
                        ch = "(" if ex < 0 else ")"
                    idx = min(5, idx + 1)
                elif sp < 0.16:
                    ch = ("-" if dy < 0 else "~") if abs(dy) > abs(ex) else (")" if ex > 0 else "(")
                    idx = min(5, idx + 2)
                else:
                    ch = "%" if d < 0.5 else "&" if d < 0.78 else "8"
                cv.put(cx + dx, cy + dy, ch, pal[idx])
        if e < 0.85:                                    # green calyx on buds
            by = cy + ry
            cv.put(cx - 1, by, "\\", 34)
            cv.put(cx, by, "V", 40)
            cv.put(cx + 1, by, "/", 34)
        age = t - r["delay"] - BLOOM_TIME           # sparkle burst when fully open
        if 0 < age < 1.2:
            rad = Re * (1.25 + age * 0.5)
            for k in range(10):
                an = k * 0.6283 + ph
                cv.put(cx + int(round(math.cos(an) * rad * 2)), cy + int(round(math.sin(an) * rad)),
                       "✦*"[k % 2], TWINKLE[5 - int(age * 4)] if age < 1.1 else 96)

    def draw_hearts(self, t):
        cv = self.cv
        span = self.H * 0.85
        for h in self.hearts:
            y = (h["y"] - h["vy"] * t) % span
            x = int(round(h["x"] + 2.2 * math.sin(t * h["f"] + h["ph"])))
            yy = int(y) + 1
            col = HEART_PULSE[int(t * 3 + h["ph"] * 2) % len(HEART_PULSE)]
            if y < 3:
                col = 89
            cv.put(x - 2, yy, "·", 53)                  # soft glow
            cv.put(x + 2, yy, "·", 53)
            cv.put(x, yy, h["ch"], col)

    def draw_petals(self, t):
        if t < 2.5:
            return
        cv = self.cv
        for p in self.petals:
            y = (p["y"] + p["vy"] * (t - 2.5)) % (self.H + 2) - 1
            x = (p["x"] + p["amp"] * math.sin(p["f"] * t + p["ph"]) + p["drift"] * t) % self.W
            cv.put(int(x), int(y), p["ch"], p["col"])

    def draw_message(self, t):
        cv = self.cv
        te = t - MSG_START
        if te < 0:
            return
        n = int(te / MSG_STEP)
        y, xs = self.my, self.mx
        L = len(self.msg)
        shown = min(n, L)
        for i, c in enumerate(self.msg[:shown]):
            if c == " ":
                continue
            age = te - i * MSG_STEP
            if age < 0.3:
                col = 1231
            elif age < 0.7:
                col = 1224
            else:
                col = 1000 + SHIMMER[int(i * 0.8 - t * 7) % len(SHIMMER)]
            if c == "♥":
                col = 1000 + HEART_PULSE[int(t * 5) % len(HEART_PULSE)]
            cv.put(xs + i, y, c, col)
        for i in range(shown):                          # glowing wave underline
            ch = "~" if math.sin(i * 0.5 - t * 4) > 0 else "-"
            cv.put(xs + i, y + 1, ch, [89, 125, 162, 198, 162, 125][int(i * 0.3 - t * 3) % 6])
            b = math.sin(t * 3 + i * 0.9)
            if b > 0.85:
                cv.put(xs + i, y - 1, "·", 175)
            elif b < -0.85:
                cv.put(xs + i, y + 2, "·", 175)
        if shown >= L:                                  # finishing flourish
            pulse = HEART_PULSE[int(t * 4) % len(HEART_PULSE)]
            cv.put(xs - 4, y, "♥", pulse)
            cv.put(xs + L + 3, y, "♥", pulse)
            cv.put(xs - 6, y, "✦" if int(t * 3) % 2 else "·", 213)
            cv.put(xs + L + 5, y, "✦" if int(t * 3) % 2 else "·", 213)

    # ---- frame -----------------------------------------------------------
    def frame(self, t):
        cv = self.cv
        cv.clear()
        self.draw_stars(t)
        self.draw_breath(t)
        for r in self.roses:                            # sway
            amp = 0.11 * max(0, self.ay - r["cy"])
            r["hx"] = int(round(r["cx"] + amp * math.sin(t * 1.15 + r["ph"])))
            r["hy"] = r["cy"] + int(round(0.35 * math.sin(t * 1.6 + r["ph"])))
        for r in self.roses:
            self.draw_stem(r, t)
        self.draw_leaves(t)
        self.draw_wrapper(t)
        for r in self.roses:
            self.draw_rose(r, t)
        self.draw_bow(t)
        self.draw_hearts(t)
        self.draw_petals(t)
        self.draw_message(t)
        rows = [self.padl + r for r in cv.render_rows()]
        return "\x1b[H" + "\n" * self.padt + "\n".join(rows)


# ------------------------------------------------------------------- main --
def main():
    if os.name == "nt":
        os.system("")                                   # enable ANSI on Windows
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    size = shutil.get_terminal_size((100, 40))
    if size.columns < 70 or size.lines < 24:
        print("Please enlarge your terminal to at least 70x24 (100x38 is ideal).")
        return
    out = sys.stdout
    out.write("\x1b[?1049h\x1b[?25l\x1b[48;5;16m\x1b[2J")
    scene, cur = Scene(*size), size
    t0 = time.perf_counter()
    nxt = t0
    try:
        while True:
            now = time.perf_counter()
            s = shutil.get_terminal_size((100, 40))
            if s != cur:
                cur = s
                if s.columns >= 70 and s.lines >= 24:
                    out.write("\x1b[48;5;16m\x1b[2J")
                    scene = Scene(*s)
            out.write(scene.frame(now - t0))
            out.flush()
            nxt += 1 / 30
            delay = nxt - time.perf_counter()
            if delay > 0:
                time.sleep(delay)
            else:
                nxt = time.perf_counter()
    except KeyboardInterrupt:
        pass
    finally:
        out.write("\x1b[0m\x1b[?25h\x1b[?1049l")
        out.flush()


if __name__ == "__main__":
    main()
