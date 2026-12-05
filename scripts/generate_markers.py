"""Generate printable A4 SVG goalpost markers with an undisturbed white margin."""

import argparse
import os
from pathlib import Path

import cv2


def marker_svg(marker_id: int, side: str) -> str:
    dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    image = cv2.aruco.generateImageMarker(dictionary, marker_id, 600)
    # DICT_4X4_50 has four data cells and one black border cell on each side.
    cells = 6
    rectangles = []
    for row in range(cells):
        for column in range(cells):
            if image[row * 100 + 50, column * 100 + 50] == 0:
                rectangles.append(f'<rect x="{45 + column * 20}" y="{69 + row * 20}" width="20" height="20"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="210mm" height="297mm" '
            f'viewBox="0 0 210 297"><rect width="210" height="297" fill="white"/>'
            f'<g fill="black" shape-rendering="crispEdges">{"".join(rectangles)}</g>'
            f'<text x="105" y="218" text-anchor="middle" font-size="7" '
            f'font-family="sans-serif">{side.upper()} GOALPOST · ID {marker_id} · DICT_4X4_50</text>'
            f'<text x="105" y="229" text-anchor="middle" font-size="5" '
            f'font-family="sans-serif">Print at 100% on A4. Keep white margin visible.</text></svg>')


def generate(directory: Path, left_id: int, right_id: int) -> list[Path]:
    if not 0 <= left_id < 50 or not 0 <= right_id < 50 or left_id == right_id:
        raise ValueError("Goal marker IDs must be distinct values from DICT_4X4_50")
    directory.mkdir(parents=True, exist_ok=True)
    paths = []
    for side, marker_id in (("left", left_id), ("right", right_id)):
        path = directory / f"goal_{side}_{marker_id}.svg"
        path.write_text(marker_svg(marker_id, side), encoding="utf-8")
        paths.append(path)
    return paths


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("app/static/markers"))
    parser.add_argument("--left-id", type=int, default=int(os.getenv("BLINDKICK_GOAL_LEFT_ID", "0")))
    parser.add_argument("--right-id", type=int, default=int(os.getenv("BLINDKICK_GOAL_RIGHT_ID", "1")))
    args = parser.parse_args()
    for path in generate(args.output, args.left_id, args.right_id):
        print(path)
