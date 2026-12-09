from pathlib import Path
from PIL import Image, ImageDraw

files = sorted(Path("uploads/1").glob("*"), key=lambda p: p.stat().st_mtime, reverse=True)[:24]
cell_w, cell_h = 180, 210
cols = 6
rows = (len(files) + cols - 1) // cols
sheet = Image.new("RGB", (cols * cell_w, rows * cell_h), "white")
draw = ImageDraw.Draw(sheet)
for i, path in enumerate(files):
    try:
        im = Image.open(path).convert("RGB")
        im.thumbnail((165, 165))
    except Exception:
        continue
    x = (i % cols) * cell_w + 8
    y = (i // cols) * cell_h + 8
    sheet.paste(im, (x, y))
    draw.text((x, y + 170), path.name[:18], fill="black")
    draw.text((x, y + 186), str(i + 1), fill="red")
sheet.save(r"C:\Users\19082\Desktop\www\shots\uploads-sheet.jpg", quality=88)
print(len(files))
