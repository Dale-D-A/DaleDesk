import re, urllib.request as req, datetime as dt, html, json
from urllib.parse import urlsplit


def origin(url):
    host = urlsplit(url).hostname or ""
    if not re.fullmatch(r"[a-zA-Z0-9-]+\.managebac\.(cn|com)", host):
        raise ValueError("无效的学校域名")
    return "https://" + host + "/"


def validate(url):
    if url.startswith("webcal://"):
        url = "https://" + url[len("webcal://") :]
    if not url.startswith(origin(url) + "student/events/token/") or any(
        c.isspace() for c in url
    ):
        raise ValueError("需要 ManageBac 学生日历订阅地址")
    return url


def secret():
    import keyring

    return keyring.get_password("DaleDesk", "calendar")


class Strict(req.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError("不跟随订阅重定向")


def fetch(url):
    with req.build_opener(Strict).open(validate(url), timeout=12) as f:
        data = f.read(12000000).decode("utf-8-sig")
    if "END:VCALENDAR" not in data:
        raise ValueError()
    return data


def clean(t):
    return html.unescape(
        re.sub(r"\\([nN,;\\])", lambda m: "\n" if m[1] in "nN" else m[1], t)
    ).strip()


def parse(text, site=""):
    text = re.sub(r"\r?\n[ \t]", "", text)
    rows = []
    for event in text.split("BEGIN:VEVENT")[1:]:
        parts = {}
        for line in event.split("END:VEVENT")[0].splitlines():
            attr, _, val = line.partition(":")
            parts[attr.split(";")[0]] = val
        if (
            "DTSTART" not in parts
            or not parts.get("SUMMARY")
            or parts.get("STATUS") == "CANCELLED"
        ):
            continue
        when = parts["DTSTART"]
        d = dt.datetime.strptime(
            when.rstrip("Z"), "%Y%m%dT%H%M%S" if "T" in when else "%Y%m%d"
        )
        if when.endswith("Z"):
            d = d.replace(tzinfo=dt.timezone.utc).astimezone()
        url = parts.get("URL", "")
        if not site or not url.startswith(site + "student/") or "token" in url.lower():
            url = ""
        rows.append(
            [
                d.strftime("%Y-%m-%d %H:%M" if "T" in when else "%Y-%m-%d"),
                clean(parts["SUMMARY"]),
                clean(parts.get("DESCRIPTION", "")),
                clean(parts.get("LOCATION", "")),
                url,
            ]
        )
    return rows


def sync(root):
    url = secret()
    if not url:
        return "missing"
    events = parse(fetch(url), origin(url))
    path = root / "calendar.json"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(
        json.dumps([dt.datetime.now().strftime("%m-%d %H:%M"), events]), encoding="utf8"
    )
    tmp.replace(path)
    return "ok"


def cache(root):
    try:
        return json.loads((root / "calendar.json").read_text(encoding="utf8"))
    except (OSError, ValueError):
        return "", []


def merge(local, events, now):
    out = []
    for t, n, state in local:
        out.append([t, n, "本地记录", state, "", ""])
    for t, n, desc, loc, url in events:
        if t < now[: len(t)]:
            continue
        item = next(
            (
                x
                for x in out
                if x[2] == "本地记录"
                and x[0][:16] == t
                and (x[1].casefold() == n.casefold())
            ),
            None,
        )
        if item:
            item[2:] = ["ManageBac + 本地", desc + "\n\n本地记录：" + item[3], loc, url]
            item[1] = n
        else:
            out.append([t, n, "ManageBac", desc, loc, url])
    return sorted(out)
