"""A small house at dusk, drawn in pixels of 1995. What is lit and how the sky looks comes from the virtual home.

`House().draw(when, state, ...)` gives a picture of 512 x 250 pixels. The sky follows the height of the sun over Lublin,
every lamp is a light that falls off with the distance, in six steps with ordered dithering.
"""

from __future__ import annotations

import datetime as dt
import math

import numpy as np
from okna import BAYER
from PIL import Image, ImageDraw

from homerules import sun

W, H, GROUND = 512, 250, 176
LAT, LON = 51.2465, 22.5684
SKY = [  # height of the sun, colour at the top, colour at the horizon
    (-18, (6, 8, 34), (14, 20, 62)),
    (-12, (10, 14, 58), (34, 34, 96)),
    (-6, (26, 32, 100), (150, 84, 122)),
    (-1, (58, 74, 156), (250, 150, 92)),
    (3, (84, 124, 200), (252, 208, 144)),
    (12, (84, 148, 224), (176, 214, 244)),
]
AMBIENT = [
    (-18, (0.17, 0.19, 0.36)),
    (-8, (0.24, 0.25, 0.44)),
    (-2, (0.55, 0.46, 0.52)),
    (3, (0.92, 0.80, 0.68)),
    (12, (1.0, 1.0, 1.0)),
]
WARM = np.array([1.0, 0.80, 0.42])
LAMPS = {
    "porch": (238, 134, 124, 1.35),
    "garden": (418, 116, 142, 1.35),
    "stairs": (207, 131, 34, 0.6),
    "heater": (301, 146, 44, 0.45),
}
CAPYBARA = [
    "..................hh....",
    "................bbbbbbb.",
    "...bbbbbbbbbbbbbbbbkbbbb",
    "..bbbbbbbbbbbbbbbbbbbbbb",
    ".bbbbbbbbbbbbbbbbbbbbbkk",
    "bbbbbbbbbbbbbbbbbbbbbbbb",
    "bbbbbbbbbbbbbbbbbbbbbbbd",
    "bbbbbbbbbbbbbbbbbbddddd.",
    "dbbbbbbbbbbbbbbbbd......",
    ".ddddddddddddddddd......",
]


def _mix(table, x):
    if x <= table[0][0]:
        return [np.array(c, float) for c in table[0][1:]]
    for a, b in zip(table, table[1:], strict=False):
        if x <= b[0]:
            k = (x - a[0]) / (b[0] - a[0])
            return [np.array(p, float) * (1 - k) + np.array(q, float) * k for p, q in zip(a[1:], b[1:], strict=True)]
    return [np.array(c, float) for c in table[-1][1:]]


class House:
    def __init__(self):
        self.base, self.solid = self._base()
        yy, xx = np.mgrid[0:H, 0:W]
        self.dither = np.tile(BAYER, (H // 8 + 1, W // 8 + 1))[:H, :W]
        self.falloff = {}
        for n, (x, y, r, power) in LAMPS.items():
            f = np.clip(1 - np.hypot(xx - x, (yy - y) * 1.05) / r, 0, 1) ** 1.35
            self.falloff[n] = np.round(np.clip(f * 7 + self.dither * 0.9, 0, 7)) / 7 * power
        rng = np.random.default_rng(5)
        self.stars = [
            (int(x), int(y), int(p))
            for x, y, p in zip(
                rng.integers(4, W - 4, 90), rng.integers(4, 140, 90), rng.integers(0, 40, 90), strict=True
            )
        ]

    @staticmethod
    def _base():
        im = Image.new("RGB", (W, H), (255, 0, 255))
        d = ImageDraw.Draw(im)
        d.fontmode = "1"
        d.polygon(
            [
                (0, 150),
                (60, 138),
                (130, 150),
                (210, 136),
                (300, 152),
                (390, 134),
                (470, 148),
                (512, 140),
                (512, 200),
                (0, 200),
            ],
            fill=(98, 140, 128),
        )
        for x, r in ((22, 17), (58, 22), (92, 15), (148, 19), (372, 15), (504, 20)):
            d.rectangle([x - 2, 150, x + 2, 180], fill=(92, 66, 48))
            d.ellipse([x - r, 150 - r - 8, x + r, 150 + r - 8], fill=(66, 122, 76))
            d.ellipse([x - r + 4, 150 - r - 5, x + r - 8, 150 + r - 16], fill=(84, 144, 90))
        d.rectangle([0, GROUND, W, H], fill=(94, 152, 78))
        rng = np.random.default_rng(3)
        for x, y in zip(rng.integers(0, W, 420), rng.integers(GROUND + 2, H, 420), strict=True):
            d.line([(int(x), int(y)), (int(x), int(y) - 2)], fill=(116, 176, 92) if (x + y) % 3 else (74, 126, 66))
        d.polygon([(224, 192), (254, 192), (292, H), (196, H)], fill=(202, 188, 160))
        for y in range(198, H, 9):
            k = (y - 192) / (H - 192)
            d.line([(224 - 28 * k, y), (254 + 38 * k, y)], fill=(176, 162, 136))
        for x in range(0, 176, 11):  # fence
            d.polygon(
                [(x, 170), (x + 3, 166), (x + 6, 170), (x + 6, 190), (x, 190)],
                fill=(236, 232, 222),
                outline=(150, 146, 138),
            )
        d.rectangle([0, 174, 172, 176], fill=(222, 218, 208))
        d.rectangle([0, 183, 172, 185], fill=(222, 218, 208))
        # house
        d.rectangle([316, 48, 332, 84], fill=(168, 96, 78), outline=(96, 48, 40))
        d.rectangle([313, 44, 335, 49], fill=(190, 116, 96), outline=(96, 48, 40))
        d.rectangle([188, 96, 352, 191], fill=(232, 216, 184), outline=(120, 104, 84))
        for y in range(104, 190, 8):
            d.line([(189, y), (351, y)], fill=(218, 200, 166))
        d.polygon([(174, 100), (212, 56), (328, 56), (366, 100)], fill=(176, 74, 58), outline=(98, 38, 34))
        for i, y in enumerate(range(62, 100, 6)):
            k = (y - 56) / 44
            d.line([(212 - 38 * k + 1, y), (328 + 38 * k - 1, y)], fill=(142, 54, 46))
            for x in range(int(212 - 38 * k) + 4 + 5 * (i % 2), int(328 + 38 * k) - 2, 10):
                d.line([(x, y), (x, y + 5)], fill=(142, 54, 46))
        d.rectangle([188, 186, 352, 191], fill=(160, 150, 138))
        d.rectangle([222, 188, 256, 194], fill=(178, 168, 154), outline=(110, 102, 92))
        d.rectangle([225, 141, 253, 188], fill=(122, 72, 44), outline=(66, 36, 24))
        d.rectangle([229, 146, 249, 162], fill=(140, 86, 54), outline=(86, 48, 30))
        d.rectangle([229, 167, 249, 183], fill=(140, 86, 54), outline=(86, 48, 30))
        d.rectangle([247, 164, 249, 166], fill=(240, 200, 90))
        for x0, y0, x1, y1 in ((200, 112, 214, 150), (274, 124, 328, 164)):
            d.rectangle([x0 - 2, y0 - 2, x1 + 2, y1 + 2], fill=(250, 246, 236), outline=(120, 104, 84))
            d.rectangle([x0, y0, x1, y1], fill=(88, 112, 136))
        d.rectangle([232, 122, 244, 125], fill=(60, 60, 66))  # porch lamp
        d.rectangle([234, 126, 242, 135], fill=(150, 150, 140), outline=(60, 60, 66))
        d.rectangle([417, 118, 419, 196], fill=(66, 70, 78))  # garden lamp
        d.rectangle([413, 194, 423, 198], fill=(66, 70, 78))
        d.polygon([(410, 106), (426, 106), (423, 118), (413, 118)], fill=(150, 150, 140), outline=(60, 64, 72))
        d.polygon([(408, 106), (418, 99), (428, 106)], fill=(66, 70, 78))
        d.rectangle([436, 180, 482, 183], fill=(150, 98, 60), outline=(92, 58, 36))  # bench
        d.rectangle([438, 168, 480, 172], fill=(150, 98, 60), outline=(92, 58, 36))
        for x in (440, 477):
            d.rectangle([x, 172, x + 2, 194], fill=(92, 58, 36))
        d.rectangle([161, 172, 163, 196], fill=(110, 78, 52))  # letter box
        d.rectangle([155, 163, 171, 173], fill=(200, 54, 48), outline=(96, 24, 24))
        a = np.asarray(im).astype(float)
        return a, ~(a == (255, 0, 255)).all(-1)

    def draw(
        self, when: dt.datetime, state: dict[str, bool], tick: int = 0, people: list | None = None, door: bool = False
    ) -> Image.Image:
        """people: [("person" or "capybara", x, looks right, step)], x is the left edge of the figure."""
        height = sun.elevation(when, LAT, LON)
        top, low = _mix(SKY, height)
        rows = (np.arange(H) / GROUND).clip(0, 1)[:, None] ** 1.3
        sky = top * (1 - rows) + low * rows
        sky = np.repeat(sky[:, None], W, 1) + self.dither[..., None] * 12
        sky = np.round(sky / 10) * 10
        im = Image.fromarray(sky.clip(0, 255).astype(np.uint8))
        d = ImageDraw.Draw(im)
        self._sky_things(d, when, height, tick)
        base = self.base.copy()
        if door:
            base[142:188, 226:253] = (58, 40, 30)
            base[142:188, 226:231] = (122, 72, 44)
        light = np.ones((H, W, 1)) * _mix(AMBIENT, height)[0]
        for n, f in self.falloff.items():
            if state.get(n):
                light = light + f[..., None] * WARM
        out = np.asarray(im).astype(float)
        halo = sum((self.falloff[n] ** 2 for n in ("porch", "garden") if state.get(n)), np.zeros((H, W)))
        out = out + halo[..., None] * WARM * 60
        shown = (base * light.clip(0, 1.18)).clip(0, 255)
        out[self.solid] = shown[self.solid]
        im = Image.fromarray(out.clip(0, 255).astype(np.uint8))
        self._lamps(ImageDraw.Draw(im), state, tick, height)
        for kind, x, right, step in people or []:
            self._figure(im, kind, x, right, step, light, tick)
        return im

    def _sky_things(self, d, when, height, tick):
        if height < -5:
            for x, y, phase in self.stars:
                if height < -5 - phase / 6:
                    d.point((x, y), fill=(255, 255, 240) if (tick + phase) % 23 else (120, 130, 180))
            x, y = 458, 40
            d.ellipse([x - 11, y - 11, x + 11, y + 11], fill=(248, 240, 190))
            bg = d._image.getpixel((x + 18, y))
            d.ellipse([x - 5, y - 14, x + 15, y + 8], fill=bg)
        if height > -3:
            minute = when.hour * 60 + when.minute
            x = 400 - (minute - 720) * 0.62 if minute > 720 else 60 + minute * 0.2
            y = GROUND - 34 - height * 6.5
            colour = (255, 236, 140) if height > 8 else (255, 196, 84) if height > 2 else (250, 122, 62)
            d.ellipse([x - 12, y - 12, x + 12, y + 12], fill=colour)

    def _lamps(self, d, state, tick, height):
        if state.get("stairs"):
            d.rectangle([200, 112, 214, 150], fill=(255, 226, 120))
            for i in range(6):
                d.line([(200 + i * 2, 150 - i * 6), (214, 150 - i * 6)], fill=(214, 164, 70))
        d.line([(207, 112), (207, 150)], fill=(250, 246, 236) if height > -4 else (150, 146, 150))
        if state.get("heater"):
            d.rectangle([274, 124, 328, 164], fill=(238, 138, 62))
            for i in range(5):
                d.rectangle([286 + i * 7, 150, 289 + i * 7, 162], fill=(255, 214, 120))
            for i in range(5):
                x, y = 324 + 5 * math.sin((tick + i * 4) / 3) + i * 3, 36 - i * 8 - tick % 8
                r = 3 + i
                d.ellipse([x - r, y - r, x + r, y + r], fill=(196, 196, 204))
        d.line([(301, 124), (301, 164)], fill=(250, 246, 236) if height > -4 else (150, 146, 150))
        d.line([(274, 142), (328, 142)], fill=(250, 246, 236) if height > -4 else (150, 146, 150))
        if state.get("porch"):
            d.rectangle([234, 126, 242, 135], fill=(255, 250, 214), outline=(255, 224, 120))
        if state.get("garden"):
            d.polygon([(410, 106), (426, 106), (423, 118), (413, 118)], fill=(255, 250, 214), outline=(255, 224, 120))

    def _figure(self, im, kind, x, right, step, light, tick):
        foot = 208
        y = foot - (36 if kind == "person" else 14)
        w = 24 if kind == "capybara" else 18
        fig = Image.new("RGBA", (w, foot - y), (0, 0, 0, 0))
        d = ImageDraw.Draw(fig)
        if kind == "person":
            d.rectangle([5, 0, 12, 4], fill=(70, 44, 30))
            d.rectangle([5, 3, 12, 10], fill=(238, 190, 152))
            d.rectangle([4, 0, 6, 7], fill=(70, 44, 30))
            d.rectangle([11, 6, 13, 7], fill=(238, 190, 152))
            d.rectangle([4, 11, 13, 23], fill=(200, 48, 44))
            d.line([(13, 14), (16, 18)], fill=(200, 48, 44), width=2)
            a, b = ((5, 11), (3, 13), (6, 10), (4, 12))[step % 4]
            d.rectangle([a, 24, a + 2, 33], fill=(44, 60, 120))
            d.rectangle([b - 1, 24, b + 1, 33], fill=(36, 50, 104))
            d.rectangle([a, 34, a + 4, 35], fill=(40, 36, 36))
            d.rectangle([b - 1, 34, b + 3, 35], fill=(40, 36, 36))
            eye = (11, 5)
        else:
            for j, row in enumerate(CAPYBARA):
                for i, c in enumerate(row):
                    if c != ".":
                        d.point(
                            (i, j),
                            fill={"b": (176, 124, 72), "d": (142, 96, 54), "h": (120, 78, 44), "k": (40, 28, 22)}[c],
                        )
            legs = ((2, 6, 12, 15), (3, 5, 11, 16))[step % 2]
            for lx in legs:
                d.rectangle([lx, 9, lx + 1, 13], fill=(126, 84, 48))
            eye = (18, 2)
        if not right:
            fig, eye = fig.transpose(Image.FLIP_LEFT_RIGHT), (w - 1 - eye[0], eye[1])
        a = np.asarray(fig).astype(float)
        here = light[min(H - 1, y + 14), min(W - 1, max(0, x + 8))]
        a[..., :3] = (a[..., :3] * here.clip(0, 1.15)).clip(0, 255)
        im.paste(Image.fromarray(a.astype(np.uint8), "RGBA"), (x, y), fig)
        if here.max() < 0.4 and tick % 12 not in (5, 6):  # in the dark only the eyes are left
            ex, ey = x + eye[0], y + eye[1]
            e = ImageDraw.Draw(im)
            for o in ((-1, 0), (3, 0)) if kind == "person" else ((-1, 0), (2, 0)):
                e.rectangle([ex + o[0] - 1, ey - 1, ex + o[0], ey + 1], fill=(255, 255, 255))
                e.point((ex + o[0] - (0 if right else 1), ey), fill=(0, 0, 0))
