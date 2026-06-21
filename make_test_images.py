"""Генерация тестовых референсов с заведомо известными доминирующими цветами
и разными пропорциями (для проверки masonry без обрезки)."""
import os
from PIL import Image, ImageDraw

OUT = os.path.join(os.path.dirname(__file__), "test_images")
os.makedirs(OUT, exist_ok=True)

# (имя, размер, основной цвет) — размеры разной высоты для masonry
specs = [
    ("red_tall.png",    (300, 520), (200, 40, 40)),
    ("green_wide.png",  (480, 240), (40, 170, 70)),
    ("blue_square.png", (360, 360), (45, 90, 210)),
    ("orange_tall.png", (320, 600), (230, 140, 40)),
    ("teal_wide.png",   (500, 300), (30, 160, 160)),
    ("purple_sq.png",   (340, 400), (150, 60, 200)),
]

for name, (w, h), col in specs:
    img = Image.new("RGB", (w, h), col)
    d = ImageDraw.Draw(img)
    # немного шума/деталей, но доминирующий цвет остаётся основным
    d.rectangle([w*0.1, h*0.1, w*0.4, h*0.3], fill=(255, 255, 255))
    d.ellipse([w*0.55, h*0.6, w*0.85, h*0.8], fill=(20, 20, 20))
    img.save(os.path.join(OUT, name))

print(f"Создано {len(specs)} картинок в {OUT}")
for name, _, _ in specs:
    print(" -", name)
