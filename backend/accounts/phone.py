import re


def normalize(raw):
    """Kenyan numbers: 07xx, 01xx, +2547xx, 2541xx all become 254XXXXXXXXX. None when invalid."""
    digits = re.sub(r"[\s\-()+]", "", str(raw or ""))
    digits = "254" + digits[1:] if digits.startswith("0") else digits
    return digits if re.fullmatch(r"254[17]\d{8}", digits) else None


def mask(raw):
    """The way M-Pesa prints a hidden number: 0742***882 (first four digits, three stars, last three).
    Works for a full number in any Kenyan format and for one that is already masked. None when unusable."""
    s = re.sub(r"[\s\-()]", "", str(raw or "")).removeprefix("+")
    s = "0" + s[3:] if s.startswith("254") else s
    return f"{s[:4]}***{s[-3:]}" if re.fullmatch(r"0[17][\d*]{8}", s) else None


def same_phone(user_phone, sms_phone):
    """Does the number printed in an SMS belong to this user? A masked number is compared by mask
    (the user's number is masked the same way); a full number must match exactly."""
    if not user_phone or not sms_phone:
        return False
    if "*" in str(sms_phone):
        theirs = mask(sms_phone)
        return theirs is not None and theirs == mask(user_phone)
    full = normalize(sms_phone)
    return full is not None and full == normalize(user_phone)
