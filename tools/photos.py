"""Prepares the photos of the laboratory: python tools/photos.py FOLDER_WITH_THE_PHOTOS

The print on both housings (name and mark of the maker, numbers), the name of the maker on the screen of the telephone, the
advertisements on the telephone and two icons in its status bar are painted over.
Nothing else is changed, the lamps on the relays have their own colours. The photos themselves are not in the repository.
"""

from __future__ import annotations

import sys
from pathlib import Path

import cv2
import numpy as np

OUT = Path(__file__).parent.parent / "docs/assets/photos"
# In pixels of the photo, 1920 x 2560. labels: x0, y0, x1, y1 of the print. screen: four corners, clockwise from the top left.
PHOTOS = {
    "photo_04_powr2_wylaczony": (
        "off",
        [(188, 1077, 508, 1356), (686, 1073, 954, 1356)],
        [[(1086, 876), (1200, 882), (1200, 920), (1086, 916)], [(1129, 767), (1185, 764), (1185, 782), (1129, 787)]],
    ),
    "photo_05_powr2_wlaczony": (
        "powr2_on",
        [(196, 1100, 512, 1376), (684, 1095, 946, 1372)],
        [[(1066, 910), (1182, 914), (1182, 958), (1066, 954)], [(1110, 806), (1162, 803), (1162, 821), (1110, 825)]],
    ),
    "photo_07_dualr2_oba_kanaly": (
        "both_channels",
        [(354, 1092, 616, 1330), (780, 1089, 1006, 1330)],
        [[(1207, 931), (1627, 963), (1618, 1098), (1204, 1080)], [(1264, 847), (1310, 850), (1310, 866), (1264, 866)]],
    ),
    "photo_08_dualr2_kanal1": (
        "channel_1",
        [(226, 1024, 508, 1270), (688, 998, 924, 1250)],
        [[(1140, 830), (1592, 842), (1590, 978), (1138, 972)], [(1196, 739), (1245, 741), (1245, 759), (1196, 759)]],
    ),
    "photo_09_dualr2_kanal2": (
        "channel_2",
        [(242, 1007, 528, 1256), (710, 978, 958, 1232)],
        [[(1167, 805), (1624, 820), (1624, 954), (1167, 948)], [(1224, 714), (1274, 716), (1274, 734), (1224, 734)]],
    ),
    "photo_10_powr2_po_harmonogramie": (
        "after_schedule",
        [(176, 1490, 500, 1762), (680, 1443, 948, 1712)],
        [
            [(1158, 1316), (1272, 1312), (1274, 1352), (1160, 1354)],
            [(1191, 1219), (1241, 1220), (1241, 1234), (1191, 1237)],
        ],
    ),
}


def remove_print(im: np.ndarray, boxes: list[tuple[int, int, int, int]]) -> np.ndarray:
    """Everything darker than the housing inside a box is filled from its neighbours."""
    grey = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    ground = cv2.morphologyEx(cv2.medianBlur(grey, 5), cv2.MORPH_CLOSE, np.ones((41, 41), np.uint8))
    mask = np.zeros(grey.shape, np.uint8)
    for x0, y0, x1, y1 in boxes:
        dark = ground[y0:y1, x0:x1].astype(int) - grey[y0:y1, x0:x1] > 12
        mask[y0:y1, x0:x1] = dark.astype(np.uint8) * 255
    mask = cv2.dilate(mask, np.ones((7, 7), np.uint8))
    im = cv2.inpaint(im, mask, 5, cv2.INPAINT_TELEA)
    soft = cv2.GaussianBlur(im, (0, 0), 14)  # without this the filled places have blotches
    im[mask > 0] = soft[mask > 0]
    return im


def smooth(im: np.ndarray, corners: list[tuple[int, int]]) -> None:
    """A piece of the screen becomes a gradient between the colours just outside its four corners."""
    (tl, tr, br, bl), out = corners, 7
    near = (
        (tl, 20, -out),
        (tr, -45, -out),
        (bl, 20, out),
        (br, -45, out),
    )  # a little inside, the frame of the telephone is close
    colour = [
        np.median(im[y + dy - 3 : y + dy + 4, x + dx - 3 : x + dx + 4].reshape(-1, 3), 0) for (x, y), dx, dy in near
    ]
    h, w = 64, 256
    v, u = np.mgrid[0 : 1 : h * 1j, 0 : 1 : w * 1j][..., None]
    patch = ((1 - v) * ((1 - u) * colour[0] + u * colour[1]) + v * ((1 - u) * colour[2] + u * colour[3])).astype(
        np.uint8
    )
    m = cv2.getPerspectiveTransform(np.float32([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]]), np.float32(corners))
    size = im.shape[1], im.shape[0]
    mask = cv2.warpPerspective(np.full((h, w), 255, np.uint8), m, size) > 127
    im[mask] = cv2.warpPerspective(patch, m, size, borderMode=cv2.BORDER_REPLICATE)[mask]


def main(folder: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, (new, boxes, screens) in PHOTOS.items():
        im = remove_print(cv2.imread(str(Path(folder) / f"{name}.jpg")), boxes)
        for corners in screens:
            smooth(im, corners)
        rows = slice(1190, 2370) if new == "after_schedule" else slice(560, 1790)
        cv2.imwrite(str(OUT / f"{new}.jpg"), im[rows], [cv2.IMWRITE_JPEG_QUALITY, 88])


if __name__ == "__main__":
    main(sys.argv[1])
