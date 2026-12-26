import re
import unicodedata
from collections.abc import Callable

_CAPITALIZED = r"[A-ZÀÁÂÃÈÉÊÌÍÒÓÔÕÙÚÝĂĐĨŨƠƯẠẢẤẦẨẪẬẮẰẲẴẶẸẺẼẾỀỂỄỆỈỊỌỎỐỒỔỖỘỚỜỞỠỢỤỦỨỪỬỮỰỲỴỶỸ][^\W\d_]+"
_SURNAME = r"(?:Nguyễn|Trần|Lê|Phạm|Hoàng|Huỳnh|Phan|Vũ|Võ|Đặng|Bùi|Đỗ|Hồ|Ngô|Dương|Đinh)"
# Với tên ngoài hồ sơ, chỉ suy đoán khi đi kèm liên hệ để giữ tên tác giả trong bài học.
_CONTACT = re.compile(
    rf"(?:\b{_SURNAME}(?:[ \t]+{_CAPITALIZED}){{1,4}}[ \t,:-]+)?"
    r"(?i:(?<!\w)[\w.+-]+@[\w.-]+"
    r"|\b(?:https?://|www\.)[^\s,;]+"
    r"|\b(?:[\w-]+\.)+(?:vn|com|org|net|edu|io)\b[^\s,;]*"
    r"|(?<!\w)(?:\+?84|0)(?:[ \t()./-]*\d){9,10}(?!\d)"
    r"|(?<!\w)\+?\d{9,15}(?!\w))"
)
_LABEL = re.compile(
    r"\b(?:số nhà|đường số|phường|quận|huyện|họ tên|họ và tên|sđt|zalo|"
    r"(?:liên hệ|email|điện thoại|địa chỉ(?: email)?)(?=[ \t]*(?:[:=+\d\n]|$)))\b[^\n,;.!?]*",
    re.IGNORECASE,
)
_STREET = re.compile(
    rf"(?:^|(?<=[,;:.\n])|(?i:\b(?:tại|ở|số)\b))[ \t]*\d+[a-zA-Z]?(?:/\d+)*[ \t]+"
    rf"(?:(?i:đường|phố)|{_SURNAME})(?:[ \t]+{_CAPITALIZED}){{1,5}}\b"
)


def _normalize(value: str) -> str:
    return unicodedata.normalize("NFC", re.sub(r"[\u200b-\u200d\ufeff]", "", value))


def learning_filter(
    *private_values: str | None, names: tuple[str, ...] = ()
) -> Callable[[str | None], str]:
    phrases = {_normalize(s).strip() for s in (*private_values, *names) if s and s.strip()}
    # Gia sư thường gọi học sinh bằng tên đệm và tên. Không xóa riêng "Anh" trong "Tiếng Anh".
    for name in names:
        parts = _normalize(name).split()
        if len(parts) >= 3:
            phrases.update(" ".join(parts[i:]) for i in range(1, len(parts) - 1))
            phrases.add(f"{parts[0]} {parts[-1]}")
    patterns = [
        r"\s+".join(map(re.escape, phrase.split()))
        for phrase in sorted(phrases, key=len, reverse=True)
    ]
    private = (
        re.compile(r"(?<!\w)(?:" + "|".join(patterns) + r")(?!\w)", re.I) if patterns else None
    )

    def extract(value: str | None) -> str:
        original = _normalize(value or "")
        text = _CONTACT.sub("\n", original)
        if private:
            text = private.sub(" ", text)
        text = _LABEL.sub(" ", text)
        text = _STREET.sub(" ", text)
        if text == original:
            return original.strip()
        text = re.sub(r"\s+([.,;!?])", r"\1", text)
        text = re.sub(r"\.{2,}", ".", text)
        return re.sub(r"[ \t]+", " ", text).strip(" \t\r\n,;").lstrip(". ")

    return extract
