"""Kiểm tra ảnh JPG, PNG có đủ dữ liệu, chỉ dùng thư viện chuẩn.

PNG được giải nén toàn bộ, đối chiếu CRC, kích thước và bộ lọc từng dòng. JPEG được duyệt qua mọi
segment tới dấu kết thúc ảnh nên phát hiện được tệp bị cắt, nhưng không giải mã từng điểm ảnh.
"""

import re
import struct
import zlib
from collections.abc import Iterator
from typing import Final

_PNG_SIGNATURE: Final = b"\x89PNG\r\n\x1a\n"
# Loại màu -> (số kênh, các độ sâu bit hợp lệ)
_PNG_COLORS: Final = {
    0: (1, (1, 2, 4, 8, 16)),
    2: (3, (8, 16)),
    3: (1, (1, 2, 4, 8)),
    4: (2, (8, 16)),
    6: (4, (8, 16)),
}
_ADAM7: Final = (
    (0, 0, 8, 8),
    (4, 0, 8, 8),
    (0, 4, 4, 8),
    (2, 0, 4, 4),
    (0, 2, 2, 4),
    (1, 0, 2, 2),
    (0, 1, 1, 2),
)
_PNG_MAX_FILTER: Final = 4
_MAX_PIXELS: Final = 50_000_000
_INFLATE_CHUNK: Final = 64 * 1024

_JPEG_FRAMES: Final = frozenset(range(0xC0, 0xD0)) - {0xC4, 0xC8, 0xCC}
# Marker thật trong vùng dữ liệu nén: bỏ qua byte chèn FF00 và các mốc RST0-RST7.
_JPEG_NEXT_MARKER: Final = re.compile(rb"\xff+([^\x00\xff\xd0-\xd7])", re.DOTALL)


def is_intact_image(data: bytes, content_type: str) -> bool:
    try:
        if content_type == "image/png":
            return _is_intact_png(data)
        if content_type == "image/jpeg":
            return _is_intact_jpeg(data)
    except (struct.error, IndexError, zlib.error):
        return False
    return False


def _is_intact_png(data: bytes) -> bool:
    if not data.startswith(_PNG_SIGNATURE):
        return False
    position = len(_PNG_SIGNATURE)
    header: bytes | None = None
    has_palette = False
    compressed: list[bytes] = []
    while position < len(data):
        length, kind = struct.unpack_from(">I4s", data, position)
        body = data[position + 8 : position + 8 + length]
        (crc,) = struct.unpack_from(">I", data, position + 8 + length)
        is_critical = not kind[0] & 0x20
        if is_critical and zlib.crc32(kind + body) != crc:
            return False
        if (header is None) != (kind == b"IHDR"):
            return False
        if kind == b"IHDR":
            header = body
        elif kind == b"PLTE":
            # Bảng màu phải đứng trước dữ liệu ảnh, gồm 1-256 màu, mỗi màu 3 byte.
            has_palette = not compressed and 0 < length <= 768 and length % 3 == 0
        elif kind == b"IDAT":
            compressed.append(body)
        elif kind == b"IEND":
            return header is not None and _png_pixels_complete(header, has_palette, compressed)
        elif is_critical:
            return False
        position += 12 + length
    return False


def _png_pixels_complete(header: bytes, has_palette: bool, compressed: list[bytes]) -> bool:
    width, height, depth, color, compression, filtering, interlace = struct.unpack(
        ">IIBBBBB", header
    )
    channels, depths = _PNG_COLORS.get(color, (0, ()))
    if (
        depth not in depths
        or not 0 < width * height <= _MAX_PIXELS
        or compression
        or filtering
        or interlace > 1
        or (color == 3 and not has_palette)
    ):
        return False

    passes: list[tuple[int, int]] = []  # (số dòng, số byte mỗi dòng kể cả byte bộ lọc)
    for x, y, step_x, step_y in _ADAM7 if interlace else ((0, 0, 1, 1),):
        columns = max(0, (width - x + step_x - 1) // step_x)
        rows = max(0, (height - y + step_y - 1) // step_y)
        if columns and rows:
            passes.append((rows, 1 + (columns * channels * depth + 7) // 8))
    return _png_rows_valid(passes, _inflate(compressed))


def _inflate(compressed: list[bytes]) -> Iterator[bytes]:
    """Giải nén từng phần để ảnh nén cao không chiếm bộ nhớ."""
    inflater = zlib.decompressobj()
    for part in compressed:
        pending = part
        while pending:
            yield inflater.decompress(pending, _INFLATE_CHUNK)
            pending = inflater.unconsumed_tail
    while output := inflater.decompress(b"", _INFLATE_CHUNK):
        yield output


def _png_rows_valid(passes: list[tuple[int, int]], chunks: Iterator[bytes]) -> bool:
    """Đủ mọi dòng và byte bộ lọc đầu mỗi dòng nằm trong khoảng 0-4."""
    chunk = b""
    for rows, stride in passes:
        remaining = rows * stride
        next_filter = 0  # vị trí byte bộ lọc kế tiếp, tính từ đầu `chunk`
        while remaining:
            if not chunk:
                chunk = next(chunks, None)
                if chunk is None:
                    return False
                continue
            part, chunk = chunk[:remaining], chunk[remaining:]
            if max(part[next_filter::stride], default=0) > _PNG_MAX_FILTER:
                return False
            remaining -= len(part)
            next_filter = (next_filter - len(part)) % stride
    return True


def _is_intact_jpeg(data: bytes) -> bool:
    if not data.startswith(b"\xff\xd8"):
        return False
    position = 2
    has_frame = has_scan = False
    while True:
        if data[position] != 0xFF:
            return False
        while data[position] == 0xFF:
            position += 1
        marker = data[position]
        position += 1
        if marker == 0xD9:
            return has_frame and has_scan

        (length,) = struct.unpack_from(">H", data, position)
        if length < 2 or position + length > len(data):
            return False
        if marker in _JPEG_FRAMES:
            height, width = struct.unpack_from(">HH", data, position + 3)
            if not height or not width:
                return False
            has_frame = True
        position += length
        if marker == 0xDA:
            found = _JPEG_NEXT_MARKER.search(data, position)
            if not has_frame or found is None or found.start() == position:
                return False
            has_scan = True
            position = found.start()
