"""Download the default YOLO weights during the Vercel build."""

from pathlib import Path

from ultralytics import YOLO


def main():
    weights = Path("yolo11n.pt")
    YOLO(str(weights))
    if not weights.is_file():
        raise RuntimeError("YOLO weights were not available after the build")


if __name__ == "__main__":
    main()
