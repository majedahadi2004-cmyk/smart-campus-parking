"""QR code for the driver page, written as qr.svg (sharp at any print size)."""
from pathlib import Path
import cv2

URL = "https://smart-campus-parking-topaz.vercel.app"
p = cv2.QRCodeEncoder.Params()
p.correction_level = cv2.QRCodeEncoder_CORRECT_LEVEL_Q  # survives scuffs and glare
img = cv2.QRCodeEncoder.create(p).encode(URL)  # 1 px per module, white quiet zone
h, w = img.shape
rects = "".join(f'<rect x="{x}" y="{y}" width="1" height="1"/>'
                for y in range(h) for x in range(w) if img[y, x] < 128)
Path(__file__).with_name("qr.svg").write_text(
    f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" shape-rendering="crispEdges">'
    f'<rect width="{w}" height="{h}" fill="#fff"/><g fill="#0c3324">{rects}</g></svg>', encoding="utf-8")
big = cv2.resize(img, (w * 12, h * 12), interpolation=cv2.INTER_NEAREST)
text, *_ = cv2.QRCodeDetector().detectAndDecode(big)
print(w, "modules; decodes to:", text)
