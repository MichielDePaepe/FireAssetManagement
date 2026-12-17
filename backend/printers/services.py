import socket
import time
from datetime import datetime

import qrcode
from brother_label import BrotherLabel
from django.utils import timezone
from PIL import Image, ImageDraw, ImageFont

from .models import Printer

DPI = 360
MILLIMETERS_PER_INCH = 25.4
QR_TAPE_WIDTH_MM = 18
QR_LABEL_SIZE_PX = round(QR_TAPE_WIDTH_MM * DPI / MILLIMETERS_PER_INCH)
# brother-label 2.0a8 PT-P900W "18" media: 234 printable dots and
# 14 feed-margin dots at either end. Avoid the driver's automatic rescaling.
QR_PRINT_WIDTH_PX = 234
QR_FEED_MARGIN_PX = 14
QR_PRINT_LENGTH_PX = QR_LABEL_SIZE_PX - 2 * QR_FEED_MARGIN_PX


def _render_test_label(name: str, printed_at: datetime, tape_width_mm: int) -> Image.Image:
    tape_width_px = round(tape_width_mm * DPI / MILLIMETERS_PER_INCH)
    font_size = min(48, max(12, round(tape_width_px * 0.28)))
    font = ImageFont.load_default(size=font_size)
    lines = _test_label_lines(name, printed_at)

    measure = ImageDraw.Draw(Image.new("1", (1, 1)))
    line_boxes = [measure.textbbox((0, 0), line, font=font) for line in lines]
    margin = max(10, round(tape_width_px * 0.12))
    line_gap = max(4, round(font_size * 0.2))
    content_width = max(box[2] - box[0] for box in line_boxes)
    content_height = sum(box[3] - box[1] for box in line_boxes) + line_gap
    longitudinal_px = content_width + margin * 2
    canvas = Image.new("1", (longitudinal_px, tape_width_px), 1)
    draw = ImageDraw.Draw(canvas)
    y = (tape_width_px - content_height) // 2
    for line, box in zip(lines, line_boxes, strict=True):
        line_height = box[3] - box[1]
        draw.text((margin - box[0], y - box[1]), line, fill=0, font=font)
        y += line_height + line_gap

    # BrotherLabel expects tape width on the image's short axis and label length
    # on its long axis. Rotate the horizontal text before passing it to the driver.
    return canvas.rotate(90, expand=True)


def _test_label_lines(name: str, printed_at: datetime) -> list[str]:
    return [name, printed_at.strftime("%Y-%m-%d %H:%M")]


def print_test_label(printer: Printer, tape_width_mm: int) -> None:
    printed_at = timezone.localtime()
    image = _render_test_label(
        printer.name, printed_at, tape_width_mm
    )
    driver = BrotherLabel(
        device=printer.model,
        target=f"tcp://{printer.ip_address}:{printer.port}",
        backend="network",
    )
    driver.print(type=str(tape_width_mm), images=[image])


def render_qr_label(data: str, *, preview: bool = False) -> Image.Image:
    """Render the same sharp QR modules for preview and printing."""
    if not data:
        raise ValueError("Geen FirePlan-QR-code beschikbaar.")
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, border=4)
    qr.add_data(data)
    qr.make(fit=True)
    matrix = qr.get_matrix()
    scale = min(QR_PRINT_WIDTH_PX, QR_PRINT_LENGTH_PX) // len(matrix)
    if not scale:
        raise ValueError("De QR-code is te groot voor dit label.")
    background = (255, 220, 0) if preview else (255, 255, 255)
    size = (QR_LABEL_SIZE_PX, QR_LABEL_SIZE_PX) if preview else (
        QR_PRINT_WIDTH_PX, QR_PRINT_LENGTH_PX
    )
    image = Image.new("RGB", size, background)
    draw = ImageDraw.Draw(image)
    offset_x = (size[0] - len(matrix) * scale) // 2
    offset_y = (size[1] - len(matrix) * scale) // 2
    for y, row in enumerate(matrix):
        for x, dark in enumerate(row):
            if dark:
                left, top = offset_x + x * scale, offset_y + y * scale
                draw.rectangle((left, top, left + scale - 1, top + scale - 1), fill="black")
    image.info["dpi"] = (DPI, DPI)
    return image


def print_qr_label(printer: Printer, data: str) -> None:
    image = render_qr_label(data)
    driver = BrotherLabel(
        device=printer.model,
        target=f"tcp://{printer.ip_address}:{printer.port}",
        backend="network",
    )
    driver.print(type=str(QR_TAPE_WIDTH_MM), images=[image])


def read_tape_status(printer: Printer) -> dict:
    """Request a status frame without resetting the printer or sending a print job.

    Use only on an idle printer. The raw network interface may not return a reply.
    """
    deadline = time.monotonic() + 2
    with socket.create_connection((printer.ip_address, printer.port), timeout=2) as connection:
        connection.sendall(b"\x1b\x69\x53")
        frame = bytearray()
        while len(frame) < 32:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("Geen statusantwoord")
            connection.settimeout(remaining)
            chunk = connection.recv(32 - len(frame))
            if not chunk:
                raise OSError("Onvolledig statusantwoord")
            frame.extend(chunk)
    if frame[:3] != b"\x80\x20\x42" or frame[18] != 0:
        raise ValueError("Ongeldig statusantwoord")
    return {
        "tape_width_mm": frame[10] or None,
        "media_type": frame[11],
        "tape_color_id": frame[24],
        "text_color_id": frame[25],
    }
