"""Gives both programs the same made-up and damaged answers and lists every difference.

The base answers follow the shape each service documents; none was recorded from a service.
usage: compare.py OURS THEIRS WORK SWITCHBLADE_SOURCE
"""
import copy
import json
import random
import re
import subprocess
import sys
from pathlib import Path

NOW = 1_795_618_800
rng = random.Random(20261230)


def forecast():
    days = ["2026-11-%02d" % d for d in range(25, 30)]
    hours = ["2026-11-25T%02d:00" % h for h in range(24)] + ["2026-11-26T%02d:00" % h for h in range(12)]
    some = lambda lo, hi: [round(rng.uniform(lo, hi), 2) for _ in hours]
    return {
        "utc_offset_seconds": rng.choice([0, 3600, -28800, 19800]),
        "current": {"time": "2026-11-25T%02d:15" % rng.randrange(24), "temperature_2m": round(rng.uniform(-30, 45), 2),
                    "apparent_temperature": round(rng.uniform(-30, 45), 2), "relative_humidity_2m": rng.randrange(101),
                    "weather_code": rng.choice([0, 1, 2, 3, 45, 51, 56, 61, 71, 80, 95, 99, 7]), "is_day": rng.choice([0, 1, True, False]),
                    "wind_speed_10m": round(rng.uniform(0, 90), 1), "wind_direction_10m": rng.randrange(361)},
        "hourly": {"time": hours, "temperature_2m": some(-30, 45), "weather_code": [rng.choice([0, 2, 61, 95]) for _ in hours],
                   "precipitation_probability": [rng.randrange(101) for _ in hours], "is_day": [rng.choice([0, 1]) for _ in hours],
                   "apparent_temperature": some(-30, 45), "relative_humidity_2m": some(0, 100),
                   "wind_speed_10m": some(0, 90), "wind_direction_10m": some(0, 360)},
        "daily": {"time": days, "weather_code": [rng.choice([0, 3, 63, 80]) for _ in days],
                  "temperature_2m_max": [round(rng.uniform(0, 40), 1) for _ in days], "temperature_2m_min": [round(rng.uniform(-20, 20), 1) for _ in days],
                  "precipitation_probability_max": [rng.randrange(101) for _ in days],
                  "sunrise": [d + "T07:12" for d in days], "sunset": [d + "T16:55" for d in days]},
    }


def backup():
    series = []
    for i in range(rng.choice([3, 20, 60])):
        at = NOW - 3600 + i * 3600
        day, seconds = divmod(at, 86400)
        from datetime import datetime, timezone
        stamp = datetime.fromtimestamp(at, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        block = {"summary": {"symbol_code": rng.choice(["clearsky_day", "cloudy", "lightrain", "heavysnow_night", "partlycloudy_night", "rainshowers_day", "fog", "thunder", "sleet", ""])},
                 "details": {"precipitation_amount": rng.choice([0, 0.005, 0.4, 3, 50])}}
        series.append({"time": stamp, "data": {"instant": {"details": {"air_temperature": round(rng.uniform(-30, 40), 1), "relative_humidity": round(rng.uniform(0, 100), 1),
                       "wind_speed": round(rng.uniform(0, 30), 1), "wind_from_direction": round(rng.uniform(0, 360), 1)}}, rng.choice(["next_1_hours", "next_6_hours", "next_12_hours"]): block}})
    return {"properties": {"timeseries": series}}


def places():
    names = ["Springfield", "São Paulo", "Ōsaka", "A", "x" * 100, "Singapore"]
    return {"results": [{"name": rng.choice(names), "latitude": round(rng.uniform(-89, 89), 4), "longitude": round(rng.uniform(-179, 179), 4),
                         "admin1": rng.choice(["", "Oregon", "Singapore", "Springfield"]), "country": rng.choice(["", "Japan", "Singapore"]),
                         "country_code": rng.choice(["", "US", "JP"]), "timezone": "Etc/UTC"} for _ in range(rng.randrange(0, 9))]}


def address():
    return {"success": rng.choice([True, True, False]), "latitude": rng.choice([51.5, "48.85", 0, 200]), "longitude": rng.choice([-0.12, "2.35", 0]),
            "city": rng.choice(["", "Testville", "Elsewhere"]), "region": rng.choice(["", "Testshire", "Testville"]), "timezone": {"id": "Etc/UTC", "offset": 0}}


def quote():
    n = rng.choice([0, 1, 2, 10, 47, 48, 49, 200])
    base = rng.choice([0.0000031, 0.02, 0.9999, 1.0, 137.5, 98425.0, 1.5e12])
    closes = [None if rng.random() < .1 else base * rng.uniform(.8, 1.2) for _ in range(n)]
    meta = {"regularMarketPrice": base, "chartPreviousClose": base * .99, "previousClose": base * .98, "regularMarketDayLow": base * .9,
            "regularMarketDayHigh": base * 1.1, "fiftyTwoWeekLow": base * .5, "fiftyTwoWeekHigh": base * 2, "regularMarketVolume": rng.choice([0, 999, 1500, 42840000, 34600000000]),
            "gmtoffset": rng.choice([0, -18000, 3600]), "shortName": rng.choice(["Acme Corporation", "", "A\tB\nC", "é" * 200]), "longName": "Acme Long Name",
            "currency": rng.choice(["USD", "GBp", "EUR", "CHF", ""]), "exchangeName": "NMS"}
    for key in list(meta):
        if rng.random() < .15 and key != "regularMarketPrice":
            del meta[key]
    return {"chart": {"result": [{"meta": meta, "timestamp": [1795618800 + i * 300 for i in range(n)], "indicators": {"quote": [{"close": closes}]}}], "error": None}}


CODES = "USD EUR GBP JPY CAD AUD CHF CNY KRW INR MXN SEK SGD HKD IDR HUF BRL NGN ARS CUP TRY ALL ZAR VND".split()


def fiat():
    return {"result": "success", "time_last_update_unix": NOW - 5000, "rates": {c: (1 if c == "USD" else rng.choice([0.5, 0.92, 1.37, 18.2, 154.3, 16000, 25000.5])) for c in CODES}}


def fiat_backup():
    return {"date": "2026-11-25", "rates": {c: rng.uniform(.3, 900) for c in CODES[1:]}}


def coins():
    return {"data": {"currency": "USD", "rates": {c: str(rng.choice([0.0000102, 0.00028, 0.0047, 0.42, 1, 2.5])) for c in "BTC ETH SOL XRP BNB ADA DOGE AVAX DOT LINK LTC BCH USDC USDT".split()}}}


def coins_backup():
    ids = "bitcoin ethereum solana ripple binancecoin cardano dogecoin avalanche-2 polkadot chainlink litecoin bitcoin-cash usd-coin tether".split()
    return {i: {"usd": rng.choice([0.0004, 1, 37.5, 98425])} for i in ids}


def google():
    words = ["Hola", " mundo", "¿Qué tal?", "\n", "  ", "“quoted”", "👨‍👩‍👧", "a\tb"]
    return [[[rng.choice(words), "x", None, None, rng.randrange(9)] for _ in range(rng.randrange(0, 6))], None, rng.choice(["en", "zh-CN", "iw", None, 5])]


ODD = [None, True, False, 0, -1, 1e308, -1e308, 9223372036854775807, 9223372036854775808, 1e-320, 12.5, "", "12.5", " 7 ", "NaN", "\t\n", "x" * 3000, [], {}, [None], {"a": 1}, "💥"]


def mutate(doc):
    """Damages one to four places of a parsed answer."""
    doc = copy.deepcopy(doc)
    for _ in range(rng.choice([1, 1, 2, 4])):
        spots = []
        def walk(node):
            keys = node.keys() if isinstance(node, dict) else range(len(node)) if isinstance(node, list) else []
            for k in list(keys):
                spots.append((node, k))
                walk(node[k])
        walk(doc)
        if not spots:
            return rng.choice(ODD)
        node, k = rng.choice(spots)
        choice = rng.random()
        if choice < .25:
            del node[k]
        elif choice < .9 or not isinstance(node, list):
            node[k] = rng.choice(ODD)
        else:
            del node[k:]
    return doc


def damaged(doc):
    text = json.dumps(doc, ensure_ascii=rng.random() < .5)
    kind = rng.random()
    if kind < .6:
        return json.dumps(mutate(doc), ensure_ascii=rng.random() < .5)
    if kind < .75:
        return text[:rng.randrange(len(text) + 1)]
    if kind < .8:
        return "<!DOCTYPE html><html><body>503 Service Unavailable</body></html>"
    if kind < .9:
        at = rng.randrange(len(text))
        return text[:at] + rng.choice(["}", "{", ",", '"', "\\", "\x00", "[[[[", "Infinity", "01", "\\ud800"]) + text[at:]
    return rng.choice(["", " ", "[" * 200 + "]" * 200, "[" * 5000, '{"a":' * 500, "null", "42", '"text"', "{}", "[]", text + text, "\ufeff" + text])


AMOUNTS = ["10", "10k", "1.5m", "2 million", "1,000", "1.234,56", "0,5", "100", "-50", "+3", "10_000", "0", ".5", "1e3", "999999999999", "0.0000001", "1.001k", "5 bn", "7t"]
UNITS = "usd eur gbp jpy cad aud chf cny krw inr mxn sek sgd hkd idr huf brl ngn ars cup try all zar vnd USD EUR ALL TRY Usd btc eth sol xrp doge usdt dot link bitcoin bitcoins euros dollars yen naira pounds kg m t lb xyz".split()
SIGNS = ["$", "€", "£", "¥", "₹", "₩", "₦", "R$", "Rp"]
JOINS = [" to ", " in ", " as ", " into ", " = ", "->", " → ", " t", " i", " ", " per ", " to"]


def conversion():
    amount = rng.choice(AMOUNTS)
    start = rng.choice([rng.choice(SIGNS) + amount, amount + " " + rng.choice(UNITS), amount + rng.choice(UNITS), amount + rng.choice(SIGNS), "-" + rng.choice(SIGNS) + amount])
    if rng.random() < .2:
        return start
    return start + rng.choice(JOINS) + rng.choice(UNITS + SIGNS + ["eu", "us", "bit", "pou", ""])


def symbol():
    return "$" + "".join(rng.choice("abcXYZ09.-^ $") for _ in range(rng.randrange(0, 15))) if rng.random() < .8 else rng.choice(["$btc", "$ETH", "$brk.b", "$^gspc", "AAPL", " $aapl ", "$", "$$x", "$50", "$1.5m", "$100 to eur", "$a b", "$dogecoin", "$é"])


def literals(source):
    """The string literals of Switchblade's own tests of these features."""
    found = []
    for name in ["weather/weather_tests", "weather/weather_net_tests", "widgets/rates_tests", "widgets/stocks_tests", "widgets/stocks_net_tests",
                 "translator/translator_tests", "translator/translator_net_tests", "calc/convert_tests", "calc/convert_edge_tests", "calc/convert_expr_tests"]:
        text = (source / "src" / (name + ".blood")).read_text()
        found += re.findall(r'r#"(.*?)"#', text, re.S)
        for body in re.findall(r'(?<![r#])"((?:[^"\\\n]|\\.)*)"', text):
            if "$" in body and re.search(r"(?<!\\)\$[{a-z_A-Z]", body) and not body.startswith("$"):
                continue
            try:
                found.append(json.loads('"' + body + '"'))
            except ValueError:
                pass
    return sorted(set(found))


def cases(source):
    out = []
    def add(op, a="", b="", n=0, m=0):
        out.append((op, a, b, n, m))
    shapes = {"forecast": forecast, "backup": backup, "places": places, "address": address, "quote": quote, "fiat": fiat, "fiatb": fiat_backup, "coins": coins, "coinsb": coins_backup, "google": google, "summary": forecast}
    for op, make in shapes.items():
        for i in range(1500):
            doc = make()
            text = json.dumps(doc) if i < 300 else damaged(doc)
            add(op, text, "Paris, France" if op in ("forecast", "backup") else rng.choice(["AAPL", "BTC-USD", "BRK.B"]), rng.randrange(12), NOW + rng.choice([0, -7200, 3600 * 5, 10 ** 7]))
    theirs = literals(source)
    for text in theirs:
        if text.lstrip()[:1] in ("{", "["):
            for op in shapes:
                add(op, text, "AAPL", rng.randrange(2), NOW)
        else:
            add("convert", text)
            add("symbol", text)
            add("sent", text)
    for _ in range(12000):
        add("convert", conversion())
    for _ in range(3000):
        add("symbol", symbol())
    for _ in range(600):
        add("sent", rng.choice(["", " ", "  hi  ", "\n\n", "\u2003\u00a0", "é" * 2500, "a" * 4799 + "é", "x" * 6000, " word " * 900, "line one\nline two\n"]) + rng.choice(["", " ", "z"]))
    for code in range(0, 110):
        add("labels", "2026-11-%02dT%02d:00" % (rng.randrange(1, 31), rng.randrange(24)), "", code)
    for _ in range(4000):
        size = rng.choice([0, 1, 9, 100, 12595, 26247, 10 ** 9, 4 * 10 ** 13])
        base = rng.choice([size, size + rng.randrange(-500, 500), 0, 1, size // 2])
        add("price", "x" * rng.randrange(2, 13), rng.choice(["USD", "EUR", "GBP", "GBp", "GBX", "JPY", "CNY", "NGN", "CHF", "CAD", ""]), rng.choice([size, -size]), base)
    return out, theirs


def run(program, path, work, count):
    """Runs to the end, noting the cases that stop the program."""
    answers, start = {}, 0
    while start < count:
        done = subprocess.run([program, str(path), str(start), str(work / "fiat.json"), str(work / "coins.json")], capture_output=True, timeout=900)
        last = start - 1
        for line in done.stdout.decode("utf-8", "replace").split("\n"):
            if "\t" in line:
                number, text = line.split("\t", 1)
                if number.isdigit():
                    answers[int(number)] = text
                    last = int(number)
        if done.returncode == 0:
            break
        answers[last + 1] = "STOPPED " + done.stderr.decode("utf-8", "replace").strip().split("\n")[0]
        start = last + 2
    return answers


RULES = """first=send new
same again=wait
for both=true true
answered twice=true
young=fresh 98
old=send with old
after failure=refused 29
after 30s=send with old
twice as long=refused 59
closed=true
late reply=true
cut off=false
http://open.er-api.com/v6/latest/USD=false
https://open.er-api.com.example/v6/latest/USD=false
https://example.com/=false
https://ipwho.is.example/=false
https://open.er-api.com/v6/latest/USD#x=false
file:///etc/passwd=false
https://ipwho.is/ x=false
https://translate.googleapis.com/translate_a/single?client=gtx=true
carry out elsewhere=0
carry out too large=0 false
typing 1=
typing 10k USD=
typing 10k USD in EUR=
typing 1 btc=
typing $=
typing $a=
typing $aapl=
typing $btc=
a range before asking=
money enter=open.er-api.com;
coin enter=api.coinbase.com;
quote enter=query1.finance.yahoo.com;
quote close=1
weather with no city=
units=
refresh=
location asked for=ipwho.is;
weather with a city=api.open-meteo.com;
translate opened on a selection=
typing there=
a new language=
a timer nobody set=
translate enter=translate.googleapis.com;
typing after enter=
after the pause=translate.googleapis.com;
"""


def rules(ours, work):
    path = work / "rules.txt"
    path.write_text("rules 00 00 0 0\n")
    got = run(ours, path, work, 1).get(0, "").replace("\\n", "\n")
    want, have = RULES.strip().split("\n"), got.strip().split("\n")
    wrong = [(w, h) for w, h in zip(want, have) if w != h] + [("lines", f"{len(want)} != {len(have)}")] * (len(want) != len(have))
    print(f"gate and privacy rules: {len(want)} checked, {len(wrong)} wrong")
    for w, h in wrong[:8]:
        print(f"  want {w!r}\n  got  {h!r}")


def main():
    ours, theirs, work, source = sys.argv[1], sys.argv[2], Path(sys.argv[3]), Path(sys.argv[4])
    every, their_literals = cases(source)
    hexed = lambda s: s.encode("utf-8", "replace").hex() or "00"
    path = work / "cases.txt"
    path.write_text("".join(f"{op} {hexed(a)} {hexed(b)} {n} {m}\n" for op, a, b, n, m in every))
    state = random.getstate()
    (work / "fiat.json").write_text(json.dumps(fiat()))
    (work / "coins.json").write_text(json.dumps(coins()))
    random.setstate(state)
    a, b = run(ours, path, work, len(every)), run(theirs, path, work, len(every))
    rules(ours, work)
    totals, different = {}, {}
    for i, case in enumerate(every):
        op = case[0]
        totals[op] = totals.get(op, 0) + 1
        if a.get(i) != b.get(i):
            different.setdefault(op, []).append((case, a.get(i), b.get(i)))
    print(f"{len(every)} cases, {len(their_literals)} strings from Switchblade's tests")
    for op, total in totals.items():
        print(f"  {op:9} {total:6} cases  {len(different.get(op, [])):6} differ")
    stopped = [(every[i][0], v) for i, v in a.items() if v.startswith("STOPPED")]
    if __import__('os').environ.get('DUMP'):
        Path(__import__('os').environ['DUMP']).write_text(json.dumps([[r[0][0], r[0][1], r[0][2], r[0][3], r[1], r[2]] for rows in different.values() for r in rows]))
    print(f"ours stopped on {len(stopped)}; theirs stopped on {sum(v.startswith('STOPPED') for v in b.values())}")
    for op, rows in different.items():
        for case, got, want in rows[:int(__import__('os').environ.get('SHOW', '3'))]:
            print(f"\n[{op}] a={case[1][:300]!r} b={case[2]!r} n={case[3]}\n   ours  : {str(got)[:400]}\n   theirs: {str(want)[:400]}")
    for op, text in stopped[:5]:
        print("STOPPED", op, text)


main()
