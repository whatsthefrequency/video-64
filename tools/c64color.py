"""C64 palette (Colodore) and OkLab maths. Adapted from c64-photo-slideshow (MIT)."""
import numpy as np

PALETTE_RGB = np.array([(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)) for h in (
    "000000 FFFFFF 813338 75CEC8 8E3C97 56AC4D 2E2C9B EDF171 "
    "8E5029 553800 C46C71 4A4A4A 7B7B7B A9FF9F 706DEB B2B2B2").split()], dtype=np.uint8)


def srgb_to_linear(rgb):
    c = np.asarray(rgb, dtype=np.float64) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def linear_to_oklab(lin, chroma=1.5):
    r, g, b = lin[..., 0], lin[..., 1], lin[..., 2]
    l = np.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b)
    m = np.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b)
    s = np.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b)
    return np.stack([
        0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
        (1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s) * chroma,
        (0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s) * chroma], axis=-1)
