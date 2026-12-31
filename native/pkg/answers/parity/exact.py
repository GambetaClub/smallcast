import re
from fractions import Fraction as F

# NIST SP 811 appendix B, the SI brochure and IEC 80000-13; a CSS point is 1/72 inch of 96 pixels.
INCH, POUND, GALLON, KNOT = F("0.0254"), F("0.45359237"), F("3.785411784"), F(1852, 3600)
FACTORS = {
    "m": 1, "km": 1000, "cm": F(1, 100), "mm": F(1, 1000), "in": INCH, "ft": 12 * INCH, "yd": 36 * INCH, "mi": 5280 * 12 * INCH, "nmi": 1852,
    "g": F(1, 1000), "kg": 1, "mg": F(1, 10**6), "lb": POUND, "oz": POUND / 16, "t": 1000, "st": 14 * POUND,
    "ms": F(1, 1000), "s": 1, "min": 60, "hr": 3600, "d": 86400, "wk": 7 * 86400, "mo": 30 * 86400, "yr": 365 * 86400,
    "m/s": 1, "km/h": F(1000, 3600), "mph": 5280 * 12 * INCH / 3600, "kt": KNOT,
    "mL": F(1, 1000), "L": 1, "tsp": GALLON / 768, "tbsp": GALLON / 256, "fl oz": GALLON / 128, "cup": GALLON / 16, "pt": GALLON / 8, "qt": GALLON / 4, "gal": GALLON,
    "px": 1, "rem": 16, "em": 16, "csspt": F(96, 72),
    "B": 1, "bit": F(1, 8),
    **{f"{p}B": 1000**n for n, p in enumerate("KMGT", 1)}, **{f"{p}iB": 1024**n for n, p in enumerate("KMGT", 1)},
    **{f"{p}bit": F(1000**n, 8) for n, p in enumerate("kMGT", 1)}, **{f"{p}ibit": F(1024**n, 8) for n, p in enumerate("KMGT", 1)},
}
CALENDAR = {"mo": 1, "yr": 12}
NUMBER = r"(?:\d[\d,]*(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?"


def number(text):
    return F(text.replace(",", "" if re.match(r"-?[1-9]\d{0,2}(,\d{3})+(?!\d)", text) else "."))


def fixed(value, places):
    units = (abs(value) * 10**places * 2 + 1) // 2
    text = f"{units // 10**places}.{units % 10**places:0{places}}".rstrip("0").rstrip(".")
    return "-" + text if value < 0 and units else text


def shown(value):
    size = abs(value)
    if size and size < F(1, 10000):
        power = next(n for n in range(5, 400) if size * 10**n >= 1)
        return f"{fixed(value * 10**power, 3)}e-{power}"
    return fixed(value, 4 if size >= F(1, 100) or not size else 6 if size >= F(1, 1000) else 7)


def kelvin(value, label):
    return {"°C": value + F("273.15"), "°F": (value + F("459.67")) * 5 / 9, "K": value}[label]


def from_kelvin(value, label):
    return {"°C": value - F("273.15"), "°F": value * 9 / 5 - F("459.67"), "K": value}[label]


def total(text, labels, first):
    parts = re.findall(rf"\s*([+-]?)\s*({NUMBER})\s*(fl oz|[A-Za-z°/]+)", text, flags=re.I)
    if not parts or "".join("".join(p) for p in parts).replace(" ", "") != text.replace(" ", ""):
        return None
    value, sign, used = F(0), 1, set()
    for mark, amount, unit in parts:
        sign = {"+": 1, "-": -1, "": sign}[mark]
        bits = re.fullmatch(r"([KMGT])(i?)b", unit)
        label = bits[1].replace("K", "K" if bits[2] else "k") + bits[2] + "bit" if bits else labels.get(unit.lower())
        if label not in FACTORS:
            return None
        used.add(label)
        value += sign * number(amount) * (CALENDAR if first in CALENDAR and label in CALENDAR else FACTORS)[label]
    if first in CALENDAR:
        return value / CALENDAR[first] if used <= set(CALENDAR) else None
    return value / FACTORS[first]


def bracketed(text):
    text = re.sub(rf"({NUMBER})\s*%", r"(\1/100)", text)
    for sign, spelled in {"*": "×|times", "/": "÷|divided by|over", "+": "plus", "-": "−|minus"}.items():
        text = re.sub(spelled, sign, text, flags=re.I)
    m = re.fullmatch(r"(\(.*\))\s*(?:fl oz|[a-z°/]+)\s*", text, flags=re.I)
    if not m or re.sub(NUMBER, "", m[1]).strip("()+-*/ "):
        return None
    try:
        return eval(re.sub(NUMBER, lambda n: f"F('{number(n[0])}')", m[1]))
    except (SyntaxError, TypeError, ZeroDivisionError):
        return None


def conversion(query, answer, labels):
    _, display, copy, detail = answer
    text = re.sub(r"(?<=[a-z°/])( (?:t|to|i|in|int|into|a|as)| ?-| ?->)$", "", " ".join(query.split()), flags=re.I)
    to = display[len(copy) + 1:]
    source = re.match(r"\S+ (fl oz|\S+)", detail)[1]
    left = re.split(r"(?<=[a-z°/]) (?:to|in|as|into)\b| ?(?:=|->|→)", text, flags=re.I)[0]
    height = re.match(rf"({NUMBER}) ?(?:'|ft|foot|feet) ?({NUMBER}) ?(?:\"|inch(?:es)?|in\b)?", text, flags=re.I)
    if height and " ft " in detail and to in FACTORS:
        inches = 12 * number(height[1]) + number(height[2])
        return (shown(inches * INCH / FACTORS[to]), shown(number(height[1])))
    if height and detail.endswith(" m"):
        size = (12 * number(height[1]) + number(height[2])) * INCH
        return (fixed(100 * size, 1) + " cm", shown(number(height[1]))) if detail.endswith(f"  {fixed(size, 2)} m") else None
    simple = re.fullmatch(rf"([+-]?{NUMBER})\s*(?:fl oz|[a-z°/]+)\s*", left, flags=re.I)
    if to in ("°C", "°F", "K") and simple:
        value = number(simple[1].lstrip("+"))
        return (shown(from_kelvin(kelvin(value, source), to)), shown(value))
    if "pt" in (source, to) and {source, to} & {"px", "rem", "em"}:
        source, to = source.replace("pt", "csspt"), to.replace("pt", "csspt")
    if to not in FACTORS or source not in FACTORS:
        return None
    value = number(simple[1].lstrip("+")) if simple else bracketed(left) if left.startswith("(") else total(left.strip(), labels, source)
    if value is None:
        return None
    if source in CALENDAR and not simple and to not in CALENDAR:
        return None
    factor = F(CALENDAR[source], CALENDAR[to]) if source in CALENDAR and to in CALENDAR else F(FACTORS[source]) / FACTORS[to]
    return (shown(value * factor), shown(value))


def agree(a, b, digits=15):
    pattern = r"\d+(?:\.\d+)?(?:e-?\d+)?"
    if re.sub(pattern, "#", a) != re.sub(pattern, "#", b):
        return False
    return all(abs(F(x) - F(y)) <= max(F(x), F(y)) / 10**(digits - 1) for x, y in zip(re.findall(pattern, a), re.findall(pattern, b)))


def adjusted(query, answer):
    _, display, copy, detail = answer
    to, source = display[len(copy) + 1:], detail.split(" ", 1)[1]
    m = re.match(rf"([+-]?{NUMBER}) ?(?:fl oz|[a-z°/]+) ?([*/+-]) ?({NUMBER}) ?(%?)(?: |=|-|→)", " ".join(query.lower().split()))
    if not m or to not in FACTORS or source not in FACTORS or m[2] in "+-" and not m[4]:
        return None
    value, by = number(m[1].lstrip("+")), number(m[3]) / (100 if m[4] else 1)
    if m[2] == "/" and not by:
        return None
    value = {"*": value * by, "/": value / by if by else 0, "+": value * (1 + by), "-": value * (1 - by)}[m[2]]
    return (shown(value * FACTORS[source] / FACTORS[to]), shown(value))


def half_up(value):
    return (2 * value + 1) // 2


def hsl(detail):
    r, g, b = map(int, re.match(r"rgba?\((\d+), (\d+), (\d+)", detail).groups())
    high, low = max(r, g, b), min(r, g, b)
    spread = high - low
    if not spread:
        return (0, 0, half_up(F(100 * high, 255)))
    turn = F(g - b, spread) % 6 if high == r else F(b - r, spread) + 2 if high == g else F(r - g, spread) + 4
    return (half_up(60 * turn) % 360, half_up(F(100 * spread, 255 - abs(high + low - 255))), half_up(F(100 * (high + low), 510)))


def shown_hsl(detail):
    return tuple(map(int, re.search(r"hsla?\((\d+), (\d+)%, (\d+)%", detail).groups()))
