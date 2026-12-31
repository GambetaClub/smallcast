import base64, ipaddress, json, random, subprocess, sys, urllib.parse, uuid, collections, re, os

OURS, THEIRS, WORK = sys.argv[1], sys.argv[2], sys.argv[3]
SEED = int(os.environ.get("SEED", "1"))
SCALE = int(os.environ.get("SCALE", "1"))
R = random.Random(SEED)
NOW = 1700000000

def b64(s, url=False, pad=True):
    raw = s if isinstance(s, bytes) else s.encode()
    out = (base64.urlsafe_b64encode if url else base64.b64encode)(raw).decode()
    return out if pad else out.rstrip("=")

def jwt(payload, header='{"alg":"HS256","typ":"JWT"}', sig="sig", url=True, pad=False):
    return f"{b64(header, url, pad)}.{b64(payload, url, pad)}.{sig}"

# Inputs taken from the reference's test files.
TABLE = [
 "0 9 * * 1-5", "*/15 * * * *", "0 0 * * 0", "one two three four five", "*/1 * * * *", "0 */1 * * *", "0 * * * *", "5 * * * *",
 "05 * * * *", "30 * * * *", "0,30 * * * *", "0 9 * * *", "5 0 * * *", "5 13 * * *", "5 9-17 * * *", "*/5 9 * * *", "5 */2 * * *",
 "*/15 9-17 * * 1-5", "*/5 * * * 1-5", "5 * * * 1", "0 0 0 * *", "0 0 * 0 *", "0 0 0-5 * *", "0 0 0,15 * *", "0 0 * 0-3 *",
 "0 0 * 1,0 *", "0 0 */0 * *", "0 0 1 1 *", "0 0 */2 */3 *", "0 0 * * 7", "0 0-23 1 */2 1", "0 9 1 */2 1", "0 9 */2 1 1",
 "0 9 1 1 */2", "0 9 1 1 1", "0 0 29 2 *", "0 0 31 2 *", "0 0 30 2 *", "0 0 31 4,6,9,11 *", "0 0 31 2 1", "0 0 29 2 */7", "*/1 */1 * * *",
 "uuid", "uuid4", "guid", "pw", "password", "genpass", "  PW ", "p", "2 + 2", "b64 hello", "unb64 aGVsbG8=", "unb64 ab=c", "unb64 a==b", "unb64 ====",
 "/////w==", "unb64 /////w==", "Y2Fmw6k=", "10.0.0.0/24", "url decode a%20b", "url encode a b", "URL  DECODE  a%20b", "url a b", "url decode",
 '{"a b":1,"a  b":2}', '{"a  b":1,"a b":2}', '{\n  "a  b" :  1,\n  "c\\"  d": "x   y",\n  "e\\\\":   2\n}', '{"k":"' + "é" * 80 + '"}',
 '{"id":7,"name":"blade","ok":true,"tags":["ui","gpu"]}', "[10, 20, 30]",
 "https://shop.example.com/items/view?q=liquid+glass&utm_source=newsletter&fbclid=abc123#specs",
 "https://x.com/search?q=hi&s=20&t=abc", "https://youtube.com/watch?v=abc&t=42", "example.com", "https://example.com",
 "https://example.com/docs/intro", "https://example.com/?", "https://example.com/#", "gh", "gh switchblade",
 "b64 hello?", "aGVsbG8gd29ybGQ=", "2+2=",
 jwt('{"sub":"kit","exp":1700010800}', '{"alg":"HS256"}', url=False, pad=True),
 "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJ1IiwiZXhwIjoxNzAwMDAwMDAwLjV9.c2ln",
 jwt('{"sub":"u","exp":1700007200.5}'), jwt('{"sub":"u","exp":1699996400.0}'), jwt('{"sub":"u"}'),
 jwt('{"sub":"kit \\"ops\\"","exp":1700010800}'), jwt('{"sub":'),
 jwt('{"sub":"user_42","iss":"auth.example.com","exp":1700010800,"role":"admin"}', sig="sig_bytes_xyz"),
 jwt('{"sub":"stale","exp":1699996400}'), jwt('{"sub":"u","iat":1699990000.25,"nbf":1699990000.5,"exp":1699996400.75}'),
 "1700000000", "1700000000123", "ts 1700000000", "epoch", "unix", "timestamp", "2023-11-14T22:13:20Z", "2023-11-14 22:13", "2023-11-14",
 "#ff8800", "rgb(255, 136, 0)", "hsl(32, 100%, 50%)", "oklch(70% 0.15 60)", "white on black", "#777 vs #fff", "coral",
]
# RFC 7519 section 3.1 and appendix A.1 token.
RFC7519 = ("eyJ0eXAiOiJKV1QiLA0KICJhbGciOiJIUzI1NiJ9.eyJpc3MiOiJqb2UiLA0KICJleHAiOjEzMDA4MTkzODAsDQogImh0dHA6Ly9leGFtcGxlLmNvbS9pc19yb290Ijp0cnVlfQ."
           "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk")
TABLE.append(RFC7519)
RFC4648 = [("", ""), ("f", "Zg=="), ("fo", "Zm8="), ("foo", "Zm9v"), ("foob", "Zm9vYg=="), ("fooba", "Zm9vYmE="), ("foobar", "Zm9vYmFy")]
TABLE += [f"b64 {a}" for a, _ in RFC4648 if a] + [f"unb64 {b}" for _, b in RFC4648 if b] + [b for _, b in RFC4648 if b]

UNI = ["a", "B", "z", "Q", "7", "0", " ", "  ", "\t", "\n", "\r\n", "_", "-", ".", ",", "'", "’", "/", "?", "#", "&", "=", "%", "+", "\"", "\\", "{", "}", "[", "]", ":", "*",
       "é", "É", "ß", "İ", "ı", "ſ", "K", "Σ", "ς", "ǅ", "ﬁ", "日本", "한", "👍", "👨‍👩‍👧", "🇺🇾", "é", "क्षि", "​", " ", "　", "\x0b", "\x7f", "\x01", "𝐀", "Ａ", "٣", "ª", "º", "Ⅻ"]
WORDS = ["hello", "world", "the", "open", "safari", "notes", "term", "calc", "file", "settings", "emoji", "window", "left", "half", "lock", "screen", "quit", "app",
         "utm", "json", "uuid", "eye", "unit", "time", "today", "red", "redo", "blue", "bluetooth", "tan", "table", "http", "url", "b64", "unb64", "pw", "epoch", "ts", "white", "rgb", "lime"]

def soup(n=None):
    return "".join(R.choice(UNI) if R.random() < 0.7 else R.choice(WORDS) for _ in range(R.randint(0, n if n is not None else 14)))

def mutate(s):
    s = list(s)
    for _ in range(R.randint(1, 3)):
        if not s: break
        i = R.randrange(len(s))
        k = R.randrange(5)
        if k == 0: del s[i]
        elif k == 1: s.insert(i, R.choice(UNI))
        elif k == 2: s[i] = R.choice(UNI)
        elif k == 3: s = s[:i]
        else: s.insert(i, s[i])
    return "".join(s)

def pad(s):
    return R.choice(["", "", "", " ", "  ", "\n", "\t "]) + s + R.choice(["", "", "", " ", "\r\n", "\t"])

def jvalue(d=0):
    k = R.randrange(9 if d < 3 else 6)
    if k == 0: return None
    if k == 1: return R.choice([True, False])
    if k == 2: return R.choice([0, -1, 7, 1700000000, 10**22, R.randint(-10**9, 10**9)])
    if k == 3: return R.choice([0.5, -2.25, 1e30, 1e-7, R.random()])
    if k in (4, 5): return soup(6)
    if k == 6: return [jvalue(d + 1) for _ in range(R.randint(0, 4))]
    return {R.choice(WORDS + ["", "a b", "é", "\n"]): jvalue(d + 1) for _ in range(R.randint(0, 4))}

def jdoc():
    v = [jvalue(1) for _ in range(R.randint(0, 4))] if R.random() < 0.4 else {R.choice(WORDS) + str(i): jvalue(1) for i in range(R.randint(0, 5))}
    return json.dumps(v, ensure_ascii=R.random() < 0.3, indent=R.choice([None, None, 1, 4]), separators=R.choice([(",", ":"), (", ", ": "), (" , ", " : ")]))

def gen_json():
    yield '[]'; yield '{}'
    for n in (1, 127, 128, 129, 300):
        yield "[" * n + "]" * n
        yield '{"a":' * n + "1" + "}" * n
    for bad in ['["\\ud800"]', '["\\udc00x"]', '["\\x"]', '["\t"]', '[01]', '[1.]', '[.1]', '[+1]', '[-]', '[1e]', '[NaN]', '[1E400]', '[tru]', '[truex]', '[1 2]', '[1,]', '{"a"}', '{"a":}', '{a:1}', '[] []', '[\x0b1]', '{"a":1,}', '[[]', '[}', '{]']:
        yield bad
    yield '["' + "x" * 32760 + '"]'; yield '["' + "x" * 32770 + '"]'; yield '["' + "é" * 200 + '"]'
    yield "[" + ",".join(["1"] * 100) + "]"
    for i in range(900 * SCALE):
        d = jdoc()
        yield pad(d) if i % 3 else mutate(d)

def gen_b64():
    for i in range(700 * SCALE):
        s = soup()
        raw = s.encode() if R.random() < 0.85 else bytes(R.randrange(256) for _ in range(R.randint(1, 20)))
        e = b64(raw, R.random() < 0.2, R.random() < 0.85)
        yield R.choice([e, e, "unb64 " + e, "b64 " + s, "UnB64 " + e, "B64 " + s])
        if i % 3 == 0: yield mutate(R.choice([e, "unb64 " + e, "b64 " + s]))

def gen_url():
    keys = ["q", "utm_source", "UTM_Medium", "fbclid", "gclid", "si", "s", "t", "id", "ref_url", "mc_cid", "v", "a%20b", "utm%5Fid", "fb%63lid", "%zz", "k+y", "é", "fbclİd", "%C4%B0", "%ff", ""]
    hosts = ["example.com", "x.com", "WWW.Twitter.com", "youtu.be", "a@x.com", "x.com:443", "[::1]", "", "ex.com.", "é.com"]
    for i in range(1200 * SCALE):
        q = "&".join(R.choice(keys) + R.choice(["=", "=", ""]) + urllib.parse.quote(soup(4), safe=R.choice(["", "+%", "/?"])) for _ in range(R.randint(0, 5)))
        u = R.choice(["https://", "http://", "HTTPS://", "Http://", "ftp://"]) + R.choice(hosts) + R.choice(["", "/", "/a/b%20c", "/é", "/%e2%82%ac", "/%ff", "/%2", "/p%"]) \
            + R.choice(["?", "?", ""]) + q + R.choice(["", "", "#", "#frag", "#a%20b?x=1"])
        yield pad(u) if i % 4 else mutate(u)
    for i in range(400 * SCALE):
        s = soup()
        yield R.choice(["url ", "URL ", "url encode ", "url decode ", "Url  Encode ", "url encode", "urlencode ", "url-decode "]) + s

def gen_jwt():
    for i in range(900 * SCALE):
        claims = []
        for name in ["sub", "email", "iss", "aud", "iat", "nbf", "exp", "role", "exp", "sub", "name", "scope", "list", "obj"]:
            if R.random() < 0.35:
                if name in ("iat", "nbf", "exp"):
                    base = NOW + R.choice([0, 1, -1, 59, -60, 3599, 3600, 90000, -90000, R.randint(-10**8, 10**8)])
                    v = R.choice([str(base), f"{base}.5", f'"{base}"', f"{base/1e9:.9f}e9", "1e30", "-1", "-0.0", "0.5", "9223372036854775807.9", "9223372036854775808", '"1700."', '"+5"', "null", "true", '""'])
                elif name in ("list",): v = json.dumps([jvalue(2) for _ in range(R.randint(0, 3))])
                elif name == "obj": v = json.dumps({"k": jvalue(2)})
                else: v = json.dumps(R.choice(["", soup(4), "kit@example.com", "u1", 5, None, [1], {"a": 1}]), ensure_ascii=R.random() < 0.5)
                claims.append(f'"{name}":{v}')
        if R.random() < 0.1: claims += [f'"c{j}":{j}' for j in range(40)]
        payload = "{" + R.choice([",", ", ", ",\n "]).join(claims) + "}"
        header = R.choice(['{"alg":"HS256","typ":"JWT"}', '{"alg":"none"}', '{}', '[1]', 'nope', '{"kid":"k1","x5c":["a"],"alg":"RS256","alg":"ES256","zip":null}',
                           "{" + ",".join(f'"h{j}":{j}' for j in range(20)) + "}"])
        t = jwt(payload, header, R.choice(["", "sig", "x" * 120, "a b", "é"]), R.random() < 0.8, R.random() < 0.3)
        yield pad(t) if i % 5 else mutate(t)

def gen_cidr():
    for i in range(900 * SCALE):
        def octet(): return R.choice([str(R.randint(0, 255)), str(R.choice([0, 10, 100, 127, 169, 172, 192, 198, 203, 224, 240, 255])), "007", "256", "", "+1", "1_0", "99999999999999999999"])
        def good(): return str(R.choice([0, 1, 2, 3, 10, 16, 18, 19, 31, 32, 51, 64, 88, 100, 113, 127, 168, 169, 192, 198, 203, 223, 224, 254, 255, R.randint(0, 255)]))
        o = [octet() if R.random() < 0.08 else good() for _ in range(R.choice([4] * 12 + [3, 5]))]
        t = ".".join(o) + "/" + R.choice([str(R.randint(0, 32))] * 8 + ["33", "024", "", "-1", "+8", "3 2"])
        yield pad(t) if i % 5 else mutate(t)

def cfield(lo, hi):
    def one():
        k = R.randrange(6)
        if k == 0: return str(R.randint(lo, hi))
        if k == 1: return f"{R.randint(lo, hi)}-{R.randint(lo, hi)}"
        return str(R.randint(max(0, lo - 1), hi + 1))
    k = R.randrange(10)
    if k < 4: return "*"
    if k == 4: return f"*/{R.randint(0, hi + 1)}"
    if k == 5: return ",".join(one() for _ in range(R.randint(1, 3)))
    if k == 6: return R.choice(["1-5", "0,6", "6,0", "0", "1", "29", "31", "2", "*/1", "05", "+1", "1-", "-1", "1,,2", "1--2", "*,1", "99999999999999999999"])
    return one()

def gen_cron():
    for i in range(2500 * SCALE):
        t = R.choice([" ", " ", " ", "  ", "\t"]).join([cfield(0, 59), cfield(0, 23), cfield(1, 31), cfield(1, 12), cfield(0, 7)])
        yield pad(t) if i % 6 else mutate(t)

def gen_time():
    for i in range(1200 * SCALE):
        n = R.choice([R.randint(10**9, 4102444800), R.randint(10**12, 4102444800000), R.randint(0, 10**17), 4102444800, 4102444801, 999999999, 253402300799, 253402300800])
        y, mo, d = R.choice([1970, 2023, 2024, 2100, 1, 9999, 0, 1600, 2262, 2263, 1677]), R.randint(0, 13), R.randint(0, 32)
        iso = f"{y:04d}-{mo:02d}-{d:02d}"
        iso2 = iso + R.choice(["T", "t", " ", "_"]) + f"{R.randint(0,24):02d}:{R.randint(0,60):02d}" + R.choice(["", f":{R.randint(0,60):02d}", ":07.1", ":07.123456789", ":07.1234567890", ":07."]) \
            + R.choice(["", "Z", "z", "+05:30", "-0800", "+14", "+24:00", "+05:60", " Z", "+5"])
        t = R.choice([str(n), iso, iso2, f"ts {n}", f"epoch  {n}", f"UNIX\t{n}", f"Timestamp", "EPOCH", "unix", f"ts{n}", f"ts {iso}", "tİmestamp"])
        yield pad(t) if i % 5 else mutate(t)

def gen_edges():
    yield "b64 " + "x" * 65532
    yield "b64 " + "x" * 65533
    yield "url " + "y" * 70000
    for digits in range(0, 14):
        for pads in range(0, 5):
            body = base64.b64encode(b"abcdefghij").decode().rstrip("=")[:digits] + "=" * pads
            yield "unb64 " + body
            yield body
            yield "unb64 " + " ".join(body)
    for p in range(0, 35):
        yield f"10.11.12.13/{p}"
        yield f"255.255.255.255/{p}"
    for lo, hi, at in [(0, 59, 0), (0, 23, 1), (1, 31, 2), (1, 12, 3), (0, 7, 4)]:
        for v in [lo - 1, lo, lo + 1, hi - 1, hi, hi + 1]:
            for shape in ["{v}", "*/{v}", "{v}-{v}", "{lo}-{v}", "{v}-{lo}", "{lo},{v}", "{v},"]:
                f = ["*"] * 5
                f[at] = shape.format(v=v, lo=lo)
                yield " ".join(f)
    for f in ["0 9 * * 0", "0 9 * * 6", "0 9 * * 7", "0 9 * * 0,6", "0 9 * * 6,0", "0 9 * * 1-5", "0 0 */1 * *", "*/1 */1 */1 */1 */1", "0 */1 * * *", "0 12 * * *", "0 0 * * *", "59 23 31 12 *"]:
        yield f
    for t in [999999999, 1000000000, 4102444799, 4102444800, 4102444801, 999999999999, 1000000000000, 4102444800000, 4102444800001, 100000000000, 99999999999, 253402300799, 253402300800, 9223372036, 9223372037]:
        yield str(t)
        yield f"ts {t}"
    for d in [-31536000, -86400, -86399, -3600, -3599, -60, -59, -1, 0, 1, 59, 60, 3599, 3600, 3660, 86399, 86400, 90000, 31535999, 31536000]:
        yield str(NOW + d)
        for claim in ["exp", "nbf", "iat"]:
            yield jwt('{"%s":%d,"sub":"edge"}' % (claim, NOW + d))
        yield jwt('{"exp":%d,"nbf":%d}' % (NOW + 100000, NOW + d))
    for n in range(90, 101):
        for ch in ["a", "é", "日", "👍", " "]:
            yield "[\"" + "x" * (n % 7) + ch * n + "\"]"
            yield "b64 " + "y" * (n % 5) + ch * n
            yield base64.b64encode((("z" * (n % 3)) + ch * (n // len(ch.encode()))).encode()).decode()
    for h in ["2023-02-28", "2023-02-29", "2024-02-29", "2100-02-29", "2000-02-29", "2023-04-31", "2023-12-31"]:
        yield h
        yield h + "T23:59:59.999+23:59"

NAMES = "red coral tomato crimson orange gold yellow lime green teal cyan aqua skyblue dodgerblue blue indigo rebeccapurple purple violet magenta fuchsia pink hotpink salmon brown tan beige ivory white silver gray grey slategray slategrey darkgray darkgrey charcoal black navy olive maroon turquoise lavender".split()

def gen_color():
    def num(hi):
        return R.choice([str(R.randint(0, hi)), f"{R.uniform(0, hi):.{R.randint(1,4)}f}", f"{R.randint(0,100)}%", f"{R.uniform(0,100):.2f}%", "-5", "+5", ".5", "5.", "1e3", str(hi + 1), "0000000000001"])
    def one():
        k = R.randrange(6)
        if k == 0: return "#" + "".join(R.choice("0123456789abcdefABCDEFg") if R.random() < 0.02 else R.choice("0123456789abcdefABCDEF") for _ in range(R.choice([3, 4, 6, 8, 3, 6, 5, 2])))
        if k == 1: return R.choice(NAMES + [n.upper() for n in NAMES[:5]] + ["pinK", "whİte", "salmon ", "reds"])
        sep = R.choice([", ", " ", ",", "  "])
        alpha = R.choice(["", "", sep + num(1), " / " + num(1), " / 50%", ", 0.5"])
        if k == 2: return R.choice(["rgb", "rgba", "RGB"]) + "(" + sep.join(num(255) for _ in range(3)) + alpha + ")"
        hue = lambda: num(360) + R.choice(["", "", "deg", "grad", "rad", "turn", "x"])
        if k in (3, 4): return R.choice(["hsl", "hsla"]) + "(" + sep.join([hue(), num(100), num(100)]) + alpha + ")"
        return "oklch(" + " ".join([num(1), R.choice([num(1), "0.15", "0.4", "100%", "0"]), hue()]) + alpha + ")"
    yield from NAMES
    for i in range(2500 * SCALE):
        t = one() if R.random() < 0.7 else one() + R.choice([" on ", " vs ", " ", "  on  ", "\ton ", " in "]) + one()
        yield pad(t) if i % 8 else mutate(t)

def gen_words():
    yield from ["uuid", "UUID", "Uuid4", "guid", "uuİd", "guİd", "PW", "Password", "GenPass", "pw ", "uuid 4", "p w"]
    for i in range(2500 * SCALE):
        yield soup(8)
    for w in WORDS + NAMES:
        for n in range(1, len(w) + 1):
            yield w[:n]

def gen_select():
    yield from ["don't", "O\u2019Neil", "a.b c-d e_f(g)h", "x" * 56, "x" * 57, "é" * 57, "👨‍👩‍👧" * 60]
    parts = ["camelCase", "PascalCase", "HTTPServer", "snake_case", "kebab-case", "XMLHttpRequest2", "iOS", "don't", "O’Neil", "éCole", "ǄEMAL", "ΣΟΦΙΑΣ", "İstanbul", "ﬁne", "naïve",
             "Straße", "ÉTÉ", "word", "Word", "WORD", "a1B2", "__init__", "--flag", "`code`", "a b", "&c", "100%"]
    yield ""; yield " "; yield "\n\n"; yield "a" * 3000
    for i in range(2000 * SCALE):
        k = R.randrange(8)
        if k == 0: s = soup(30)
        elif k == 1: s = R.choice([" ", "", "\n", "_", "-", "  "]).join(R.choice(parts) for _ in range(R.randint(1, 6)))
        elif k == 2: s = pad(jdoc())
        elif k == 3: s = pad(f"https://example.com/p?" + "&".join(R.choice(["utm_source=a", "q=%C3%A9", "fbclid=1", "id=2", "", "s=3"]) for _ in range(R.randint(0, 4))) + R.choice(["", "#f"]))
        elif k == 4: s = "\n".join(R.choice(["", "  ", "\t"]) + soup(5) + R.choice(["", "  ", "\r"]) for _ in range(R.randint(1, 5)))
        elif k == 5: s = "".join(chr(R.choice([R.randint(32, 126), R.randint(0xa0, 0x24f), R.randint(0x300, 0x36f), R.randint(0x370, 0x4ff), R.randint(0x900, 0x97f), R.randint(0x1100, 0x11ff), R.randint(0x1f300, 0x1f6ff), R.randint(0x1f1e6, 0x1f1ff), 0x200d, 0xfe0f, R.randint(0x2000, 0x20ff)])) for _ in range(R.randint(1, 25)))
        elif k == 6: s = urllib.parse.quote(soup(8), safe=R.choice(["", "%", "+"]))
        else: s = mutate(" ".join(R.choice(parts) for _ in range(R.randint(1, 4))))
        yield s

TITLES = ["strip tracking url", "pretty json", "uppercase", "lowercase", "title case", "kebab-case", "snake_case", "camelcase", "single line", "trim & clean", "wrap in backticks",
          "url encode", "url decode", "reverse", "monospace", "bold", "italic", "bold italic", "script", "bold script", "small caps", "strikethrough", "fraktur", "double-struck", "fullwidth"]
KEYS = sorted(set(" ".join(TITLES).split() + ("sel selection transform transforms font fonts fancy unicode mono teletype fixed sans strong heavy italics oblique emphasis cursive handwriting petite typography "
     "strike crossout crossed gothic blackletter medieval doublestruck blackboard hollow math wide vaporwave utm clean link params query format indent beautify allcaps caps case lower small capitalize headline "
     "slug slugify dash hyphen underscore identifier variable unwrap join collapse newline whitespace spaces inline quote markdown percent escape uri unurl unescape rev backwards flip mirror prettyjson in to as "
     "bolditalic bitalic bscript boldscript bold-script bold-italic double-struck scaps small-caps title-case camel-case camelcase snakecase snake-case kebabcase singleline single-line oneline cleanurl untrack strip-url backtick pretty-json urlencode urldecode url-encode url-decode").split()))

def qword():
    w = R.choice(KEYS + TITLES)
    if R.random() < 0.3: w = w[:R.randint(1, len(w))]
    if R.random() < 0.1: w = w.upper()
    if R.random() < 0.04: w = w.replace("s", "ſ", 1).replace("i", "İ", 1).replace("k", "K", 1)
    return w

def gen_inline():
    for t in TITLES + KEYS:
        yield t + " Hello World"
    for i in range(2000 * SCALE):
        q = " ".join(qword() for _ in range(R.randint(1, 3))) + R.choice([" ", "  ", "\t", " "]) + R.choice([soup(10), "fooBar baz", '{"a":1}', "https://a.com/?utm_x=1&b=2", "a%20b"])
        yield pad(q) if i % 6 else mutate(q)

def gen_queries():
    yield from ["", " ", "ab", "sel", "font", "fonts", "fancy", "unicode", "transform", "selection", "mono", "monospace", "upper", "rev", "in title", "to upper", "as bold", "bold italic", "UPPERCASE", "trim & clean", "wrap in backticks", "url-encode"]
    yield from TITLES
    yield from KEYS
    for i in range(1500 * SCALE):
        q = R.choice([" ", " ", "  "]).join(qword() for _ in range(R.choice([1, 1, 2, 2, 3, 4])))
        yield pad(q) if i % 10 else mutate(q)

SELECTIONS = ["don't O’Neil rock'n'roll l'été",
              "hello World", "https://example.com/?utm_source=a&q=1", '{"b":2,"a":[1]}', "  fooBar_baz-QUX  \n two ", "café İstanbul 👨‍👩‍👧", "[1,2", "x"]

def cases():
    out = []
    def add(op, a, b="", zone=0, now=NOW, rng=0):
        out.append((op, zone, now, rng, a, b))
    nows = lambda: R.choice([NOW, NOW, NOW, 0, 951827696, 1709164800 - 1, 1735689599, 4000000000, -100000, R.randint(0, 2**32)])
    seen = []
    for name, g in [("table", iter(TABLE)), ("json", gen_json()), ("b64", gen_b64()), ("url", gen_url()), ("jwt", gen_jwt()), ("cidr", gen_cidr()), ("cron", gen_cron()), ("time", gen_time()), ("color", gen_color()), ("words", gen_words()), ("edges", gen_edges())]:
        for t in g:
            z, n = (0, NOW) if name == "table" else (R.randrange(3), nows())
            add("answer", t, now=n, rng=R.randrange(3))
            add("inspect", t, zone=z, now=n)
    for t in gen_words():
        add("inline", t)
    for t in TABLE:
        add("inline", t)
    for t in gen_inline():
        add("inline", t)
    for s in SELECTIONS:
        add("apply", s)
    for s in gen_select():
        add("apply", s)
    add("apply", "a" * 1048576)
    add("apply", "a" * 1048577)
    add("offers", SELECTIONS[0], "sel " * 64)
    add("offers", SELECTIONS[0], "sel " * 65)
    queries = list(gen_queries())
    for i, q in enumerate(queries):
        add("offers", SELECTIONS[i % len(SELECTIONS)], q)
    for s in SELECTIONS:
        for q in queries[:120]:
            add("offers", s, q)
    return out

def run(binary, path, total):
    results, start, crashed = {}, 0, {}
    while start < total:
        p = subprocess.run([binary, path, str(start)], capture_output=True, timeout=600)
        for line in p.stdout.decode("utf-8", "surrogateescape").split("\n"):
            if "\t" in line:
                n, rest = line.split("\t", 1)
                results[int(n)] = rest
        if p.returncode == 0: break
        bad = max([n for n in results if n >= start], default=start - 1) + 1
        err = p.stderr.decode("utf-8", "replace").strip().split("\n")
        crashed[bad] = next((l for l in err if "trap" in l), err[0] if err else "?")
        results[bad] = "CRASH " + crashed[bad]
        start = bad + 1
        if len(crashed) > 200: sys.exit(f"{binary}: more than 200 crashes, last: {crashed[bad]}")
    return results, crashed

def unesc(s):
    return re.sub(r"\\(.)", lambda m: {"n": "\n", "r": "\r", "t": "\t", "\\": "\\"}[m.group(1)], s)

def expected_difference(case, theirs, ours):
    op = case[0]
    text = case[4]
    t, o = theirs.split("\t"), ours.split("\t")
    size = len(text.strip(" \t\n\r\f").encode())
    if op in ("answer", "inspect") and size > 65536 and ours == "none": return "text over 64 KiB refused"
    if op == "apply" and len(text.encode()) > 1048576 and all(o[i + 5] == "-" for i in range(1, len(o), 6)): return "selection over 1 MiB not changed"
    if op == "offers" and len(case[5].strip().encode()) > 256 and ours == "rows": return "query over 256 bytes offers nothing"
    if op == "answer" and t[0] == "some" and o[0] == "some" and len(t) == len(o) and t[4] == "JWT":
        if o[2].startswith("Not verified · ") and [t[1]] + t[3:] == [o[1]] + o[3:] and (o[2] == "Not verified · " + t[2]): return "JWT answer says not verified"
    if op == "inspect" and t[0] == "some" and o[0] == "some" and len(t) == len(o) and t[1] == "JWT":
        changed = [i for i in range(len(t)) if t[i] != o[i]]
        if changed == [3]:
            a, b = t[3], o[3]
            if b == "Not verified · " + a.replace("Valid · ", ""): return "JWT inspector says not verified"
    return None

def oracle(case, ours):
    op, _, _, _, text, _ = case
    if op != "answer" or not ours.startswith("some"): return None
    f = [unesc(x) for x in ours.split("\t")[1:]]
    title, sub, copy, cat = f[0], f[1], f[2], f[3]
    s = text.strip(" \t\n\r\f")
    low = s.lower()
    if cat == "JSON":
        try: parsed = json.loads(s)
        except RecursionError: return None
        except ValueError as e: return f"json: python rejects: {e}"
        if json.loads(copy) != parsed: return "json: copy differs in value"
        pairs = []
        json.loads(s, object_pairs_hook=lambda p: pairs.append(len(p)) or dict(p))
        n = pairs[-1] if isinstance(parsed, dict) else len(parsed)
        if not f[5].endswith(f"{n} key" + ("" if n == 1 else "s") if isinstance(parsed, dict) else f"{n} item" + ("" if n == 1 else "s")): return "json: count"
        return "ok json"
    if cat == "Base64":
        if sub == "Base64 encoded":
            return "ok base64" if copy == base64.b64encode(s[4:].encode()).decode() else "base64: encode"
        src = re.sub("[ \t\n\r\f=]", "", s[6:] if low.startswith("unb64 ") else s)
        src = src.replace("-", "+").replace("_", "/")
        return "ok base64" if base64.b64decode(src + "=" * (-len(src) % 4)).decode() == copy else "base64: decode"
    if cat == "URL" and sub == "URL percent-encoded":
        return "ok quote" if copy == urllib.parse.quote(s[4:], safe="-_.~") else "url: encode"
    if cat == "URL":
        if "\x0b" in s or "[" in s: return None
        try: a = urllib.parse.urlsplit(s)
        except ValueError: return None
        b = urllib.parse.urlsplit(copy)
        if (a.netloc, a.path, a.fragment) != (b.netloc, b.path, b.fragment): return "url: parts"
        left = [p for p in a.query.split("&") if p]
        it = iter(left)
        if copy != s and not all(p in it for p in b.query.split("&") if p): return "url: query order"
        return "ok urlsplit"
    if cat == "CIDR":
        try: net = ipaddress.ip_network("/".join([".".join(str(int(o)) for o in s.split("/")[0].split(".")), str(int(s.split("/")[1]))]), strict=False)
        except ValueError as e: return f"cidr: {e}"
        n = net.num_addresses
        first, last = (net[0], net[-1]) if net.prefixlen >= 31 else (net[1], net[-2])
        hosts = n if net.prefixlen >= 31 else n - 2
        want = f"{first} - {last}"
        if copy != want or title != f"{want} · {hosts:,} hosts" or sub != f"Mask {net.netmask} · Net {net.network_address} · Bcast {net.broadcast_address}": return "cidr: values"
        return "ok ipaddress"
    if cat == "UUID":
        rng = case[3]
        raw = bytes([(i*7+3)%256 if rng == 0 else ((i*11 if i < 5 else 250) if i < 64 else (i*7+3)%198) if rng == 1 else (i*37+211)%256 for i in range(16)])
        return "ok uuid" if copy == str(uuid.UUID(bytes=raw, version=4)) else "uuid"
    if cat == "JWT":
        part = s.split(".")[1]
        part = re.sub("[ \t\n\r\f=]", "", part).replace("-", "+").replace("_", "/")
        raw = base64.b64decode(part + "=" * (-len(part) % 4)).decode()
        if raw != copy: return "jwt: payload"
        json.loads(raw)
        return "ok jwt"
    return None

def password_count(n=200000):
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789!@#$%&*-_"
    path = os.path.join(WORK, "passwords.txt")
    def ask(blocks):
        with open(path, "w") as f:
            for b in blocks: f.write(f"password 0 0 0 {b.hex()} \n")
        out, crashed = run(OURS, path, len(blocks))
        assert not crashed
        return [out[i] for i in range(len(blocks))]
    single = ask([bytes([v]) * 20 for v in range(256)])
    per = collections.Counter(p[0] for p in single if p != "none")
    refused = sum(p == "none" for p in single)
    exact = len(per) == 66 and set(per.values()) == {3} and refused == 58
    drawn = ask([R.randbytes(64) for _ in range(n)])
    assert all(len(p) == 20 and set(p) <= set(alphabet) for p in drawn)
    total = collections.Counter("".join(drawn))
    want = 20 * n / 66
    chi = sum((total[c] - want) ** 2 / want for c in alphabet)
    worst = max(sum((c[s] - n / 66) ** 2 / (n / 66) for s in alphabet) for c in (collections.Counter(p[i] for p in drawn) for i in range(20)))
    print(f"  password: of 256 byte values {refused} refused, each of {len(per)} symbols from {sorted(set(per.values()))} values; "
          f"{n} passwords, chi-square {chi:.1f} on 65 degrees of freedom (99.9% limit 106), worst position {worst:.1f}, "
          f"symbol counts {min(total.values())}..{max(total.values())} around {want:.0f}")
    return exact and chi < 106 and worst < 120

def main():
    all_cases = cases()
    path = os.path.join(WORK, "cases.txt")
    with open(path, "w") as f:
        for op, z, n, r, a, b in all_cases:
            f.write(f"{op} {z} {n} {r} {a.encode('utf-8','replace').hex()} {b.encode('utf-8','replace').hex()}\n")
    ours, our_crashes = run(OURS, path, len(all_cases))
    theirs, their_crashes = run(THEIRS, path, len(all_cases))
    count = collections.Counter(c[0] for c in all_cases)
    answered = collections.Counter(all_cases[i][0] for i in range(len(all_cases)) if ours.get(i) not in (None, "none", "rows", "?"))
    print(f"seed {SEED}: {len(all_cases)} cases, {len(TABLE)} from the reference's tests and the RFCs")
    for op in count: print(f"  {op:8} {count[op]:6} cases, {answered[op]:6} with a result")
    kinds = collections.Counter()
    for i, c in enumerate(all_cases):
        if c[0] in ("answer", "inspect") and ours[i].startswith("some"):
            kinds[c[0] + " " + ours[i].split("\t")[4 if c[0] == "answer" else 1]] += 1
    print("  results by kind:", dict(sorted(kinds.items())))
    expected, unexpected = collections.Counter(), []
    for i, c in enumerate(all_cases):
        a, b = theirs.get(i, "MISSING"), ours.get(i, "MISSING")
        if a == b and not b.startswith("CRASH"): continue
        why = expected_difference(c, a, b)
        if a.startswith("CRASH") and not b.startswith("CRASH") and "integer_overflow" in a: why = "reference traps (integer overflow), ours answers"
        if why: expected[why] += 1
        else: unexpected.append((i, c, a, b))
    print(f"  our crashes: {len(our_crashes)}, their crashes: {len(their_crashes)}")
    print("  intended differences:", dict(expected))
    print(f"  other differences: {len(unexpected)}")
    groups = collections.defaultdict(list)
    for i, c, a, b in unexpected:
        x, y = a.split("\t"), b.split("\t")
        at = next((k for k in range(min(len(x), len(y))) if x[k] != y[k]), min(len(x), len(y)))
        kind = x[4] if c[0] == "answer" and len(x) > 4 else (x[1] if len(x) > 1 else x[0][:40])
        groups[(c[0], kind, at if at < 8 else 8)].append((c, x[at] if at < len(x) else "<end>", y[at] if at < len(y) else "<end>"))
    for key, items in sorted(groups.items(), key=lambda kv: -len(kv[1]))[:25]:
        items.sort(key=lambda it: len(it[0][4]) + len(it[0][5]))
        print(f"  -- {key}: {len(items)}")
        for c, x, y in items[:int(os.environ.get("SHOW", "2"))]:
            print(f"     in={c[4][:150]!r} q={c[5][:40]!r} z={c[1]} now={c[2]}\n       theirs={x[:170]!r}\n       ours  ={y[:170]!r}")
    verdicts = collections.Counter()
    bad = []
    for i, c in enumerate(all_cases):
        try: v = oracle(c, ours[i])
        except Exception as e: v = f"oracle error {type(e).__name__}: {e}"
        if v is None: continue
        if v.startswith("ok "): verdicts[v[3:]] += 1
        else: bad.append((v, c[4][:100]))
    print("  outside sources agree:", dict(verdicts))
    print(f"  outside sources disagree: {len(bad)}")
    for v, t in bad[:8]: print(f"     {v}: {t!r}")
    vectors = 0
    index = {(c[0], c[4]): i for i, c in enumerate(all_cases)}
    for plain, coded in RFC4648:
        if plain:
            assert ours[index[("answer", f"b64 {plain}")]].split("\t")[3] == coded
            assert ours[index[("answer", f"unb64 {coded}")]].split("\t")[3] == plain
            vectors += 2
    token = ours[index[("answer", RFC7519)]].split("\t")
    assert json.loads(unesc(token[3])) == {"iss": "joe", "exp": 1300819380, "http://example.com/is_root": True}
    print(f"  RFC 4648 vectors passed: {vectors}; RFC 7519 3.1 token decoded: yes")
    fair = password_count()
    return 1 if unexpected or bad or our_crashes or not fair else 0

sys.exit(main())
