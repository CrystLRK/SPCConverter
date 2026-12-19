"""Pack card geometry in native output pixels. Never modify the chosen file."""
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageOps, ImageFilter, ImageStat
from library_service import digest, no_links

# Canvas and solid card contour, measured separately for each material role.
_COVER = (1024, 512), ((48,49),(893,49),(976,197),(976,463),(131,463),(48,315))
_LARGE = (2048, 512), ((67,42),(1879,42),(1981,150),(1981,471),(248,471),(67,284))
_SMALL = (1024, 256), ((30,28),(937,28),(995,127),(995,227),(89,227),(30,127))
_OUTLINE = (512, 128), ((38,8),(442,8),(474,64),(474,120),(70,120),(38,64))
CARDS = {'songSelect': _COVER, 'songSelectHover': _COVER,
         'selected': _LARGE, 'selectedHover': _LARGE,
         'deselected': _SMALL, 'deselectedHover': _SMALL, 'outline': _OUTLINE,
         'backingImage': ((2048, 1024), None)}


def ratio(key):
    if key in ('selected', 'selectedHover'):
        return 92 / 37
    if key == 'backingImage':
        return 72 / 31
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
    dark: float = 1.
    blur: float = 1.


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
    if key == 'backingImage':
        # The backing is a separate rectangle with a faint halo, never the banner mask.
        layer = Image.new('L', size)
        ImageDraw.Draw(layer).rectangle((round(57*size[0]/w), round(67*size[1]/h),
            round(1991*size[0]/w)-1, round(958*size[1]/h)-1), fill=255)
        halo = layer.filter(ImageFilter.GaussianBlur(16*size[0]/w)).point(lambda v: v*.4)
        return ImageChops.lighter(layer, halo)
    scale = 4 if size[0] < 1200 else 2
    sw, sh = size[0] * scale, size[1] * scale
    layer = Image.new('L', (sw, sh))
    ImageDraw.Draw(layer).polygon([(round(x*sw/w), round(y*sh/h)) for x,y in points], fill=255)
    return layer.resize(size, Image.Resampling.LANCZOS)


def backing_effects(image, dark, blur):
    if dark == blur == 0:
        return image
    # Estimate in display space at a fixed width. Two sample pixels correspond
    # to eight pixels of the 2048-wide stock textures.
    sample = image.resize((512, 220), Image.Resampling.BILINEAR)
    lum = sample.convert('RGB').convert('L', (.2126, .7152, .0722, 0))
    alpha = sample.getchannel('A')
    solid = alpha.point(lambda a: 255 if a > 220 else 0)
    if not solid.getbbox():
        solid = alpha.point(lambda a: 255 if a else 0)
    if not solid.getbbox():
        return image
    mean = ImageStat.Stat(lum, solid).mean[0]
    gain = min(1., 19.9 / max(1., mean))
    if blur:
        left, right = (0,0,510,220), (2,0,512,220)
        valid = ImageChops.darker(solid.crop(left), solid.crop(right))
        lo, hi = 0., 12.
        if valid.getbbox():
            for _ in range(6):
                mid = (lo + hi) / 2
                smooth = lum.filter(ImageFilter.GaussianBlur(mid))
                diff = ImageChops.difference(smooth.crop(left), smooth.crop(right))
                if ImageStat.Stat(diff, valid).rms[0] * gain > 1.48:
                    lo = mid
                else:
                    hi = mid
        if lo:
            original_alpha = image.getchannel('A')
            radius = lo * blur * image.width / 512
            # Premultiply to prevent transparent pixel colors bleeding into the edge.
            image = image.convert('RGBa').filter(ImageFilter.GaussianBlur(
                (radius, radius * ratio('backingImage') * image.height / image.width))).convert('RGBA')
            image.putalpha(original_alpha)
    if dark:
        table = [round(v * gain**dark) for v in range(256)]
        image = image.point(table*3 + list(range(256)))
    return image


def render(source, key, frame, shaped, width=None, dark=1., blur=1.):
    size = CARDS[key][0] if width is None else (width, max(1, round(width / ratio(key))))
    crop = source.resize(size, Image.Resampling.LANCZOS if width is None else Image.Resampling.BILINEAR,
                         box=frame.box(source.size, ratio(key)))
    if key == 'backingImage':
        crop = backing_effects(crop, dark, blur)
    if shaped:
        crop.putalpha(ImageChops.multiply(crop.getchannel('A'), mask(key, size)))
    return crop


def save_crop(spec, key, target):
    image, _ = load_source(spec.source, spec.fingerprint)
    try:
        render(image, key, spec.frame, spec.shaped, dark=spec.dark, blur=spec.blur).save(target, 'PNG')
    finally:
        image.close()
