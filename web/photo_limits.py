"""How big a photo somebody uploads may be once OPENED. A file of a few KB can declare a canvas that takes the whole 512 MB of the server, so both
photo uploads (chat and profile) check it before decoding, and only one photo is decoded at a time in the whole process.
The web and the apps shrink the photo to a small JPEG before sending it: only a file sent some other way gets near these limits."""
import threading

MAX_PIXELS = 9_000_000   # PNG and WebP open at full size (WebP takes about three times the memory of the picture); any phone's screenshot fits
MAX_PIXELS_JPEG = 16_000_000   # as decoded: a JPEG opens already reduced, so a 48 MP phone photo (4:3) counts as 12 MP
DECODING = threading.Lock()


def too_big(im) -> bool:
    """`im`: just opened (nothing decoded), after its `draft`."""
    return im.width * im.height > (MAX_PIXELS_JPEG if im.format in ("JPEG", "MPO") else MAX_PIXELS)
