"""Pack card geometry in native output pixels. Never modify the chosen file."""
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageOps
from library_service import digest, no_links

# Canvas and solid card contour, measured separately for each material role.
_COVER = (1024, 512), ((48,49),(893,49),(976,197),(976,463),(131,463),(48,315))
_LARGE = (2048, 512), ((67,42),(1879,42),(1981,150),(1981,471),(248,471),(67,284))
_SMALL = (1024, 256), ((30,28),(937,28),(995,127),(995,227),(89,227),(30,127))
_OUTLINE = (512, 128), ((38,8),(442,8),(474,64),(474,120),(70,120),(38,64))
CARDS = {'songSelect': _COVER, 'songSelectHover': _COVER,
         'selected': _LARGE, 'selectedHover': _LARGE,
         'deselected': _SMALL, 'deselectedHover': _SMALL, 'outline': _OUTLINE}


def ratio(key):
    (w, h), _ = CARDS[key]
    return w // h


@dataclass(frozen=True)
class Frame:
    x: float = .5
    y: float = .5
    zoom: float = 1.

    def span(self, size, aspect):
        relative = size[0] / size[1] / aspect
        return min(1., 1 / relative) / self.zoom, min(1., relative) / self.zoom

    def moved(self, size, aspect, dx, dy, zoom=None):
        candidate = Frame(self.x + dx, self.y + dy,
                          self.zoom if zoom is None else max(1., min(8., zoom)))
        w, h = candidate.span(size, aspect)
        return Frame(max(w/2, min(1-w/2, candidate.x)),
                     max(h/2, min(1-h/2, candidate.y)), candidate.zoom)

    def box(self, size, aspect):
        w, h = self.span(size, aspect)
        return (max(0., self.x - w/2) * size[0], max(0., self.y - h/2) * size[1],
                min(1., self.x + w/2) * size[0], min(1., self.y + h/2) * size[1])


@dataclass(frozen=True)
class Crop:
    source: Path
    fingerprint: str
    frame: Frame
    shaped: bool


def load_source(path, expected=None, thumbnail=False):
    no_links(path)
    fingerprint = digest(path)
    if expected and fingerprint != expected:
        raise ValueError('源图已变更，请重新选择并裁剪。')
    with Image.open(path) as src:
        if src.width * src.height > 64_000_000:
            raise ValueError('图片超过 6400 万像素，请先缩小原图。')
        if thumbnail:
            src.draft('RGB', (1600, 1600))
        image = ImageOps.exif_transpose(src)
        if thumbnail:
            image.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
        return image.convert('RGBA'), fingerprint


@lru_cache(maxsize=8)
def mask(key, size):
    (w, h), points = CARDS[key]
    scale = 4 if size[0] < 1200 else 2
    sw, sh = size[0] * scale, size[1] * scale
    layer = Image.new('L', (sw, sh))
    ImageDraw.Draw(layer).polygon([(round(x*sw/w), round(y*sh/h)) for x,y in points], fill=255)
    return layer.resize(size, Image.Resampling.LANCZOS)


def render(source, key, frame, shaped, width=None):
    size = CARDS[key][0] if width is None else (width, width // ratio(key))
    crop = source.resize(size, Image.Resampling.LANCZOS if width is None else Image.Resampling.BILINEAR,
                         box=frame.box(source.size, ratio(key)))
    if shaped:
        crop.putalpha(ImageChops.multiply(crop.getchannel('A'), mask(key, size)))
    return crop


def save_crop(spec, key, target):
    image, _ = load_source(spec.source, spec.fingerprint)
    try:
        render(image, key, spec.frame, spec.shaped).save(target, 'PNG')
    finally:
        image.close()
