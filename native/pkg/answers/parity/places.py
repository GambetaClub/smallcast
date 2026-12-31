import datetime
import random
import re
import zoneinfo

# Places the zone database files under another name.
SAME_CLOCK = {
    "America/Los_Angeles": ["San Francisco", "California", "San Diego", "Portland", "Seattle", "Las Vegas", "Pacific Time"],
    "America/Denver": ["Salt Lake City", "Mountain Time"], "America/Edmonton": ["Calgary"], "America/Chicago": ["Austin", "Dallas", "Houston", "Central Time"],
    "America/New_York": ["Boston", "Miami", "Atlanta", "Washington, DC", "Philadelphia", "Eastern Time"], "America/Toronto": ["Ottawa"], "America/Anchorage": ["Alaska"],
    "Europe/Rome": ["Italy", "Milan", "Venice", "Florence", "Naples"], "Europe/Paris": ["France"], "Europe/Berlin": ["Germany", "Munich", "Frankfurt"],
    "Europe/Madrid": ["Spain", "Barcelona"], "Europe/Amsterdam": ["Netherlands"], "Europe/Zurich": ["Switzerland", "Geneva"], "Europe/Stockholm": ["Sweden"],
    "Asia/Kolkata": ["India", "Mumbai", "Bangalore", "Delhi"], "Asia/Makassar": ["Bali"], "Asia/Shanghai": ["China", "Beijing", "Shenzhen"], "Asia/Tokyo": ["Japan", "Osaka", "Kyoto"],
    "Asia/Seoul": ["South Korea"], "Pacific/Auckland": ["New Zealand"],
}
SHORT = {"UTC": 0, "GMT": 0, "HST": -600, "AKST": -540, "AKDT": -480, "PST": -480, "PDT": -420, "MST": -420, "MDT": -360, "CST": -360, "CDT": -300, "EST": -300, "EDT": -240,
         "BST": 60, "WET": 0, "WEST": 60, "CET": 60, "CEST": 120, "EET": 120, "EEST": 180, "MSK": 180, "GST": 240, "IST": 330, "SGT": 480, "HKT": 480, "JST": 540, "KST": 540,
         "AWST": 480, "ACST": 570, "ACDT": 630, "AEST": 600, "AEDT": 660, "NZST": 720, "NZDT": 780}


def zone_of(label, spellings):
    for zone, names in SAME_CLOCK.items():
        if label in names:
            return zone
    tails = {z.split("/")[-1].replace("_", " ").lower(): z for z in zoneinfo.available_timezones() if "/" in z}
    return next((tails[s] for s in spellings if s in tails), None)


def seconds(zone, instant):
    return int(datetime.datetime.fromtimestamp(instant, zone).utcoffset().total_seconds())


def changes(zone, start, stop):
    found, at, step = [], start, 7 * 86400
    while at < stop:
        if seconds(zone, at) != seconds(zone, at + step):
            low, high = at, at + step
            while high - low > 1:
                middle = (low + high) // 2
                low, high = (middle, high) if seconds(zone, middle) == seconds(zone, low) else (low, middle)
            found.append(high)
        at += step
    return found


def read_offset(text):
    sign, hours, minutes = re.search(r"\(UTC([+-])(\d+)(?::(\d\d))?\)", text).groups()
    return (1 if sign == "+" else -1) * (int(hours) * 3600 + int(minutes or 0) * 60)


def cities(answers, spellings, start, stop):
    day = lambda at: (str(at), "0", "24", "ymd", ",")
    named = {word: a[3].split(" (")[0] for word, a in zip(spellings, answers([(day(start), f"time in {w}") for w in spellings]))}
    wrong, asked, unknown, cache = [], [], [], {}
    for word, label in named.items():
        if label in SHORT:
            asked.append((word, start, SHORT[label] * 60))
            continue
        name = zone_of(label, [w for w, other in named.items() if other == label])
        if not name:
            unknown.append((word, label))
            continue
        zone = zoneinfo.ZoneInfo(name)
        if name not in cache:
            instants = [t for c in changes(zone, start, stop) for t in (c - 1, c)] + [start, stop]
            cache[name] = [(t, seconds(zone, t)) for t in instants]
        asked += [(word, t, want) for t, want in cache[name]]
    for (word, at, want), a in zip(asked, answers([(day(at), f"time in {word}") for word, at, _ in asked])):
        if read_offset(a[3]) != want:
            wrong.append((word, at, want, a[3]))
    return len(asked), wrong, unknown


def local_zones(answers, seed):
    r = random.Random(seed)
    asked = []
    for name in sorted(z for z in zoneinfo.available_timezones() if "/" in z):
        zone = zoneinfo.ZoneInfo(name)
        found = changes(zone, 0, 2_200_000_000)
        near = [t for c in r.sample(found, min(6, len(found))) for t in (c - 1, c)]
        asked += [((str(t), name, "24", "ymd", ","), seconds(zone, t)) for t in near + [r.randrange(-3_000_000_000, 4_000_000_000) for _ in range(12)]]
    wrong = []
    for (c, want), a in zip(asked, answers([(c, "time in utc") for c, _ in asked])):
        minutes = abs(want) // 60
        gap = "same as local" if want == 0 else " ".join(filter(None, [f"{minutes // 60}h" if minutes >= 60 or not minutes else "", f"{minutes % 60}m" if minutes % 60 else ""])) + (" behind" if want > 0 else " ahead")
        if not a[3].endswith("  ·  " + gap):
            wrong.append((c, want, a[3]))
    return len(asked), wrong
