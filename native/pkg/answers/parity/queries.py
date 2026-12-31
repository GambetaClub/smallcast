import random
import re

ZONES = ["America/New_York", "Europe/Amsterdam", "Asia/Kolkata", "Australia/Sydney", "Pacific/Auckland", "America/Los_Angeles",
         "America/St_Johns", "Asia/Tokyo", "Europe/London", "Pacific/Honolulu", "America/Sao_Paulo", "Asia/Kathmandu"]
FIRST, LAST = 1_735_700_000, 2_050_000_000
PLAIN = ("1795608000", "-28800", "12", "mdy", ",")
OPS = ["+", "-", "*", "/", "^", "%", "×", "÷", "−", "**", "x", " + ", " - ", " * ", " / ", " times ", " plus ", " minus ", " mod ",
       " over ", " divided by ", " of ", " off ", " on "]
FUNCS = ["sqrt", "cbrt", "abs", "sin", "cos", "tan", "asin", "acos", "atan", "log", "log10", "log2", "ln", "exp", "floor", "ceil", "round"]
TYPED = ["safari", "terminal", "visual studio code", "system settings", "pick color", "empty trash", "sleep", "lock screen", "timer 10 min",
         "define serendipity", "in progress tasks", "time tracker", "may invoice", "sat nav", "march budget", "san antonio hotels", "mt gox",
         "1password", "7zip", "2fa codes", "3d viewer", "5 year plan", "100 days of code", "24 hour fitness", "#general", "#todo", "-v flag",
         "(draft) report", "now playing", "last week report", "today notes", "next meeting", "end of year review", "min heap", "max payne",
         "log viewer", "round table", "red alert", "orange invoice", "tan lines", "blue bottle", "how to exit vim", "what is a monad",
         "is it raining", "current time tracker", "difference engine", "iso burner", "ts config", "epoch times", "half life 2",
         "double commander", "third party", "quarter report", "e2e tests", "pi hole", "percent encode", "increase volume"]


def literals(text):
    return re.findall(r'"([^"\\$]{1,20})"', text)


def spellings(text, start):
    lines = [line for line in text.splitlines() if re.match(r'\s+"[^"]+"( \| "[^"]+")* => ' + start, line)]
    return [word for line in lines for word in literals(line.split("=>")[0])]


class Maker:
    def __init__(self, folder, words, seed):
        self.r = random.Random(seed)
        read = {name: (folder / f"{name}.blood").read_text() for name in ["calc", "convert", "convert_units", "datetime", "datetime_calc", "datetime_zones", "color"]}
        self.units = spellings(read["convert"], r"Option<ConvUnit>") + spellings(read["convert_units"], r"\.Some\(conv_scale")
        self.cities = spellings(read["datetime_zones"], r"dt_zone_of")
        self.colors = spellings(read["color"], r"")
        self.known = sorted({w for text in read.values() for w in literals(text)})
        self.words = words
        assert len(self.units) > 100 and len(self.cities) > 200 and len(self.known) > 500, (len(self.units), len(self.cities), len(self.known))

    def clock(self):
        r = self.r
        return (str(r.randrange(FIRST, LAST)), r.choice(ZONES), r.choice(["12", "24"]), r.choice(["mdy", "dmy", "ymd"]), r.choice(",. '"))

    def number(self):
        r = self.r
        return r.choice([
            lambda: str(r.randrange(10)), lambda: str(r.randrange(1000)), lambda: str(r.randrange(10**r.randrange(1, 12))),
            lambda: f"{r.uniform(0, 100):.{r.randrange(1, 5)}f}", lambda: f"{r.randrange(10**9):,}", lambda: f".{r.randrange(1000)}",
            lambda: f"{r.randrange(100)}.", lambda: f"{r.randrange(10**6):,}.{r.randrange(100)}", lambda: f"{r.randrange(1000)}e{r.randrange(-9, 12)}",
        ])()

    def term(self, depth):
        r = self.r
        pick = r.random()
        if depth > 0 and pick < 0.2:
            return f"({self.sum(depth - 1)})"
        if depth > 0 and pick < 0.32:
            return f"{r.choice(FUNCS)}({self.sum(depth - 1)})"
        if depth > 0 and pick < 0.35:
            return f"{r.choice(['min', 'max'])}({self.sum(depth - 1)}, {self.sum(depth - 1)})"
        if pick < 0.42:
            return r.choice(["pi", "e", "tau", "π", "-", "+"]) + r.choice(["", self.number()])
        if pick < 0.5:
            return self.number() + r.choice(["k", "m", "bn", " million", " thousand", "!", "²", " squared", " cubed", "_000"])
        if pick < 0.62:
            return self.number() + r.choice(["%", " %", " percent"])
        if pick < 0.65:
            return r.choice([f"0x{r.randrange(65536):x}", f"0b{r.randrange(256):b}", f"0o{r.randrange(512):o}"])
        return self.number()

    def sum(self, depth):
        out = self.term(depth)
        for _ in range(self.r.choice([0, 1, 1, 1, 2, 3])):
            out += self.r.choice(OPS) + self.term(depth)
        return out

    def phrase(self):
        r, n = self.r, self.number
        return r.choice([
            lambda: f"{n()}% {r.choice(['off', 'of', 'on'])} {n()}", lambda: f"{n()} {r.choice(['+', '-'])} {n()}%",
            lambda: f"what is {n()}% of {n()}", lambda: f"{n()} as a % of {n()}", lambda: f"{n()} is what percent of {n()}",
            lambda: f"percent change from {n()} to {n()}", lambda: f"percentage {r.choice(['increase', 'decrease', 'change'])} {n()} to {n()}",
            lambda: f"{r.choice(['half', 'third', 'quarter', 'double', 'triple'])} of {n()}", lambda: f"{r.randrange(70000)} {r.choice(['to', 'in', 'as'])} {r.choice(['hex', 'binary', 'octal', 'bin', 'oct', 'dec', 'decimal'])}",
            lambda: f"{n()} = ", lambda: f"{self.sum(1)}=", lambda: f"increase {n()} by {n()}%", lambda: f"decrease {n()} by {n()}%",
            lambda: f"{n()} to {n()} percent", lambda: f"{n()}% of {n()}% of {n()}",
        ])()

    def quantity(self, unit=None):
        return f"{self.number()}{self.r.choice(['', ' '])}{unit or self.r.choice(self.units)}"

    def cased(self, text):
        r = self.r
        return r.choice([text, text, text, text.upper(), text.capitalize(), "".join(r.choice([c, c.upper()]) for c in text)])

    def conversion(self):
        r, u = self.r, lambda: r.choice(self.units)
        link = r.choice([" to ", " in ", " as ", " into ", "->", " -> ", " = ", " → ", "="])
        near = lambda: r.choice(self.units[max(0, (i := r.randrange(len(self.units))) - 3):i + 4])
        return self.cased(r.choice([
            lambda: self.quantity(), lambda: self.quantity() + r.choice([" ", " t", " to", " i", " in", " in ", "s", "s to", " as", " -", " ->"]),
            lambda: f"{self.quantity()} {self.quantity()}{link}{u()}", lambda: f"{self.quantity()} {r.choice('+-')} {self.quantity()}{link}{u()}",
            lambda: (lambda a: f"{self.quantity(a)} {r.choice('+-')} {self.quantity(r.choice(self.units[max(0, self.units.index(a) - 3):][:7]))}{link}{r.choice(self.units[max(0, self.units.index(a) - 3):][:7])}")(u()),
            lambda: (lambda a: f"{self.quantity(a)} {self.quantity(r.choice(self.units[max(0, self.units.index(a) - 3):][:7]))}{link}{a}")(u()),
            lambda: (lambda a: f"({self.sum(1)}) {a}{link}{a[:-1] or a}")(u()), lambda: (lambda a: f"{self.quantity(a)} {r.choice(['*', '/', '+', '-'])} {r.choice([self.number(), self.number() + '%'])}{link}{a}")(u()),
            lambda: f"{r.randrange(9)}'{r.randrange(13)}{r.choice(['', chr(34), ' ', ' in', chr(34) + ' '])}{r.choice(['', link + u()])}",
            lambda: f"{r.randrange(9)}{r.choice([' ft ', 'ft', ' feet ', ' foot '])}{r.randrange(13)}{r.choice(['', chr(34), ' in', 'in', ' inches'])}{r.choice(['', link + u()])}",
            lambda: f"-{self.quantity()}{link}{near()}", lambda: f"{self.quantity()}{link}{u()}s",
        ])())

    def every_pair(self):
        for a in self.units:
            for b in self.units:
                yield f"{self.number()} {a} to {b}"
            for n in range(1, 6):
                for b in self.units[::3]:
                    if len(b) > n and self.r.random() < 0.2:
                        yield f"{self.r.randrange(500)} {a} to {b[:n]}"

    def day(self):
        r = self.r
        months = ["jan", "feb", "march", "apr", "may", "june", "jul", "aug", "sept", "october", "nov", "dec", "december"]
        weekdays = ["mon", "tuesday", "wed", "thurs", "friday", "sat", "sunday"]
        return r.choice([
            lambda: f"{r.choice(months)} {r.randrange(1, 33)}", lambda: f"{r.randrange(1, 33)} {r.choice(months)}", lambda: f"{r.choice(months)} {r.randrange(1, 32)}{r.choice([', ', ' '])}{r.randrange(1890, 2110)}",
            lambda: f"{r.randrange(1900, 2100)}-{r.randrange(1, 13):02}-{r.randrange(1, 32):02}", lambda: r.choice(["today", "tomorrow", "yesterday", "now", "tmr"]),
            lambda: r.choice(["christmas", "xmas", "thanksgiving", "new year", "new year's eve", "halloween", "valentine's day", "christmas eve", "nye"]),
            lambda: f"{r.choice(['next', 'last', 'this', 'previous'])} {r.choice(weekdays + months + ['week', 'month', 'year', 'christmas'])}", lambda: r.choice(weekdays + months),
            lambda: f"{r.choice(['start', 'end', 'beginning'])} of {r.choice(['', 'the ', 'next ', 'last ', 'this '])}{r.choice(['week', 'month', 'year', 'quarter', 'day'] + months)}",
            lambda: f"the {r.randrange(1, 32)}{r.choice(['st', 'nd', 'rd', 'th'])} of {r.choice(months)}", lambda: f"{r.choice(months)} {r.randrange(1, 32)}{r.choice(['st', 'nd', 'rd', 'th'])}",
            lambda: f"{r.randrange(1, 13)}/{r.randrange(1, 32)}/{r.randrange(2000, 2040)}",
        ])()

    def date(self):
        r, d = self.r, self.day
        span = lambda: f"{r.choice([1, 2, 3, 10, 45, 100, 999])} {r.choice(['days', 'day', 'weeks', 'months', 'years', 'business days', 'hours', 'minutes', 'weekdays', 'd', 'w', 'mo', 'y', 'hrs', 'min', 'm', 'month'])}"
        return self.cased(r.choice([
            d, d, lambda: f"{r.choice(['days', 'weeks', 'months', 'hours', 'years', 'business days', 'minutes', 'how many days', 'how long', 'time'])} {r.choice(['until', 'till', 'to', 'since', 'from', 'between'])} {d()}",
            lambda: f"{r.choice(['days', 'weeks', 'months', 'business days'])} {r.choice(['between', 'from'])} {d()} {r.choice(['and', 'to'])} {d()}",
            lambda: f"{span()} {r.choice(['from', 'after', 'before', 'ago', 'from now', 'since'])} {r.choice(['', d()])}", lambda: f"{span()} ago", lambda: f"in {span()}", lambda: f"{d()} {r.choice('+-')} {span()}",
            lambda: f"what day is {d()}", lambda: f"what day {r.choice(['was', 'will', 'of the week is'])} {d()}", lambda: f"is {r.randrange(1800, 2200)} a leap year", lambda: f"leap year {r.randrange(1800, 2200)}",
            lambda: f"{r.choice(['week', 'iso week', 'week number', 'day of year', 'quarter', 'week of year', 'days in', 'what week is it', 'day number'])} {r.choice(['', d()])}",
            lambda: str(r.randrange(10**r.randrange(8, 17))), lambda: f"{r.choice(['ts', 'epoch', 'unix', 'timestamp'])} {r.randrange(10**r.randrange(1, 15))}",
            lambda: f"{r.randrange(1900, 2100)}-{r.randrange(1, 13):02}-{r.randrange(1, 32):02}{r.choice(['T', ' '])}{r.randrange(25):02}:{r.randrange(60):02}{r.choice(['', ':07', ':59.123'])}{r.choice(['', 'Z', '+02:00', '-0530', '+14'])}",
            lambda: f"{d()} to {r.choice(['unix', 'epoch', 'timestamp', 'iso'])}", lambda: f"difference between {d()} and {d()}", lambda: f"{d()} - {d()}", lambda: f"{d()} to {d()}",
        ])())

    def place(self):
        r, c = self.r, lambda: r.choice(self.cities)
        at = lambda: r.choice([f"{r.randrange(14)}{r.choice(['am', 'pm', ' pm', 'PM', 'a', ''])}", f"{r.randrange(25)}:{r.randrange(61):02}{r.choice(['', '', 'am', ' pm', 'pm'])}"])
        return self.cased(r.choice([
            lambda: f"time in {c()}", lambda: f"{c()} time", lambda: f"what time is it in {c()}?", lambda: f"now in {c()}", lambda: f"current time in {c()}",
            lambda: f"{at()} {c()} {r.choice(['in', 'to', 'as'])} {c()}", lambda: f"{at()} {c()}{r.choice(['->', ' -> '])}{c()}", lambda: f"{at()} {r.choice(['in', 'to'])} {c()}", lambda: f"{at()} {c()}", lambda: f"{c()} to {c()}", lambda: c(),
        ])())

    def color(self):
        r = self.r
        part = lambda: r.choice([str(r.randrange(361)), f"{r.uniform(0, 101):.2f}", f"{r.randrange(102)}%", f"{r.uniform(0, 1):.3f}", f"{r.randrange(-400, 800)}deg", f"{r.uniform(0, 1):.2f}turn", f"{r.uniform(0, 7):.2f}rad", f"{r.randrange(400)}grad"])
        hexed = lambda: "#" + "".join(r.choice("0123456789abcdefABCDEF") for _ in range(r.choice([3, 4, 6, 6, 6, 8, 5])))
        alpha = lambda gap: r.choice(["", "", gap + r.choice([f"{r.uniform(0, 1):.2f}", f"{r.randrange(101)}%"])])
        good = lambda: r.choice([
            lambda: f"rgb({r.randrange(256)}, {r.randrange(256)}, {r.randrange(256)}{alpha(', ')})", lambda: f"rgb({r.randrange(256)} {r.randrange(256)} {r.randrange(256)}{alpha(' / ')})",
            lambda: f"hsl({r.randrange(361)}, {r.randrange(101)}%, {r.randrange(101)}%{alpha(', ')})", lambda: f"hsl({r.uniform(0, 360):.1f}deg {r.uniform(0, 100):.1f}% {r.uniform(0, 100):.1f}%{alpha(' / ')})",
            lambda: f"oklch({r.randrange(101)}% {r.uniform(0, 0.4):.3f} {r.randrange(361)}{alpha(' / ')})", lambda: f"oklch({r.uniform(0, 1):.3f} {r.randrange(101)}% {r.uniform(0, 360):.2f}deg{alpha(' / ')})",
        ])()
        some = lambda: r.choice([hexed, hexed, good, good, good, lambda: r.choice(self.colors)])()
        return r.choice([some, some, some, lambda: f"{some()} {r.choice(['on ', 'vs ', ''])}{some()}",
                         lambda: f"{r.choice(['rgb', 'rgba', 'hsl', 'hsla', 'oklch', 'oklcha', 'hwb'])}({r.choice([', ', ' ', ',', ' / ']).join(part() for _ in range(r.choice([2, 3, 3, 3, 4, 4, 5])))})"])()

    def soup(self):
        r = self.r
        return r.choice(["", " "]).join(r.choice([self.number(), r.choice(self.known), r.choice("+-*/%^()'\",.°$#=!?:")]) for _ in range(r.randrange(2, 7)))

    def damaged(self, text):
        r = self.r
        if not text:
            return text
        at = r.randrange(len(text))
        return r.choice([lambda: text[:at] + text[at + 1:], lambda: text[:at] + r.choice("0123456789 .,%+-()'aeimst/:") + text[at:], lambda: text[:at] + text[at + 1:at + 2] + text[at:at + 1] + text[at + 2:]])()


def generated(folder, words, seed, known):
    m = Maker(folder, words, seed)
    r = m.r
    made = [(PLAIN, q) for q in m.every_pair()]
    for city in m.cities:
        for q in [f"time in {city}", f"{city} time", f"3pm {city} in utc", f"9:30 in {city}"]:
            made += [(m.clock(), q), (m.clock(), q)]
    for make, count in [(lambda: m.cased(m.sum(2)), 12000), (lambda: m.cased(m.phrase()), 5000), (m.conversion, 14000), (m.date, 14000), (m.place, 8000), (m.color, 12000), (m.soup, 12000)]:
        made += [(m.clock(), make()) for _ in range(count)]
    seeds = known + r.sample(made, 6000)
    made += [(c, m.damaged(q)) for c, q in seeds for _ in range(3)]
    made += [(c, q[:n]) for c, q in known + r.sample(made, 3000) for n in range(1, min(len(q), 60))]
    made += [(m.clock(), w) for w in r.sample(words, min(20000, len(words)))]
    made += [(m.clock(), t[:n]) for t in TYPED for n in range(1, len(t) + 1)]
    made += [(m.clock(), " ".join(r.sample(words, r.randrange(2, 5)))) for _ in range(5000)]
    kept = list(dict.fromkeys((c, q) for c, q in made if q.strip() and not set("\t\n\r\x1f") & set(q)))
    return kept, m.cities
