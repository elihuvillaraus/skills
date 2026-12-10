#!/usr/bin/env python3
"""GEO readiness check for a live site. Stdlib only.

Usage: geo_check.py https://example.com [/path ...]
       geo_check.py --selftest
Checks robots.txt per AI search bot (RFC 9309 / Google semantics), the sitemaps robots.txt
declares (or /sitemap.xml), Google/Bing verification, analytics, and per page: status,
noindex/nosnippet (meta and X-Robots-Tag), title, description, canonical pointing to itself,
hreflang, JSON-LD and visible words. Exit code 1 if any FAIL. WARN lines do not fail.
"""
import gzip, json, re, sys, urllib.error, urllib.request
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from urllib.parse import unquote, urljoin, urlsplit

UA = "Mozilla/5.0 (compatible; geo-check/1.1)"
SEARCH_BOTS = ["Googlebot", "Bingbot", "OAI-SearchBot", "ChatGPT-User", "PerplexityBot", "Perplexity-User",
               "Claude-SearchBot", "Claude-User", "Meta-WebIndexer", "Applebot"]
TRAINING_BOTS = ["GPTBot", "ClaudeBot", "Google-Extended", "Applebot-Extended", "CCBot", "meta-externalagent"]
ROBOT_METAS = {"robots", "googlebot", "bingbot"}
ANALYTICS = r"googletagmanager|gtag\(|plausible|umami|posthog|clarity\.ms|_vercel/insights|matomo|segment\.com|amplitude"
fails = 0


def report(level, msg):
    global fails
    fails += level == "FAIL"
    print(f"{level:4} {msg}")


def _headers(msg):
    """Lower-cased header dict; repeated headers (several X-Robots-Tag lines) are joined, not overwritten."""
    out = {}
    for k, v in (msg.items() if msg else []):
        k = k.lower()
        out[k] = f"{out[k]}\n{v}" if k in out else v  # newline keeps each header line's own scope
    return out


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            raw = r.read()
            if raw[:2] == b"\x1f\x8b":  # gzipped sitemap (.xml.gz)
                raw = gzip.decompress(raw)
            return r.status, raw.decode("utf-8", "replace"), _headers(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, "", _headers(e.headers)
    except Exception as e:  # network error: status 0
        return 0, str(e), {}


# ---------- robots.txt (RFC 9309) ----------

def parse_robots(body):
    """Returns (groups, sitemaps). A group = (agents, rules); rules = [(allow, path)].
    Consecutive user-agent lines share a group; other lines (sitemap, unknown) do not end it."""
    groups, sitemaps, agents, rules, in_rules = [], [], [], [], False
    for raw in body.splitlines():
        line = raw.split("#", 1)[0].strip()
        if ":" not in line:
            continue
        key, val = (x.strip() for x in line.split(":", 1))
        key = key.lower()
        if key == "sitemap":
            sitemaps.append(val)
        elif key == "user-agent":
            if in_rules:
                groups.append((agents, rules)); agents, rules, in_rules = [], [], False
            agents.append(val.lower())
        elif key in ("allow", "disallow") and agents:
            in_rules = True
            if val:
                rules.append((key == "allow", val))
    if agents:
        groups.append((agents, rules))
    return groups, sitemaps


_UNRESERVED = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~")


def _norm(path):
    """RFC 9309 / RFC 3986 normalisation: non-ASCII becomes UTF-8 %XX, escapes of unreserved characters are decoded,
    every other escape (%2F, %25, ...) stays encoded in upper case, so different paths never collapse into one."""
    encoded = "".join(c if ord(c) < 128 else "".join(f"%{b:02X}" for b in c.encode()) for c in path)
    return re.sub(r"%([0-9A-Fa-f]{2})", lambda m: chr(int(m[1], 16)) if chr(int(m[1], 16)) in _UNRESERVED else f"%{m[1].upper()}", encoded)


def _matches(pattern, path):
    anchored = pattern.endswith("$")
    body = pattern[:-1] if anchored else pattern
    rx = "^" + ".*".join(re.escape(_norm(p)) for p in body.split("*")) + ("$" if anchored else "")
    return re.match(rx, _norm(path)) is not None


def allowed(groups, bot, path):
    """Most specific matching group wins (longest user-agent token contained in the bot name);
    groups with the same token merge; '*' is the fallback. Longest matching rule wins
    (trailing '*' not counted); ties go to allow."""
    bot = bot.lower()
    best_len, chosen = -1, []
    for agents, rules in groups:
        for a in agents:
            if a != "*" and a in bot:
                if len(a) > best_len:
                    best_len, chosen = len(a), list(rules)
                elif len(a) == best_len:
                    chosen += rules
    if best_len < 0:
        chosen = [r for agents, rules in groups if "*" in agents for r in rules]
    verdict, length = True, -1
    for allow, pat in chosen:
        if _matches(pat, path):
            n = len(_norm(pat.rstrip("*")))
            if n > length or (n == length and allow):
                verdict, length = allow, n
    return verdict


def check_robots(base, paths):
    status, body, _ = get(urljoin(base, "/robots.txt"))
    if status != 200:
        report("FAIL", f"robots.txt -> {status}")
        return []
    groups, sitemaps = parse_robots(body)
    for bot in SEARCH_BOTS:
        blocked = [p for p in paths if not allowed(groups, bot, p)]
        report("FAIL" if blocked else "OK", f"robots {bot}: " + (f"blocked {blocked}" if blocked else "allowed on checked pages"))
    for bot in TRAINING_BOTS:
        ok = [p for p in paths if allowed(groups, bot, p)]
        report("INFO", f"robots {bot} (training, business choice): allowed on {len(ok)}/{len(paths)} checked pages")
    if not sitemaps:
        report("WARN", "robots.txt declares no Sitemap")
    return sitemaps


# ---------- sitemap ----------

def sitemap_locs(url, depth=0):
    status, body, _ = get(url)
    if status != 200:
        report("FAIL", f"sitemap {url} -> {status}")
        return set()
    try:
        root = ET.fromstring(body.encode())
    except ET.ParseError:
        report("FAIL", f"sitemap {url} is not valid XML")
        return set()
    tag = root.tag.rsplit("}", 1)[-1]
    # only <url><loc> (urlset) or <sitemap><loc> (index), never any element that merely ends in "loc"
    locs = {loc.text.strip() for parent in root for loc in parent
            if parent.tag.rsplit("}", 1)[-1] in ("url", "sitemap") and loc.tag.rsplit("}", 1)[-1] == "loc" and loc.text}
    if tag == "sitemapindex" and depth < 2:
        out = set()
        for child in locs:
            out |= sitemap_locs(child, depth + 1)
        return out
    if tag != "urlset":
        report("FAIL", f"sitemap {url}: root <{tag}> is not urlset or sitemapindex")
        return set()
    return locs


def check_sitemap(base, paths, declared):
    locs = set()
    for url in declared or [urljoin(base, "/sitemap.xml")]:
        locs |= sitemap_locs(url)
    report("OK" if locs else "FAIL", f"sitemap: {len(locs)} URLs")
    norm = {l.rstrip("/") for l in locs}
    for p in paths:
        u = urljoin(base, p).rstrip("/")
        if u not in norm:
            report("WARN", f"sitemap missing {u}")


# ---------- page ----------

class Page(HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "template"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.meta, self.links, self.jsonld, self.words = {}, [], [], 0
        self.title, self._in_title, self._skip, self._hidden = "", False, 0, 0
        self._stack, self._jsonld_buf = [], None

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        hidden = "hidden" in a or a.get("aria-hidden") == "true" or re.search(r"display\s*:\s*none|visibility\s*:\s*hidden", a.get("style", ""), re.I)
        self._stack.append((tag, bool(hidden), tag in self.SKIP))
        self._hidden += bool(hidden)
        self._skip += tag in self.SKIP
        if tag == "meta" and "name" in a:
            name = a["name"].lower()
            # robots-type metas can repeat (robots, googlebot, bingbot): keep every value
            self.meta[name] = (self.meta[name] + "," if name in self.meta and name in ROBOT_METAS else "") + a.get("content", "")
        elif tag == "link":
            self.links.append(a)
        elif tag == "title":
            self._in_title = True
        elif tag == "script" and a.get("type", "").lower() == "application/ld+json":
            self._jsonld_buf = ""

    def handle_endtag(self, tag):
        if not any(t == tag for t, _, _ in self._stack):
            return  # stray or duplicate end tag (e.g. </br>, <br/>): ignore
        while self._stack:
            t, h, s = self._stack.pop()
            self._hidden -= h
            self._skip -= s
            if t == tag:
                break
        if tag == "title":
            self._in_title = False
        if tag == "script" and self._jsonld_buf is not None:
            self.jsonld.append(self._jsonld_buf)
            self._jsonld_buf = None

    def handle_data(self, data):
        if self._jsonld_buf is not None:
            self._jsonld_buf += data
        elif self._in_title:
            self.title += data
        elif not self._skip and not self._hidden:
            self.words += len(data.split())


VOID = {"meta", "link", "br", "img", "input", "hr", "source", "area", "base", "col", "embed", "param", "track", "wbr"}


class PageVoidSafe(Page):
    def handle_startendtag(self, tag, attrs):  # <br/>: open and close once
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            super().handle_endtag(tag)

    def handle_starttag(self, tag, attrs):
        super().handle_starttag(tag, attrs)
        if tag in VOID:
            super().handle_endtag(tag)


VALUE_DIRECTIVES = {"max-snippet", "max-image-preview", "max-video-preview", "unavailable_after"}


def general_x_robots(value):
    """Keep only X-Robots-Tag directives for every crawler or for Googlebot/Bingbot. A "<bot>:" prefix scopes the
    directives after it until the next prefix ("googlebot-news: nofollow, noindex" restricts only that bot)."""
    keep = []
    for line in value.split("\n"):
        keep += _x_robots_line(line)
    return ",".join(keep)


def _x_robots_line(value):
    keep, scope = [], None
    for part in (p.strip() for p in value.split(",")):
        m = re.match(r"([A-Za-z][\w-]*)\s*:\s*(.*)", part)
        if m and m[1].lower() not in VALUE_DIRECTIVES:
            scope, part = m[1].lower(), m[2]
        if part and scope in (None, "googlebot", "bingbot"):
            keep.append(part)
    return keep


def check_page(base, path, first):
    url = urljoin(base, path)
    status, html, headers = get(url)
    if status != 200:
        report("FAIL", f"{path} -> {status}")
        return
    p = PageVoidSafe()
    p.feed(html)
    hdr = {k.lower(): v for k, v in headers.items()}
    robots_directives = ",".join([p.meta.get(m, "") for m in ROBOT_METAS] + [general_x_robots(hdr.get("x-robots-tag", ""))]).lower()
    if re.search(r"max-snippet\s*:\s*0\b", robots_directives):
        report("FAIL", f"{path}: max-snippet:0 (same as nosnippet) keeps it out of AI answers")
    for bad in ("noindex", "nosnippet", "none"):
        if re.search(rf"(^|[\s,]){bad}($|[\s,])", robots_directives):
            report("FAIL", f"{path}: robots directive '{bad}' (meta or X-Robots-Tag) keeps it out of search and AI answers")
    canon = next((l.get("href") for l in p.links if "canonical" in l.get("rel", "").lower().split()), None)
    missing = [n for n, ok in [("title", p.title.strip()), ("description", p.meta.get("description")), ("canonical", canon)] if not ok]
    report("FAIL" if missing else "OK", f"{path}: " + (f"missing {missing}" if missing else f"title/description/canonical ok, {p.words} visible words"))
    if canon:
        target, here = urljoin(url, canon).rstrip("/"), url.rstrip("/")
        if urlsplit(target)._replace(fragment="") != urlsplit(here)._replace(fragment=""):
            report("WARN", f"{path}: canonical points elsewhere ({target}); this URL will not be the one cited")
    if p.words < 150:
        report("WARN", f"{path}: only {p.words} visible words (AI readers use visible HTML, not JSON-LD)")
    types = []
    for block in p.jsonld:
        try:
            types += re.findall(r'"@type"\s*:\s*"([^"]+)"', json.dumps(json.loads(block)))
        except ValueError:
            report("FAIL", f"{path}: invalid JSON-LD")
    report("OK" if types else "WARN", f"{path}: JSON-LD types {sorted(set(types)) or 'none'}")
    if not any("alternate" in l.get("rel", "").lower().split() and l.get("hreflang") for l in p.links):
        report("WARN", f"{path}: no hreflang")
    if first:
        for engine, key in [("Google", "google-site-verification"), ("Bing", "msvalidate.01")]:
            present = key in p.meta
            report("OK" if present else "WARN", f"{engine} verification meta {'present' if present else 'absent (fine if verified by DNS; confirm)'}")
        has = re.search(ANALYTICS, html, re.I)
        report("OK" if has else "WARN", "analytics " + ("detected" if has else "not detected: no way to see AI referral traffic"))


def selftest():
    g, s = parse_robots("User-agent: a\nSitemap: https://x/s.xml\nUser-agent: b\nDisallow: /\n\n"
                        "User-agent: Bot\nDisallow: /bot\nUser-agent: TestBot\nAllow: /\n\n"
                        "User-agent: *\nDisallow: /private*\nAllow: /private\nDisallow: /x$y\nDisallow: /caf%C3%A9\n"
                        "Allow: /$\nDisallow: /api/\n")
    cases = [("a", "/z", False), ("b", "/z", False),          # sitemap line does not split the group
             ("TestBot", "/bot", True), ("Bot", "/bot", False),  # most specific group only
             ("Other", "/private", True),                     # trailing * does not count; tie -> allow
             ("Other", "/x$y", False),                         # interior $ is literal
             ("Other", "/café", False),                       # percent-decoding
             ("Other", "/", True), ("Other", "/api/v", False)]
    for bot, path, want in cases:
        assert allowed(g, bot, path) == want, (bot, path, want)
    assert s == ["https://x/s.xml"]
    p = PageVoidSafe()
    p.feed("<html><head><link href='/c' rel='canonical'><meta data-name='description' content='x'>"
           "<meta name='robots' content='noindex,nosnippet'></head><body><div hidden>uno dos tres</div><p>cuatro</p></body></html>")
    assert p.meta.get("robots") == "noindex,nosnippet" and "description" not in p.meta
    assert any("canonical" in l.get("rel", "") for l in p.links) and p.words == 1
    g2, _ = parse_robots("User-agent: *\nDisallow: /c%2Fd\nDisallow: /%61\nAllow: /ab\n")
    assert allowed(g2, "x", "/c/d") and not allowed(g2, "x", "/c%2Fd")   # %2F is not a slash
    assert allowed(g2, "x", "/ab") and not allowed(g2, "x", "/az")       # /%61 == /a, shorter than /ab
    q = PageVoidSafe()
    q.feed("<meta name='robots' content='noindex'><meta name='robots' content='index'><meta name='googlebot' content='nosnippet'>"
           "<div hidden>uno<br/>dos</div><p style='DISPLAY:none'>tres</p><span style='visibility:hidden'>cuatro</span><p>cinco</p>")
    assert "noindex" in q.meta["robots"] and q.meta["googlebot"] == "nosnippet" and q.words == 1, (q.meta, q.words)
    g3, _ = parse_robots("User-agent: *\nDisallow: /c%2Fd\n")
    assert allowed(g3, "x", "/c%252Fd")                                       # %25 is not decoded into %2F
    assert general_x_robots("googlebot-news: noindex") == "" and "noindex" in general_x_robots("noindex, nofollow")
    assert "noindex" in general_x_robots("googlebot: noindex")
    assert general_x_robots("googlebot-news: nofollow, noindex") == ""
    assert general_x_robots("max-snippet: 0") == "max-snippet: 0"
    class M:  # repeated header lines
        def items(self): return [("X-Robots-Tag", "index"), ("X-Robots-Tag", "noindex")]
    assert "noindex" in _headers(M())["x-robots-tag"]
    assert "noindex" in general_x_robots("googlebot-news: nofollow\nnoindex")
    print("selftest ok")


def main():
    if sys.argv[1:] == ["--selftest"]:
        return selftest()
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    base = sys.argv[1].rstrip("/")
    paths = sys.argv[2:] or ["/"]
    status, _, _ = get(base + "/")
    if status == 0:
        sys.exit(f"cannot reach {base} (network blocked or down): no verdict")
    declared = check_robots(base, paths)
    check_sitemap(base, paths, declared)
    for i, p in enumerate(paths):
        check_page(base, p, i == 0)
    status, _, _ = get(base + "/llms.txt")
    report("INFO", f"llms.txt -> {status} (low evidence of use; must never claim more than the pages)")
    print(f"\n{fails} FAIL")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
