import re


def normalize(raw):
    """Kenyan numbers: 07xx, 01xx, +2547xx, 2541xx all become 254XXXXXXXXX. None when invalid."""
    digits = re.sub(r"[\s\-()+]", "", str(raw or ""))
    digits = "254" + digits[1:] if digits.startswith("0") else digits
    return digits if re.fullmatch(r"254[17]\d{8}", digits) else None
