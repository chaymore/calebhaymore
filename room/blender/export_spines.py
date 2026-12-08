"""Writes the book spines for the bookshelf browser on /room.

    python room/blender/export_spines.py

Draws every book in library.READ with art.spine, stands it upright, and saves
public/room/spines/NNN.webp plus src/data/books.json (order, title, author, size).
Needs Pillow only, not Blender.
"""
import json, os, sys
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import art, library

ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(ROOT, "public", "room", "spines")
os.makedirs(OUT, exist_ok=True)
art.CACHE = os.path.join("/tmp", "room-spines")
SCALE = 1.55                       # the same enlargement the books get on the shelf
HEIGHT = 720                       # pixels for the tallest spine

books = []
for i, b in enumerate(library.READ):
    spec = {k: v for k, v in b.items() if k not in ("w", "h", "d")}
    w, h = b["w"] * SCALE, b["h"] * SCALE
    img = Image.open(art.spine(spec, w, h))                               # already upright: text runs top to bottom
    px_h = round(HEIGHT * b["h"] / 0.25)
    img = img.resize((max(12, round(img.width * px_h / img.height)), px_h), Image.LANCZOS)
    name = f"{i:03d}.webp"
    img.save(os.path.join(OUT, name), quality=86)
    title = " ".join(b.get("title", "").replace("|", " ").split())
    author = " ".join(b.get("author", "").replace("|", " ").replace("·", ".").split())
    books.append({"file": name, "title": title, "author": author, "width": img.width, "height": img.height})
json.dump(books, open(os.path.join(ROOT, "src", "data", "books.json"), "w"), indent=1, ensure_ascii=False)
print(len(books), "spines")
