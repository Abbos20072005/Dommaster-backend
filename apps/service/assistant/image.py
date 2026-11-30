"""The picture of the image search (BLD-581), made safe before anything else sees it.

The type is told by the file's bytes, never by its name; the picture is decoded, turned upright by its EXIF
orientation, re-encoded as JPEG without any metadata (EXIF, GPS, ICC, XMP, comments) and shrunk to
LONG_SIDE px. Only that copy goes on. Nothing is written to disk: the view keeps the upload in memory
(`InMemoryUploadHandler`) and both versions are dropped with the request.
"""
import hashlib
import io
from dataclasses import dataclass

from django.core.files.uploadhandler import MemoryFileUploadHandler, SkipFile
from PIL import Image, ImageOps

try:  # HEIC / HEIF (iPhone photos)
    import pillow_heif

    pillow_heif.register_heif_opener()
    HEIF_SUPPORTED = True
except ImportError:  # pragma: no cover
    HEIF_SUPPORTED = False

MAX_BYTES = 10 * 1024 * 1024
FORM_OVERHEAD = 64 * 1024   # the other form fields + multipart boundaries of one request
MIN_SIDE = 200
MAX_PIXELS = 40_000_000     # a bigger picture is refused before it is decoded (decompression bomb)
LONG_SIDE = 1024
JPEG_QUALITY = 85

INVALID = "invalid_image"
TOO_LARGE = "image_too_large"
UNSUPPORTED = "unsupported_type"

HEIF_BRANDS = {b"heic", b"heix", b"heim", b"heis", b"hevc", b"hevx", b"mif1", b"msf1", b"heif"}
PIL_FORMATS = {"jpeg": "JPEG", "png": "PNG", "webp": "WEBP", "heif": "HEIF"}


class ImageError(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class CleanImage:
    data: bytes     # JPEG, no metadata
    sha256: str
    width: int
    height: int
    source_type: str

    @property
    def size_kb(self):
        return round(len(self.data) / 1024, 1)


def kind_of(head):
    """jpeg / png / webp / heif by the first bytes, None for anything else."""
    if head[:3] == b"\xff\xd8\xff":
        return "jpeg"
    if head[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    if head[4:8] == b"ftyp" and head[8:12] in HEIF_BRANDS:
        return "heif"
    return None


def is_other_image(head):
    """A picture of a type we don't take: GIF, BMP, TIFF, AVIF, ICO."""
    return (head[:4] in (b"GIF8", b"II*\x00", b"MM\x00*", b"\x00\x00\x01\x00") or head[:2] == b"BM"
            or (head[4:8] == b"ftyp" and head[8:12] in (b"avif", b"avis")))


def _rgb(image):
    """RGB; a transparent background becomes white (the JPEG has no alpha)."""
    if image.mode in ("RGBA", "LA", "PA") or (image.mode == "P" and "transparency" in image.info):
        image = image.convert("RGBA")
        background = Image.new("RGB", image.size, (255, 255, 255))
        background.paste(image, mask=image.getchannel("A"))
        return background
    return image.convert("RGB")


def clean(data):
    """The uploaded bytes -> CleanImage; ImageError(code) when the picture can't be taken."""
    if len(data) > MAX_BYTES:
        raise ImageError(TOO_LARGE)
    head = data[:32]
    kind = kind_of(head)
    if kind is None or (kind == "heif" and not HEIF_SUPPORTED):
        raise ImageError(UNSUPPORTED if kind or is_other_image(head) else INVALID)
    try:
        image = Image.open(io.BytesIO(data), formats=[PIL_FORMATS[kind]])
        width, height = image.size
        if width * height > MAX_PIXELS:
            raise ImageError(TOO_LARGE)
        if min(width, height) < MIN_SIDE:
            raise ImageError(INVALID)
        image.draft("RGB", (LONG_SIDE, LONG_SIDE))  # JPEG: decode at a smaller scale, still >= LONG_SIDE
        image = ImageOps.exif_transpose(image)
        image = _rgb(image)
        image.thumbnail((LONG_SIDE, LONG_SIDE), Image.LANCZOS)
        image.info = {}  # Pillow writes some of it back (a JPEG comment) on save
        out = io.BytesIO()
        image.save(out, "JPEG", quality=JPEG_QUALITY, optimize=True)
    except ImageError:
        raise
    except (OSError, ValueError, SyntaxError, EOFError, Image.DecompressionBombError) as error:
        raise ImageError(INVALID) from error
    jpeg = out.getvalue()
    return CleanImage(jpeg, hashlib.sha256(jpeg).hexdigest(), image.width, image.height, kind)


class InMemoryUploadHandler(MemoryFileUploadHandler):
    """Keeps the upload in memory whatever its size (Django's default writes a file over 2.5 MB to a temp
    file). A file over MAX_BYTES is dropped while it streams in: `too_large` is set and the file is skipped."""

    def __init__(self, request=None):
        super().__init__(request)
        self.too_large = False
        self.received = 0

    def handle_raw_input(self, input_data, META, content_length, boundary, encoding=None):
        self.activated = True

    def new_file(self, *args, **kwargs):
        self.received = 0
        super().new_file(*args, **kwargs)

    def receive_data_chunk(self, raw_data, start):
        self.received += len(raw_data)
        if self.received > MAX_BYTES:
            self.too_large = True
            raise SkipFile()
        return super().receive_data_chunk(raw_data, start)
