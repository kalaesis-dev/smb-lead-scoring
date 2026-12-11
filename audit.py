"""Audit the web presence of small businesses and rank them as sales leads.

Usage:  python3 audit.py data/sample_businesses.csv        -> data/leads.csv
        python3 audit.py data/sample_businesses.csv --offline   (score without fetching sites)

Standard library only. The heuristics are simple on purpose: they only need to be
good enough to decide who gets called first.
"""
import csv, pathlib, re, subprocess, sys, urllib.parse
from concurrent.futures import ThreadPoolExecutor

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"

# Hosts that mean "no real website": social profiles, link-in-bio pages, forms, booking platforms.
SOCIAL = ("facebook.com", "instagram.com", "tiktok.com", "wa.me", "whatsapp.com", "linktr.ee", "linkin.bio",
          "youtube.com", "notion.so", "drive.google.com", "docs.google.com", "forms.gle")
# Generic site builders: a site exists, but it is usually a template nobody maintains.
BUILDERS = ("wix", "webnode", "blogspot", "jimdo", "sites.google", "weebly", "site123", "godaddysites", "my.canva.site")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.(?:cl|com|net|org|info|co)\b")

# How much one new customer is worth by category -> how much a better website is worth to them.
TICKET = [
    (3, r"dent|odont|ortodon|implant|est[ée]tic|cirug|derma|cl[ií]nica|m[ée]dic|kinesi|psic|veterin|abogad|notar|"
        r"contab|inmobil|propiedad|constru|arquitect|taller|mec[áa]nic|hotel|hostal|eventos|colegio|jard[ií]n infantil|"
        r"industri|f[áa]brica|transport|log[íi]stic|distribuidor|ingenier[ií]a|[óo]ptica|solar|climatiz|mueble|cerrajer|el[ée]ctric"),
    (2, r"restaur|peluquer|barber|spa|u[ñn]as|gimnasio|gym|yoga|pilates|fot[óo]graf|panader|pasteler|tienda|ferreter|"
        r"lavander|imprent|escuela|academia|vivero|florer"),
]
# Not a customer: public services, malls and large chains already have an agency.
NOT_A_CUSTOMER = re.compile(r"hospital|consultorio|municipal|centro comercial|mall|universidad|bomberos|carabineros|"
                            r"copec|shell|lider|jumbo|tottus", re.I)
# Categories whose customers rarely leave reviews (B2B, schools): few reviews is not a sign of a dead business.
FEW_REVIEWS_OK = re.compile(r"industri|f[áa]brica|transport|log[íi]stic|distribuidor|ingenier[ií]a|constructora|"
                            r"colegio|jard[ií]n infantil|notar", re.I)


def ticket(category):
    s = (category or "").lower()
    for score, rx in TICKET:
        if re.search(rx, s):
            return score
    return 1


def fetch(url, timeout=15):
    """Fetch with curl (system certificates). If TLS fails, retry insecurely and record that."""
    def run(extra):
        p = subprocess.run(["curl", "-sL", "--compressed", "-m", str(timeout), "-A", UA, "-H", "Accept-Language: es-CL,es",
                            "-w", "\n@@@%{url_effective} %{time_total} %{http_code}", *extra, url],
                           capture_output=True, timeout=timeout + 5)
        return p.returncode, p.stdout.decode("utf-8", "replace")
    try:
        code, out = run([])
        ssl_ok = True
        if code in (35, 51, 58, 60):  # certificate or handshake errors
            code, out = run(["-k"])
            ssl_ok = False
        if code != 0 or "@@@" not in out:
            return {"ok": False, "err": f"curl exit {code}"}
        body, meta = out.rsplit("\n@@@", 1)
        final, secs, http = meta.split()
        if int(http) >= 400:
            return {"ok": False, "err": f"HTTP {http}"}
        return {"ok": True, "final": final, "html": body[:1_500_000], "secs": float(secs), "ssl_ok": ssl_ok}
    except Exception as e:  # noqa: BLE001 - any failure means "site does not load"
        return {"ok": False, "err": str(e)[:80]}


def visible_text(html):
    html = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", html)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


def classify_url(url):
    """Decide what we can without fetching. Returns (status, web_need, reasons) or None."""
    if not url:
        return "no_website", 100, ["no website"]
    host = urllib.parse.urlparse(url).netloc.lower()
    if any(s in host for s in SOCIAL):
        return "social_only", 90, [f"its 'website' is {host}"]
    return None


def analyze_html(html, final_url, secs=1.0, ssl_ok=True):
    """Score how outdated a site that loads is. Returns (status, web_need 0-100, reasons, emails)."""
    low = html.lower()
    text = visible_text(html).lower()
    n_words = len(text.split())
    if any(s in urllib.parse.urlparse(final_url).netloc for s in SOCIAL):
        return "social_only", 90, [f"redirects to {urllib.parse.urlparse(final_url).netloc}"], []
    if n_words < 40 or (n_words < 150 and re.search(
            r"domain (is )?for sale|parked|coming soon|en construcci[óo]n|account suspended|pr[óo]ximamente", text)):
        return "empty_site", 80, ["empty, under construction or parked domain"], EMAIL_RE.findall(html)[:3]
    pts, reasons = 0, []
    def add(p, why):
        nonlocal pts
        pts += p
        reasons.append(why)
    if not final_url.startswith("https"):
        add(20, "no HTTPS")
    elif not ssl_ok:
        add(20, "invalid TLS certificate")
    if not re.search(r"""name=["']?viewport""", low):
        add(25, "not mobile-friendly (no viewport)")
    years = [int(y) for y in re.findall(r"(?:©|&copy;|copyright)\D{0,20}((?:19|20)\d\d)", low)]
    if years and max(years) <= 2020:
        add(15, f"copyright {max(years)}")
    if re.search(r"\.swf|<marquee|<font |<center>|<frameset|bgcolor=", low):
        add(15, "2000s-era HTML (font, marquee, flash)")
    if low.count("<table") >= 4:
        add(10, "table-based layout")
    jq = re.search(r"jquery[.-]?(1\.\d+)", low)
    if jq:
        add(8, f"jQuery {jq.group(1)}")
    builder = next((b for b in BUILDERS if b in low or b in final_url), None)
    if builder:
        add(10, f"built with {builder}")
    if secs > 5:
        add(10, f"slow ({secs:.0f}s)")
    if not re.search(r"<title>\s*\S", low):
        add(5, "no <title>")
    if "wa.me" not in low and "whatsapp" not in low:
        add(5, "no WhatsApp button")
    if not re.search(r"reserv|agend|booking|cita", low):
        add(5, "no online booking")
    if 'name="description"' not in low:
        add(5, "no meta description (SEO)")
    if "og:image" not in low:
        add(3, "no og:image (looks bad when shared)")
    wp = re.search(r'generator" content="wordpress (\d+)\.', low)
    if wp and int(wp.group(1)) < 5:
        add(10, f"WordPress {wp.group(1)}.x")
    emails = sorted({e for e in EMAIL_RE.findall(html) if not re.search(r"sentry|wix|example|\.png|\.jpg", e)})[:3]
    return ("outdated_site" if pts >= 35 else "ok_site"), min(pts, 100), reasons, emails


def audit_site(url, offline=False):
    quick = classify_url(url)
    if quick:
        return (*quick, [])
    if offline:
        return "not_checked", 0, ["site not fetched (offline mode)"], []
    r = fetch(url)
    if not r["ok"]:
        why = {"curl exit 6": "domain does not resolve", "curl exit 28": "timeout",
               "curl exit 7": "server not responding"}.get(r["err"], r["err"])
        return "site_down", 85, [f"site does not load ({why})"], []
    return analyze_html(r["html"], r["final"], r["secs"], r["ssl_ok"])


def to_int(s):
    return int(re.sub(r"\D", "", str(s or "0")) or 0)


def lead_score(row):
    """0-100: is this business worth a call? web need x ticket x active business x reachable."""
    if NOT_A_CUSTOMER.search(f"{row['name']} {row.get('category', '')}"):
        return 0
    need = row["web_need"]
    tk = {3: 1.0, 2: 0.7, 1: 0.4}[row["ticket"]]
    reviews = to_int(row.get("reviews"))
    active = 0.5 if reviews < 5 else 0.8 if reviews < 20 else 1.0
    if 1 <= reviews < 5 and FEW_REVIEWS_OK.search(row.get("category", "")):
        active = 0.8
    if reviews > 800:  # large chains and hotels already have an agency
        active = 0.2
    reachable = 1.0 if row.get("phone") else 0.8 if row.get("emails") else 0.3
    return round(need * tk * active * reachable)


def main(path, offline=False):
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    with ThreadPoolExecutor(6) as ex:
        results = list(ex.map(lambda r: audit_site(r.get("website", "").strip(), offline), rows))
    out = []
    for r, (status, need, reasons, emails) in zip(rows, results):
        r = dict(r, web_status=status, web_need=need, reasons="; ".join(reasons), emails=", ".join(emails))
        r["ticket"] = ticket(r.get("category"))
        r["lead_score"] = lead_score(r)
        out.append(r)
    out.sort(key=lambda r: -r["lead_score"])
    cols = ["lead_score", "name", "category", "city", "phone", "emails", "reviews", "rating", "ticket",
            "web_status", "web_need", "website", "reasons"]
    dest = pathlib.Path(path).parent / "leads.csv"
    with open(dest, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(out)
    print(f"{len(out)} businesses -> {dest}")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        sys.exit(__doc__)
    main(args[0], offline="--offline" in sys.argv)
