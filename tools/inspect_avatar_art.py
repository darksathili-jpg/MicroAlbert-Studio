"""Compose the neutral production portrait over the three contract backgrounds."""
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
BACKGROUND_CASES = (
    ("Noir", "#000000"),
    ("Blanc", "#ffffff"),
    ("Vert d’incrustation", "#00a84f"),
)
TILE_SIZE = 512


def main():
    with Image.open(ROOT / "assets" / "avatar" / "neutral.png") as image:
        portrait = image.resize((TILE_SIZE, TILE_SIZE), Image.Resampling.LANCZOS)
    montage = Image.new("RGB", (TILE_SIZE * len(BACKGROUND_CASES), TILE_SIZE + 28), "#202029")
    draw = ImageDraw.Draw(montage)
    for index, (label, color) in enumerate(BACKGROUND_CASES):
        tile = Image.new("RGBA", portrait.size, color)
        tile.alpha_composite(portrait)
        x = index * TILE_SIZE
        montage.paste(tile.convert("RGB"), (x, 28))
        draw.text((x + 12, 8), label, fill="#ffffff")
    montage.save(ROOT / "evidence" / "P1" / "neutral-backgrounds.png")


if __name__ == "__main__":
    main()
