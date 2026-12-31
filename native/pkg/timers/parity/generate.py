import datetime
import random
import sys

KEYWORDS = ["timer", "countdown", "pomodoro", "stopwatch", "start stopwatch", "alarm", "remind me", "remind", "reminder", "", "Timer", "ALARM", "Remind Me", "timers", "alarmx"]
LENGTHS = ["5", "5m", "1h30", "1h 30", "1h30m", "90s", "1:30", "1:02:03", "1:75", "45 seconds", "2 hours", "1.5 hours", "1.5.5", "1.125m 2.5s", "0.2s 0.2s", "0", "0m", "25h", "24h", "24h 1s", "86400s", "123456", "99999", "10 min", "1 hour, 30 minutes", "1h, 30m", "10m 2", "1h 90", "1h, 30", "5x", "5 x", "-5", "5-", "1d", "3 secs", "7HR"]
CLOCKS = ["7am", "7:30am", "7:30 am", "12pm", "12am", "12:00 p.m.", "1 P.M.", "noon", "midnight", "14:30", "23:59", "00:00", "9:05", "25:00", "13pm", "0am", "7", "7:5", "7:60", "at 5pm", "at 17:00", "at noon", "5pm,"]
DAYS = ["today", "tomorrow", "tmr", "tmrw", "monday", "tue", "weds", "thurs", "friday", "sat", "sunday", "next fri", "this mon", "next monday", "on friday", "on mar 20", "mar 20", "20 march", "20th mar", "mar 20 2027", "mar 20th, 2028", "2027-04-01", "2028-02-29", "2027-02-29", "7/8", "8/7", "12/31", "12/31/2027", "31/12/27", "feb 30", "feb 29", "dec 31", "jan 1", "may", "may 5", "-1 mar", "friday mar 19", "friday mar 20", "2020-01-01", "2035-01-01", "next", "this", "on"]
INS = ["in 5m", "in 20 minutes", "in 1h 30m", "in 2 hours", "in 3 days", "in 1d", "in 366 days", "in 367 days", "in 400 days", "in 0 days", "in 25h", "in 5", "in", "in x", "In 90s"]
LABELS = ["", "tea", "Pasta al dente", "to call the bank", "to", "to  water plants", "meetings, sync", "second-half", "s-tier", "-flag", "- dash", ": colon", ", comma", "; semi", ":)", "café ☕ crème brûlée with a very long tail that goes on", "ünïcödé ünïcödé ünïcödé ünïcödé", "30 pushups", "3pm", "a|b", "İstanbul", "x\ty"]
SEPARATORS = [" ", " ", " ", ", ", ": ", " - ", "; ", "  ", "", ",", ":"]


def query(r):
    pick = r.choice
    keyword = pick(KEYWORDS)
    shape = r.randrange(10)
    if shape == 0:
        parts = [keyword, pick(LENGTHS), pick(LABELS)]
    elif shape == 1:
        parts = [keyword, pick(CLOCKS), pick(LABELS)]
    elif shape == 2:
        parts = [keyword, pick(DAYS), pick(CLOCKS), pick(LABELS)]
    elif shape == 3:
        parts = [keyword, pick(CLOCKS), pick(DAYS), pick(LABELS)]
    elif shape == 4:
        parts = [keyword, pick(DAYS), pick(LABELS)]
    elif shape == 5:
        parts = [keyword, pick(INS), pick(LABELS)]
    elif shape == 6:
        parts = [pick(["remind me to", "remind to", "reminder to", "alarm to"]), pick(LABELS), pick(CLOCKS + DAYS + INS), pick(["", "", pick(CLOCKS), pick(DAYS)])]
    elif shape == 7:
        parts = [pick(LENGTHS), pick(LABELS)]
    elif shape == 8:
        parts = [keyword, pick(LABELS)]
    else:
        parts = [pick(KEYWORDS + LENGTHS + CLOCKS + DAYS + LABELS) for _ in range(r.randrange(1, 6))]
    text = ""
    for part in parts:
        if part:
            text = text + (pick(SEPARATORS) if r.random() < 0.3 else " ") + part if text else part
    if r.random() < 0.04 and text:
        at = r.randrange(len(text))
        text = text[:at] + pick(" ,.:-/0123456789apm") + text[at + 1:]
    if r.random() < 0.05:
        text = "  " + text + " "
    return text.replace("\t", "\\t")


def startable(r):
    return r.choice([
        "timer " + r.choice(["5m", "1h30", "90s", "25m", "3s", "1h 2m 59s"]) + " " + r.choice(LABELS[:8]),
        "stopwatch " + r.choice(LABELS[:6]),
        "alarm " + r.choice(["7am", "14:30", "noon", "tomorrow 8am", "friday", "mar 20 3pm", "2027-12-01 9:00"]) + " " + r.choice(LABELS[:4]),
        "remind me " + r.choice(["in 20 minutes", "at 5pm", "in 3 days", "tomorrow", "friday at 2pm"]) + " " + r.choice(LABELS[:5]),
        "pomodoro",
    ]).replace("\t", "\\t")


def moment(r):
    day = datetime.date(2026, 6, 1) + datetime.timedelta(days=r.randrange(1200))
    second = r.choice([0, 1, 7 * 3600, 36000, 43200, 86399, r.randrange(86400)])
    return int(datetime.datetime(day.year, day.month, day.day, tzinfo=datetime.timezone.utc).timestamp()) + second


def session(r, lines):
    now = moment(r)
    zone = r.choice([0, -18000, 3600, 19800, 46800, -43200, -34200])
    count = 0

    def add(op, *args):
        lines.append("\t".join([op, str(now), str(zone)] + [str(a) for a in args]))

    for _ in range(r.randrange(8, 40)):
        roll = r.random()
        item = r.randrange(5)
        if roll < 0.10:
            add("read", query(r))
        elif roll < 0.18:
            add("view", query(r))
        elif roll < 0.32:
            add(r.choice(["root", "enter"]) if False else "root", startable(r))
        elif roll < 0.38:
            add("enter", item, query(r) if r.random() < 0.5 else "")
        elif roll < 0.56:
            now += r.choice([0, 1, 1, 2, 3, 30, 59, 60, 299, 300, 301, 1500, 3599, 3600, r.randrange(1, 20000), 86400, r.randrange(1, 400000)])
            add("tick")
        elif roll < 0.66:
            add("toggle", item)
        elif roll < 0.73:
            add("add", item, r.choice([60, 60, -60, -400, 3600, 100000]))
        elif roll < 0.78:
            add("restart", item)
        elif roll < 0.84:
            add("snooze", item, r.choice([300, 300, 1, 86400, 40000000]))
        elif roll < 0.90:
            add("lap", item)
        elif roll < 0.93:
            add("remove", item)
        elif roll < 0.95:
            add("clear")
        else:
            later = r.choice([0, 1, 60, 600, 7200, 100000, r.randrange(1, 500000)])
            add("reload", later)
            now += later


def main():
    r = random.Random(int(sys.argv[2]))
    lines = []
    for n in range(int(sys.argv[1])):
        lines.append(f"session\t{n}")
        session(r, lines)
    sys.stdout.write("\n".join(lines) + "\n")


main()
