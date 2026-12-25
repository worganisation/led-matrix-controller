"""Upload a complete RGBA image through the pinned matrix canvas API."""

from rgbmatrix cimport cppinc
from rgbmatrix.core cimport FrameCanvas


def upload_rgba(FrameCanvas canvas not None, const unsigned char[:, :, ::1] pixels not None):
    """Write RGB channels to the back buffer at the canvas's current brightness.

    Args:
        canvas: Native drawing canvas owned by the display controller.
        pixels: Contiguous uint8 RGBA image covering the whole canvas.

    Raises:
        ValueError: The image layout or dimensions do not match the canvas.
    """
    cdef cppinc.Canvas *target = canvas._getCanvas()
    cdef int width = target.width()
    cdef int height = target.height()
    cdef int x, y
    cdef const unsigned char *pixel

    if pixels.shape[0] != height or pixels.shape[1] != width or pixels.shape[2] != 4:
        raise ValueError("Expected a full RGBA frame matching the canvas")

    for y in range(height):
        pixel = &pixels[y, 0, 0]
        for x in range(width):
            target.SetPixel(x, y, pixel[0], pixel[1], pixel[2])
            pixel += 4
