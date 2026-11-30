from PIL import Image, ImageDraw
from pathlib import Path

im = Image.new("RGBA", (256, 256))
d = ImageDraw.Draw(im)
d.rounded_rectangle((8, 8, 248, 248), radius=48, fill="#2563eb")
d.rounded_rectangle((58, 48, 198, 216), radius=16, fill="white")
d.rounded_rectangle((94, 35, 162, 65), radius=10, fill="#93c5fd")
for y in (94, 135, 176):
    d.line([(77,y),(88,y+10),(105,y-10)], fill="#16a34a", width=9, joint="curve")
    d.rounded_rectangle((120,y-4,178,y+4), radius=4, fill="#64748b")
Path("assets").mkdir(exist_ok=True)
im.save("assets/daily_report.ico", sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
