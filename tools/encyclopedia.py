"""Makes the pictures of Encyclopedia entries (api.encyclopedia of the Obsidian API) look like the game's: with the pale lines
of a screen over them and the band that rolls down.

    python encyclopedia.py --material mymod/encyclopedia --out res beast.png nest.png
    python encyclopedia.py --material mymod/encyclopedia --out res --page mymod.png beast.png

Writes <out>/encyclopedia.material and an <out>/enc_<name>.texture per picture, then prints the lines for "resources" in
obsidian.json and the define of each entry. Any size of picture works: it is cut around the middle to the shape the game draws
and scaled to 384 by 540 for an entry, 900 by 300 for a page (--page). Light the subject from above on a dark, plain
background and leave out text, as the game's pictures do. Needs Pillow, and Obsidian API 1.63 where the mod runs, which
brings the texture of the lines.
"""
import argparse
import struct
from pathlib import Path

from PIL import Image, ImageOps

BOOT = "9cf71054ea26dddf"
LINES = "obsidian/encyclopedia/lines"
# A gui material as the game compiles it: the shader of the game's own pictures there, the two textures it takes, and the numbers
# the game gives it (strength of the lines, how often they repeat, how fast they roll).
VERSION, SHADER, PICTURE_MAP, LINES_MAP, VARIABLE = 10, 0xe126fc82, 0x3aa8b87e, 0x7c543e59, 0x46f80ade
NUMBERS = ((0, 0x4d392d3e, 0), (1, 0x79956613, 4), (1, 0xa6b35223, 12))
VALUES = (1.5, 0, 1.13, 0, -.05)
SIZES = {False: (384, 540), True: (900, 300)}


def murmur64(text):
    """The number the game knows a resource name by."""
    data, m, mask = text.encode(), 0xc6a4a7935bd1e995, (1 << 64) - 1
    h, whole = (len(data) * m) & mask, len(data) & ~7
    for (k,) in struct.iter_unpack("<Q", data[:whole]):
        k = (k * m) & mask
        h = ((h ^ (((k ^ (k >> 47)) * m) & mask)) * m) & mask
    if data[whole:]:
        h = ((h ^ int.from_bytes(data[whole:], "little")) * m) & mask
    h = ((h ^ (h >> 47)) * m) & mask
    return h ^ (h >> 47)


def texture(image):
    """An RGBA picture as the game compiles its menu pictures: a DDS file, uncompressed, with every mip."""
    w, h = image.size
    mips = []
    while True:
        r, g, b, a = image.split()
        mips.append(Image.merge("RGBA", (b, g, r, a)).tobytes())
        if image.size == (1, 1):
            break
        image = image.resize((max(1, image.width // 2), max(1, image.height // 2)), Image.BOX)
    header = bytearray(128)
    header[:4] = b"DDS "
    struct.pack_into("<7I", header, 4, 124, 0x0002100f, h, w, w * 4, 0, len(mips))
    header[60:64], header[68:72] = b"UVER", b"NVTT"
    struct.pack_into("<I", header, 72, 0x00020100)
    struct.pack_into("<8I", header, 76, 32, 0x41, 0, 32, 0x00ff0000, 0x0000ff00, 0x000000ff, 0xff000000)
    struct.pack_into("<I", header, 108, 0x00401008)
    return bytes(header) + b"".join(mips) + bytes(4)


def material(pictures):
    """The material that holds the pictures, given as (name to draw it by, its texture's name)."""
    out = struct.pack("<2I", VERSION, len(pictures))
    for name, tex in pictures:
        out += struct.pack("<4I", murmur64(name) >> 32, SHADER, 0, 0)
        out += struct.pack("<2IQIQ", 2, PICTURE_MAP, murmur64(tex), LINES_MAP, murmur64(LINES)) + struct.pack("<3I", 1, VARIABLE, 0)
        out += struct.pack("<I", len(NUMBERS)) + b"".join(struct.pack("<4I", kind, 0, number, at) for kind, number, at in NUMBERS)
        out += struct.pack("<I5f", 4 * len(VALUES), *VALUES)
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("entries", nargs="*", type=Path, help="pictures of entries")
    p.add_argument("--page", action="append", default=[], type=Path, help="a picture of a page of the first list")
    p.add_argument("--material", required=True, help="the material's resource name, such as mymod/encyclopedia")
    p.add_argument("--out", required=True, type=Path, help="the folder of the mod's resources")
    a = p.parse_args()
    if not a.entries and not a.page:
        p.error("no pictures")
    a.out.mkdir(parents=True, exist_ok=True)
    prefix, made, lines = a.material.split("/")[0], [], []
    for path, page in [(f, False) for f in a.entries] + [(f, True) for f in a.page]:
        image = ImageOps.fit(Image.open(path).convert("RGBA"), SIZES[page], Image.LANCZOS)
        name, tex, file = f"{prefix}_enc_{path.stem}", f"{a.material}/{path.stem}", f"enc_{path.stem}.texture"
        (a.out / file).write_bytes(texture(image))
        made.append((name, tex))
        lines.append(f'{{ "type": "texture", "name": "{tex}", "bundle": "{BOOT}", "data": "{a.out.name}/{file}" }}')
    (a.out / "encyclopedia.material").write_bytes(material(made))
    lines.insert(0, f'{{ "type": "material", "name": "{a.material}", "bundle": "{BOOT}", "data": "{a.out.name}/encyclopedia.material" }}')
    print("resources:\n  " + ",\n  ".join(lines) + "\ndefine:")
    for name, _ in made:
        print(f'  picture = "{name}", picture_material = "{a.material}"')


if __name__ == "__main__":
    main()
