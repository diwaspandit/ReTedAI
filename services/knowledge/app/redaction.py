import re

# Replaces recognisable secrets and personal data before text is sent to the
# embedding provider. Only the copy sent out is redacted: documents and cases
# are stored as written, so keyword search still finds exact terms.
# Patterns catch formats, not meaning — a name or address written in prose
# still gets through, so the "no secrets in cases" rule still applies.
# IP addresses, hostnames and error codes are kept on purpose: they matter for
# troubleshooting and are not credentials.
SECRET = "[SECRET]"
EMAIL = "[EMAIL]"
CARD = "[CARD]"
SSN = "[SSN]"
PHONE = "[PHONE]"

_PRIVATE_KEY = re.compile(
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----", re.DOTALL
)
_JWT = re.compile(r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+")
_AUTH_HEADER = re.compile(r"(?i)\b(bearer|basic)\s+[A-Za-z0-9._~+/=-]{8,}")
# OpenAI/Anthropic, Stripe, AWS, GitHub, Slack and Google key formats.
_API_KEY = re.compile(
    r"\b(?:sk-[A-Za-z0-9_-]{16,}"
    r"|(?:sk|rk)_live_[A-Za-z0-9]{16,}"
    r"|(?:AKIA|ASIA)[0-9A-Z]{16}"
    r"|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}"
    r"|xox[abprs]-[A-Za-z0-9-]{10,}"
    r"|AIza[0-9A-Za-z_-]{35})"
)
# postgres://user:pass@host keeps the scheme and host, drops the credentials.
_URL_CREDENTIALS = re.compile(r"(?i)\b([a-z][a-z0-9+.-]*://)[^\s/:@]+:[^\s/@]+@")
# password=..., api_key: "...", and similar; keeps the key name so the text still reads.
_KEY_VALUE = re.compile(
    r"(?i)\b(password|passwd|pwd|secret|client[_-]?secret|token|access[_-]?token"
    r"|api[_-]?key|access[_-]?key|secret[_-]?key)\b(\s*[:=]\s*)(\"[^\"]*\"|'[^']*'|\S+)"
)
_EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
# 13-19 digits, optionally grouped by spaces or dashes; only Luhn-valid runs are cards.
_CARD_CANDIDATE = re.compile(r"\b\d(?:[ -]?\d){12,18}\b")
_SSN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
# Separators are required, so error codes, ports and plain ids are left alone.
_PHONE = re.compile(r"(?<![\w+])(?:\+\d{1,3}[\s.-]?)?(?:\(\d{3}\)\s?|\d{3}[\s.-])\d{3}[\s.-]\d{4}\b")


def _luhn_valid(digits: str) -> bool:
    total = 0
    for position, character in enumerate(reversed(digits)):
        value = int(character)
        if position % 2 == 1:
            value *= 2
            if value > 9:
                value -= 9
        total += value
    return total % 10 == 0


def _redact_card(match: re.Match[str]) -> str:
    digits = re.sub(r"[ -]", "", match.group(0))
    return CARD if _luhn_valid(digits) else match.group(0)


def redact(text: str) -> str:
    """Return text with secrets and personal data replaced by placeholders. Safe to apply twice."""
    # Most specific first, so a key inside a URL or header is replaced as a whole.
    text = _PRIVATE_KEY.sub(SECRET, text)
    text = _JWT.sub(SECRET, text)
    text = _AUTH_HEADER.sub(lambda match: f"{match.group(1)} {SECRET}", text)
    text = _API_KEY.sub(SECRET, text)
    text = _URL_CREDENTIALS.sub(lambda match: f"{match.group(1)}{SECRET}@", text)
    text = _KEY_VALUE.sub(lambda match: f"{match.group(1)}{match.group(2)}{SECRET}", text)
    text = _EMAIL.sub(EMAIL, text)
    text = _CARD_CANDIDATE.sub(_redact_card, text)
    text = _SSN.sub(SSN, text)
    return _PHONE.sub(PHONE, text)
