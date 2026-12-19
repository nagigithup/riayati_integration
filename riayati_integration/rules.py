import re

_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


def normalize(kind, value):
    if kind == "Exception":
        return ""
    value = (value or "").strip().translate(_DIGITS)
    if not value.isascii():
        raise ValueError
    value = value.upper()
    if kind == "Emirates ID":
        value = re.sub(r"[ -]", "", value)
        if not re.fullmatch(r"784[0-9]{12}", value):
            raise ValueError
    elif kind not in ("Passport", "GCC") or not re.fullmatch(r"[A-Z0-9][A-Z0-9-]{0,38}[A-Z0-9]", value):
        raise ValueError
    return value


def active(start, end, today):
    return bool(start and end and str(start) <= str(today) <= str(end))
