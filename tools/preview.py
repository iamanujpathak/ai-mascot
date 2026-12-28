"""python tools/preview.py out.png [tool ...]: large pictures of a mascot, as the companion paints them. Needs Pillow."""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "companion"))
from busy_spark.player import Films, Painter, Picture  # noqa: E402
from PIL import Image  # noqa: E402

films, moments = Films(), [("idle", 3), ("wave", 6), ("thinking", 4), ("command", 25), ("waiting", 2), ("done", 9), ("sleep", 26)]
tools = sys.argv[2:] or list(films.data["cast"])
painter = Painter(films, 6)
left, width, height = 30 * 6, painter.width - 30 * 6 + 6, painter.height + 12
sheet = Image.new("RGB", (width * len(moments), height * len(tools)), "#1b1d21")
for row, tool in enumerate(tools):
    for column, (act, at) in enumerate(moments):
        pixels = painter.pixels(Picture(films.data["films"][tool][act][at], films.data["scarves"][(row * 3) % 8]))
        picture = Image.frombuffer("RGBA", (painter.width, painter.height), pixels, "raw", "BGRA", 0, 1).crop((left, 0, painter.width, painter.height))
        sheet.paste(picture, (column * width, row * height), picture)
sheet.save(sys.argv[1])
