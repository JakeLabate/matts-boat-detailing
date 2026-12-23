#!/usr/bin/env python3
"""Build the boat upholstery pages and wire them into the rest of the site.

Run from anywhere, then refresh the review carousel:
    python3 -B tools/upholstery/build.py
    python3 -B tools/reviews/build.py

Writes
    boat-upholstery/index.html                 the service page (indexed)
    {town}-boat-upholstery/index.html          one per town (indexed)
    lp/boat-upholstery-{town}-ct/index.html    ad landing pages (noindex)
and patches the services page, homepage, town pages, FAQs, contact form,
footers, business schema and sitemap. Every patch looks for itself first, so
running this twice changes nothing the second time.

Town facts (name, drive time, marinas, outline map, waters) are read from the
existing {town}-boat-detailing pages and teak landing pages. Nothing about a
town is typed in here, so those pages stay the single source of truth.

All upholstery wording lives in the COPY block below. Edit it there and re-run.
"""
import copy
import html
import json
import os
import re
from urllib.parse import quote

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SITE = "https://www.mbdmarinecare.com"
LASTMOD = "2026-12-23"          # bump when the upholstery copy changes
PHONE = "(203) 258-8281"
TEL = "tel:+12032588281"
HUB = "boat-upholstery"
SERVICE_VALUE = "Boat Upholstery"   # the value sent by the quote forms

# West to east, the order the contact form lists them in.
TOWNS = [
    "greenwich", "stamford", "darien", "norwalk", "westport", "fairfield",
    "bridgeport", "stratford", "milford", "west-haven", "new-haven",
    "east-haven", "branford", "guilford", "madison", "clinton", "westbrook",
    "old-saybrook", "essex", "deep-river", "old-lyme", "east-lyme",
    "waterford", "new-london", "groton", "mystic", "stonington",
]

# ----------------------------------------------------------------- COPY ----
LEAD = ("Cracked, stained, sun-hardened boat seats recovered in new marine "
        "vinyl. Seats, benches, cushions, and more")
INTRO = ("Vinyl is usually the first thing on a boat to give up. The sun "
         "hardens it, the seams split, and once water gets into the foam "
         "the stains follow.")
AFTER_INTRO = ("A clean hull does not hide tired seats. New upholstery is the "
               "difference between a boat that looks kept and one that looks "
               "its age.")
FACT_VINYL = ("Marine vinyl", "Made for sun, salt, and wet")
FACT_QUOTE = ("By quote", "Priced by the job, not by the foot")
FACT_ITEMS = ("Seats, benches, cushions", "One piece or the whole set")

RECOVER = [
    ("Boat seats", "Cracked, split, or sun-hardened seats recovered in new marine vinyl."),
    ("Bench seating", "Bench and lounge seats, backrests and bases included."),
    ("Cushions", "Loose and fitted cushions that have stained, split, or gone hard."),
    ("Something else?", "If it is vinyl and it is on the boat, send a photo and ask. We will tell you plainly whether we can do it."),
]
STEPS = [
    ("Tell us what you have", "Call or send a request with what needs recovering and where the boat is kept. A few photos of the seats help."),
    ("Get a quote", "Upholstery is priced by the job. One cushion and a full cockpit are very different amounts of work, so we quote what is in front of us."),
    ("Recovered in marine vinyl", "The old vinyl comes off, the new goes on, and the seats go back looking the way they should."),
]
FAQS = [
    ("What do you reupholster?",
     "Boat seats, bench and lounge seating, and cushions, mostly in marine vinyl. If you have something else on board that needs recovering, send a photo and ask."),
    ("How much does boat upholstery cost?",
     f"It is quoted by the job. The number depends on how many pieces there are, their size and shape, and the condition they are in. Call {PHONE} or send a request for a quote."),
    ("Why marine vinyl?",
     "Marine vinyl is made for life outdoors on the water. It stands up to sun, salt, and damp far better than ordinary upholstery vinyl, which is why it is the standard for boat seating."),
    ("Where do you offer boat upholstery?",
     "Along the Connecticut shoreline from Greenwich to Stonington, in the same 27 towns we detail in. We are based in Milford."),
    ("Can you detail the boat as well?",
     "Yes. Detailing is the core of what MBD Marine Care does: wash and wax, oxidation removal, buff and shine, and ceramic coating, priced by the foot. New seats and a corrected hull make the biggest difference together."),
]
SITE_FAQ = ("Do you reupholster boat seats?",
            "Yes. We recover boat seats, bench seating, and cushions in marine vinyl, which is made to stand up to sun, salt, and damp. Upholstery is quoted by the job rather than by the foot.")

# Town leads that talk about detailing are reworded for an upholstery page.
LEAD_OVERRIDE = {
    "east-haven": "A beach town more than a marina town, with most boats sitting at home between trips.",
}

PHOTOS = {
    "before": dict(file="boat-bench-seat-before-upholstery.jpg", w=1200, h=960,
                   alt="Boat bench seat before reupholstery, with cracked vinyl, split seams, and rust staining",
                   cap="Before: cracked vinyl, split seams, and rust staining."),
    "after": dict(file="boat-bench-seat-after-upholstery.jpg", w=1200, h=960,
                  alt="The same boat bench seat recovered in new white marine vinyl with piped seams",
                  cap="After: the same seat recovered in new marine vinyl."),
    "lounge_before": dict(file="boat-lounge-seat-before-upholstery.jpg", w=1400, h=1050,
                          alt="Boat lounge seat before reupholstery, with weathered and spotted white vinyl",
                          cap="Before: a lounge seat as it arrived, vinyl weathered and spotted."),
    "lounge_wip": dict(file="boat-lounge-seat-upholstery-in-progress.jpg", w=1400, h=1050,
                       alt="Boat lounge seat partway through reupholstery, with new marine vinyl on the base, cushion, arm, and bolster",
                       cap="In progress: new marine vinyl on the base, cushion, arm, and bolster."),
}
OG_IMAGE = f"{SITE}/img/upholstery/og-boat-upholstery.jpg"

BA_CSS = """.ba{display:grid;grid-template-columns:1fr 1fr;gap:1rem;margin-top:1.8rem}
@media(max-width:640px){.ba{grid-template-columns:1fr}}
.ba figure{margin:0;position:relative;border:1px solid var(--line);border-radius:14px;overflow:hidden;background:var(--mist)}
.ba img{display:block;width:100%;height:auto;aspect-ratio:5/4;object-fit:cover}
.ba .tag{position:absolute;top:.7rem;left:.7rem;font-size:.68rem;letter-spacing:.16em;text-transform:uppercase;font-weight:700;
  padding:.26rem .62rem;border-radius:999px;background:rgba(0,0,0,.66);color:var(--ink);border:1px solid var(--line)}
.ba figcaption{font-size:.86rem;color:var(--muted);padding:.65rem .85rem;border-top:1px solid var(--line)}
"""

EXTRA_CSS = """
/* upholstery-css:start */
.up h2{margin-bottom:.9rem}
.up h3{margin-bottom:.45rem}
.up .eyebrow{display:block}
.up .pagehead h1{margin-bottom:0}
""" + BA_CSS + """.upgrid{display:grid;grid-template-columns:repeat(4,1fr);gap:1rem;margin-top:1.6rem}
@media(max-width:900px){.upgrid{grid-template-columns:repeat(2,1fr)}}
@media(max-width:520px){.upgrid{grid-template-columns:1fr}}
.steps{display:grid;grid-template-columns:repeat(3,1fr);gap:1rem;margin-top:1.6rem}
@media(max-width:820px){.steps{grid-template-columns:1fr}}
.upcard{border:1px solid var(--line);border-radius:14px;padding:1.25rem 1.3rem 1.2rem;background:var(--mist)}
.bg-mist .upcard,.bg-sand .upcard{background:var(--paper)}
.upcard .n{font-family:"Fraunces",serif;font-size:1.5rem;color:var(--accent-ink);font-weight:600;display:block;margin-bottom:.35rem;line-height:1}
.upcard p{margin:0;color:var(--muted);font-size:.96rem}
.upfaq{display:grid;grid-template-columns:1fr 1fr;gap:1.4rem 2.4rem;margin-top:1.6rem}
@media(max-width:820px){.upfaq{grid-template-columns:1fr}}
.upfaq div{border-top:1px solid var(--line);padding-top:1.1rem}
.upfaq p{margin:0;color:var(--muted)}
.townmap{display:grid;grid-template-columns:.9fr 1.1fr;gap:clamp(1.3rem,3vw,2.4rem);align-items:center}
@media(max-width:820px){.townmap{grid-template-columns:1fr}}
.townnote{font-size:.78rem;color:var(--muted);margin:1.1rem 0 0;line-height:1.5}
.ctl{font-size:.82rem;font-weight:600;letter-spacing:.04em;color:var(--ink);margin:1.4rem 0 0}
span.chip{color:var(--muted)}
.uplink{margin:1.4rem 0 0}
/* upholstery-css:end */
"""


# ------------------------------------------------------------- helpers ----
def path(rel):
    return os.path.join(ROOT, rel)


def read(rel):
    with open(path(rel), encoding="utf-8") as f:
        return f.read()


def write(rel, s):
    p = path(rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    old = read(rel) if os.path.exists(p) else None
    if old != s:
        with open(p, "w", encoding="utf-8") as f:
            f.write(s)
    return old != s


def write_page(rel, s):
    """Like write, but keeps the review carousel tools/reviews/build.py already put in the page."""
    slot = re.compile(r"<!-- reviews:start -->.*?<!-- reviews:end -->", re.S)
    if os.path.exists(path(rel)):
        m = slot.search(read(rel))
        if m:
            s = slot.sub(lambda _: m.group(0), s, count=1)
    return write(rel, s)


def esc(s):
    return html.escape(s, quote=True)


def must(pattern, s, flags=0):
    m = re.search(pattern, s, flags)
    if not m:
        raise SystemExit(f"pattern not found: {pattern[:80]}")
    return m


def swap(s, old, new, count=None):
    if old not in s:
        raise SystemExit(f"expected text not found: {old[:90]!r}")
    return s.replace(old, new) if count is None else s.replace(old, new, count)


LD = re.compile(r'(<script type="application/ld\+json">)(.*?)(</script>)', re.S)


def load_ld(s):
    """Return (graph dict, dumper) where dumper reproduces the page's own JSON style."""
    raw = LD.search(s).group(2)
    data = json.loads(raw)
    for ascii_ in (False, True):
        if json.dumps(data, indent=2, ensure_ascii=ascii_) == raw.strip():
            return data, lambda d: json.dumps(d, indent=2, ensure_ascii=ascii_)
    return data, None


def put_ld(s, text):
    """Swap the JSON in place, keeping whatever whitespace the page had around it."""
    def rep(m):
        raw = m.group(2)
        return m.group(1) + raw[:len(raw) - len(raw.lstrip())] + text + raw[len(raw.rstrip()):] + m.group(3)
    return LD.sub(rep, s, count=1)


def contact_href(prefix, town=None):
    q = "service=" + quote(SERVICE_VALUE)
    if town:
        q += "&amp;town=" + quote(f"{town}, CT")
    return f"{prefix}contact/?{q}"


# ------------------------------------------------------------ town data ----
def town_data(slug):
    s = read(f"{slug}-boat-detailing/index.html")
    name = must(r"<h1>Boat detailing in (.*?), CT</h1>", s).group(1)
    lead = LEAD_OVERRIDE.get(slug) or must(r'<p class="lead">(.*?)</p>', s).group(1)
    fact = must(r'<div class="k">(.*?)</div><div class="v">(.*?)</div>', s).groups()
    spots = []
    for m in re.finditer(r'<div class="spot">.*?<strong>(.*?)</strong>', s, re.S):
        a = re.match(r'<a href="\.\./marinas/([^"/]+)/">(.*?)</a>$', m.group(1))
        spots.append((a.group(2), a.group(1)) if a else (m.group(1), None))
    near = re.findall(r'<a class="chip" href="\.\./([a-z-]+)-boat-detailing/">', s)
    graph, _ = load_ld(s)
    lp = read(f"lp/boat-teak-restoration-{slug}-ct/index.html")
    waters = must(r'<p class="waters">(.*?)</p>', lp).group(1)
    drive = must(r"not just the easy berths\.</h2>\s*<p>(.*?) We are mobile", lp, re.S).group(1)
    i = lp.index("<svg", lp.index('class="wrap townwrap"'))
    svg = lp[i:lp.index("</svg>", i) + 6]
    return dict(slug=slug, name=name, lead=lead, fact=fact, spots=spots, near=near,
                graph=graph["@graph"], waters=waters, drive=drive, svg=svg, src=s, lp=lp)


# -------------------------------------------------------------- schema ----
def node(graph, typ):
    for n in graph:
        t = n["@type"] if isinstance(n["@type"], list) else [n["@type"]]
        if typ in t:
            return n
    raise SystemExit(f"schema node missing: {typ}")


def photo_node(key):
    p = PHOTOS[key]
    return {
        "@type": "ImageObject",
        "@id": f"{SITE}/{HUB}/#photo-{key.replace('_', '-')}",
        "url": f"{SITE}/img/upholstery/{p['file']}",
        "contentUrl": f"{SITE}/img/upholstery/{p['file']}",
        "width": p["w"], "height": p["h"],
        "caption": p["alt"],
        "creator": {"@id": f"{SITE}/#business"},
    }


def offer(name, desc):
    return {
        "@type": "Offer", "name": name, "description": desc,
        "itemOffered": {"@type": "Service", "name": name, "serviceType": "Boat upholstery"},
        "availability": "https://schema.org/InStock",
        "priceSpecification": {"@type": "PriceSpecification", "priceCurrency": "USD",
                               "valueAddedTaxIncluded": False,
                               "description": "Priced by quote, by the job"},
    }


CATALOG = [
    offer("Boat seat reupholstery", "Boat seats recovered in new marine vinyl."),
    offer("Bench and lounge seat reupholstery", "Bench and lounge seating recovered in new marine vinyl, backrests and bases included."),
    offer("Boat cushion reupholstery", "Loose and fitted boat cushions recovered in new marine vinyl."),
]


def build_graph(base, url, title, desc, town=None):
    g = copy.deepcopy(base)
    business = node(g, "LocalBusiness")
    for k in ("Marine upholstery", "Boat seat reupholstery"):
        if k not in business["knowsAbout"]:
            business["knowsAbout"].append(k)
    out = [node(g, "WebSite"), node(g, "ImageObject"), node(g, "Person"), business,
           photo_node("before"), photo_node("after")]
    crumbs = [("Home", f"{SITE}/"), ("Services", f"{SITE}/services/"), ("Boat Upholstery", f"{SITE}/{HUB}/")]
    if town:
        crumbs.append((town["name"], url))
    out.append({
        "@type": "BreadcrumbList", "@id": url + "#breadcrumb",
        "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": u}
                            for i, (n, u) in enumerate(crumbs)],
    })
    page = node(g, "WebPage")
    page.update({
        "@id": url + "#webpage", "url": url, "name": title, "description": desc,
        "primaryImageOfPage": {"@id": photo_node("after")["@id"]},
        "breadcrumb": {"@id": url + "#breadcrumb"},
        "significantLink": [f"{SITE}/{HUB}/", f"{SITE}/services/", f"{SITE}/contact/"],
        "mainEntity": {"@id": url + "#service"},
    })
    service = {
        "@type": "Service", "@id": url + "#service",
        "serviceType": "Boat upholstery", "category": "Marine upholstery",
        "description": ("Marine vinyl upholstery for boat seats, bench seating, and cushions"
                        + (f" in {town['name']}, CT" if town else " along the Connecticut shoreline")
                        + ", quoted by the job."),
        "provider": {"@id": f"{SITE}/#business"},
        "image": [{"@id": photo_node("after")["@id"]}, {"@id": photo_node("before")["@id"]}],
        "hasOfferCatalog": {"@type": "OfferCatalog", "name": "Boat upholstery services",
                            "itemListElement": CATALOG},
        "availableChannel": {
            "@type": "ServiceChannel",
            "servicePhone": {"@type": "ContactPoint", "telephone": "+1-203-258-8281",
                             "contactType": "customer service", "areaServed": "US",
                             "availableLanguage": "English"},
            "serviceUrl": f"{SITE}/contact/",
        },
    }
    if town:
        city = node(g, "City")
        service["name"] = f"Boat upholstery in {town['name']}, CT"
        service["areaServed"] = {"@id": city["@id"]}
        out += [page, city, service]
    else:
        for k in ("spatialCoverage", "contentLocation", "mentions"):
            page.pop(k, None)
        page["@type"] = ["WebPage", "FAQPage"]
        page["about"] = [{"@id": f"{SITE}/#business"}, {"@id": url + "#service"}]
        page["mainEntity"] = [{"@type": "Question", "name": q,
                               "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in FAQS]
        service["name"] = "Boat upholstery"
        service["areaServed"] = copy.deepcopy(business["areaServed"])
        out += [page, service]
    return {"@context": "https://schema.org", "@graph": out}


# ------------------------------------------------------- page fragments ----
def figure(key, tag, prefix):
    p = PHOTOS[key]
    return (f'<figure><img src="{prefix}img/upholstery/{p["file"]}" alt="{esc(p["alt"])}" '
            f'width="{p["w"]}" height="{p["h"]}" loading="lazy" decoding="async">'
            f'<span class="tag">{tag}</span><figcaption>{esc(p["cap"])}</figcaption></figure>')


def pair(a, b, prefix, tags=("Before", "After")):
    return (f'<div class="ba">\n        {figure(a, tags[0], prefix)}\n'
            f'        {figure(b, tags[1], prefix)}\n      </div>')


def factbar(*facts):
    return ('<div class="factbar">\n' + "\n".join(
        f'        <div><div class="k">{k}</div><div class="v">{v}</div></div>' for k, v in facts)
        + "\n      </div>")


def recover_section(cls=""):
    cards = "\n".join(f'        <div class="upcard"><h3>{esc(t)}</h3><p>{esc(d)}</p></div>' for t, d in RECOVER)
    c = f' class="{cls}"' if cls else ""
    return f"""  <section{c}>
    <div class="wrap">
      <span class="eyebrow">What we recover</span>
      <h2>Seats, benches, cushions, and more.</h2>
      <div class="upgrid">
{cards}
      </div>
    </div>
  </section>"""


def steps_section(cls=""):
    cards = "\n".join(
        f'        <div class="upcard"><span class="n" aria-hidden="true">{i:02d}</span><h3>{esc(t)}</h3><p>{esc(d)}</p></div>'
        for i, (t, d) in enumerate(STEPS, 1))
    c = f' class="{cls}"' if cls else ""
    return f"""  <section{c}>
    <div class="wrap">
      <span class="eyebrow">How it works</span>
      <h2>Three steps, no guesswork.</h2>
      <div class="steps">
{cards}
      </div>
    </div>
  </section>"""


REVIEWS_SLOT = '  <!-- reviews:start --><section class="bg-mist revs-section" id="reviews"></section><!-- reviews:end -->'


def cta(heading, text, contact):
    return f"""  <div class="ctaband">
    <div class="wrap inner" style="padding-top:2.6rem;padding-bottom:2.6rem">
      <div>
        <h2>{heading}</h2>
        <p>{text}</p>
      </div>
      <div style="display:flex;gap:.85rem;flex-wrap:wrap">
        <a class="btn btn-primary" href="{TEL}">Call {PHONE}</a>
        <a class="btn btn-ghost" href="{contact}">Request a quote</a>
      </div>
    </div>
  </div>"""


def shell(src, title, desc, url, graph, main):
    """A full site page: head, header and footer are lifted from an existing town page."""
    head = src[:src.index("</head>")]
    head = re.sub(r"<title>.*?</title>", lambda m: f"<title>{esc(title)}</title>", head, count=1)
    for attr in ('name="description"', 'property="og:description"', 'name="twitter:description"'):
        head = re.sub(rf'(<meta {attr} content=")[^"]*(")', lambda m: m.group(1) + esc(desc) + m.group(2), head)
    for attr in ('property="og:title"', 'name="twitter:title"'):
        head = re.sub(rf'(<meta {attr} content=")[^"]*(")', lambda m: m.group(1) + esc(title) + m.group(2), head)
    for attr in ('property="og:image"', 'name="twitter:image"'):
        head = re.sub(rf'(<meta {attr} content=")[^"]*(")', lambda m: m.group(1) + OG_IMAGE + m.group(2), head)
    head = re.sub(r'(<link rel="canonical" href=")[^"]*(")', lambda m: m.group(1) + url + m.group(2), head)
    head = re.sub(r'(<meta property="og:url" content=")[^"]*(")', lambda m: m.group(1) + url + m.group(2), head)
    head = put_ld(head, json.dumps(graph, indent=2, ensure_ascii=False))
    head = re.sub(r"\n?/\* upholstery-css:start \*/.*?/\* upholstery-css:end \*/\n?", "\n", head, flags=re.S)
    head = swap(head, "</style>", EXTRA_CSS + "</style>", 1)
    header = must(r'<header class="site">.*?</header>', src, re.S).group(0)
    header = swap(header, '<a href="../service-areas/" aria-current="page">Areas</a>', '<a href="../service-areas/">Areas</a>')
    header = swap(header, '<a href="../services/">Services</a>', '<a href="../services/" aria-current="page">Services</a>')
    footer = must(r'<footer class="site">.*?</footer>', src, re.S).group(0)
    tail = src[src.index("</footer>"):]
    scripts = re.findall(r"<script>.*?</script>", tail, re.S)
    keep = [x for x in scripts if "navtoggle" in x or "getElementById('rv-rail')" in x]
    if len(keep) != 2:
        raise SystemExit("could not find the nav and review scripts in the town page")
    return (head + "</head>\n<body>\n" + header + "\n\n<main class=\"up\">\n" + main + "\n</main>\n\n"
            + footer + "\n" + "\n".join(keep) + "\n</body>\n</html>\n")


# --------------------------------------------------------------- pages ----
def hub_page(towns):
    url = f"{SITE}/{HUB}/"
    title = "Boat Upholstery in Connecticut | MBD Marine Care"
    desc = ("Marine vinyl upholstery for boat seats, benches, and cushions on the Connecticut "
            f"shoreline. Cracked, stained seats recovered. Call {PHONE}.")
    chips = "\n".join(f'        <a class="chip" href="../{t["slug"]}-boat-upholstery/">{t["name"]}</a>' for t in towns)
    faqs = "\n".join(f'        <div><h3>{esc(q)}</h3><p>{esc(a)}</p></div>' for q, a in FAQS)
    main = f"""  <div class="pagehead">
    <div class="wrap">
      <p class="crumb"><a href="../">Home</a> / <a href="../services/">Services</a> / Boat Upholstery</p>
      <h1>Boat upholstery in Connecticut</h1>
      <p class="lead">{LEAD}, from Greenwich to Stonington.</p>
      {factbar(FACT_VINYL, FACT_ITEMS, FACT_QUOTE)}
    </div>
  </div>

  <section>
    <div class="wrap">
      <span class="eyebrow">Before and after</span>
      <h2>Bring your interior back to life.</h2>
      <p class="lead muted">{INTRO}</p>
      {pair("before", "after", "../")}
      <p class="uplink">{AFTER_INTRO}</p>
    </div>
  </section>

{recover_section("bg-mist")}

  <section>
    <div class="wrap two">
      <div>
        <span class="eyebrow">The material</span>
        <h2>Marine vinyl, because a boat is not a living room.</h2>
      </div>
      <div>
        <p>Most of what we recover goes back on in marine vinyl. It is made to sit in the sun, get rained on, take salt spray, and dry out again, which is where ordinary vinyl gives up.</p>
        <p>It also has to look right next to the rest of the boat. Plain or piped, close to the original or something cleaner: that gets settled when we quote.</p>
      </div>
    </div>
    <div class="wrap">
      {pair("lounge_before", "lounge_wip", "../", ("Before", "In progress"))}
    </div>
  </section>

{steps_section("bg-sand")}

  <section>
    <div class="wrap">
      <span class="eyebrow">Where we work</span>
      <h2>Upholstery along the whole Connecticut shoreline.</h2>
      <p class="lead muted">Greenwich to Stonington, the same towns we detail in. Pick yours.</p>
      <div class="chips">
{chips}
      </div>
    </div>
  </section>

  <section class="bg-mist">
    <div class="wrap">
      <span class="eyebrow">Questions</span>
      <h2>Boat upholstery, answered.</h2>
      <div class="upfaq">
{faqs}
      </div>
    </div>
  </section>

  <section>
    <div class="wrap">
      <span class="eyebrow">While we are at it</span>
      <h2>New seats deserve a clean boat.</h2>
      <p class="lead muted">Detailing is the other half of the job. Fresh upholstery next to a chalky hull only gets a boat halfway there.</p>
      <div class="chips">
        <a class="chip" href="../services/#wash-wax">Wash &amp; Wax</a>
        <a class="chip" href="../services/#buff-shine">Buff &amp; Shine</a>
        <a class="chip" href="../services/#ceramic">Ceramic Coating</a>
        <a class="chip" href="../services/">All services &amp; pricing</a>
      </div>
    </div>
  </section>

{REVIEWS_SLOT}

{cta("Seats past their best?", "Call or send a message for a free quote on boat upholstery.", contact_href("../"))}"""
    base = towns[TOWNS.index("milford")]
    return shell(base["src"], title, desc, url, build_graph(base["graph"], url, title, desc), main)


def town_page(t, by_slug):
    name, slug = t["name"], t["slug"]
    url = f"{SITE}/{slug}-boat-upholstery/"
    title = f"Boat Upholstery in {name}, CT | MBD Marine Care"
    desc = (f"Boat upholstery in {name}, CT. Cracked, stained boat seats, benches, and cushions "
            f"recovered in new marine vinyl. Quoted by the job. Call {PHONE}.")
    local = t["lead"] if slug == "milford" else f'{t["lead"]} {t["drive"]}'
    spots = "\n".join(
        (f'          <a class="chip" href="../marinas/{s}/">{n}</a>' if s else f'          <span class="chip">{n}</span>')
        for n, s in t["spots"])
    near = "\n".join(f'        <a class="chip" href="../{n}-boat-upholstery/">Upholstery in {by_slug[n]["name"]}</a>'
                     for n in t["near"] if n in by_slug)
    main = f"""  <div class="pagehead">
    <div class="wrap">
      <p class="crumb"><a href="../">Home</a> / <a href="../services/">Services</a> / <a href="../{HUB}/">Boat Upholstery</a> / {name}</p>
      <h1>Boat upholstery in {name}, CT</h1>
      <p class="lead">Cracked, stained, sun-hardened seats recovered in new marine vinyl, for boats kept around {t["waters"]}.</p>
      {factbar(t["fact"], FACT_VINYL, FACT_QUOTE)}
    </div>
  </div>

  <section>
    <div class="wrap">
      <span class="eyebrow">Before and after</span>
      <h2>Tired seats, recovered.</h2>
      <p class="lead muted">{INTRO}</p>
      {pair("before", "after", "../")}
      <p class="uplink">{AFTER_INTRO}</p>
    </div>
  </section>

  <section class="bg-mist">
    <div class="wrap townmap">
      {t["svg"]}
      <div>
        <span class="eyebrow">{name}, Connecticut</span>
        <h2>Upholstery for boats kept in {name}.</h2>
        <p>{local}</p>
        <p>Wherever a boat sits around {t["waters"]}, the seats take the same beating all season: sun, rain, and damp. Marine vinyl is made for exactly that, and it is what we recover most seats in.</p>
        <p class="ctl">Where we already work in {name}</p>
        <div class="chips" style="margin-top:.7rem">
{spots}
        </div>
        <p class="townnote">We already service these marinas, clubs, and yards for detailing. Boats kept at home on the trailer are fine too. Town boundaries from Connecticut open data.</p>
      </div>
    </div>
  </section>

{recover_section()}

{steps_section("bg-sand")}

  <section>
    <div class="wrap">
      <span class="eyebrow">Nearby</span>
      <h2>Also in {name}, and the towns next door.</h2>
      <div class="chips">
        <a class="chip" href="../{slug}-boat-detailing/">Boat detailing in {name}</a>
{near}
        <a class="chip" href="../{HUB}/">All boat upholstery</a>
      </div>
    </div>
  </section>

{REVIEWS_SLOT}

{cta(f"Boat in {name}? Let us look at the seats.", "Call or send a message for a free quote on boat upholstery.", contact_href("../", name))}"""
    return shell(t["src"], title, desc, url, build_graph(t["graph"], url, title, desc, t), main)


def landing_page(t):
    name, slug = t["name"], t["slug"]
    lead = LEAD + "."
    s = t["lp"]
    desc = (f"Boat upholstery in {name}, CT. Cracked and stained seats, benches, and cushions "
            f"recovered in new marine vinyl. Call {PHONE}.")
    s = swap(s, f"Teak Restoration in {name}, CT | MBD Marine Care", f"Boat Upholstery in {name}, CT | MBD Marine Care")
    for attr in ('name="description"', 'property="og:description"', 'name="twitter:description"'):
        s = re.sub(rf'(<meta {attr} content=")[^"]*(")', lambda m: m.group(1) + esc(desc) + m.group(2), s)
    for attr in ('property="og:image"', 'name="twitter:image"'):
        s = re.sub(rf'(<meta {attr} content=")[^"]*(")', lambda m: m.group(1) + OG_IMAGE + m.group(2), s)
    s = swap(s, f"lp/boat-teak-restoration-{slug}-ct", f"lp/boat-upholstery-{slug}-ct")
    s = swap(s, f'"name": "Teak Restoration in {name}, CT"', f'"name": "Boat Upholstery in {name}, CT"')
    s = swap(s, '"serviceType": "boat teak restoration"', '"serviceType": "boat upholstery"')
    teak = "Cleaning, brightening, and sealing teak that has gone gray, without scrubbing the life out of the grain."
    s = swap(s, f'"description": "{teak}"', f'"description": "{lead}"')
    s = swap(s, f"Teak Restoration &middot; {name}, CT", f"Boat Upholstery &middot; {name}, CT")
    s = swap(s, f"<h1>Boat teak restoration in {name}, CT.</h1>", f"<h1>Boat upholstery in {name}, CT.</h1>")
    s = swap(s, f'<p class="lead">{teak}</p>', f'<p class="lead">{lead}</p>')
    s = swap(s, '<input type="hidden" name="service" value="Teak Restoration">',
             f'<input type="hidden" name="service" value="{SERVICE_VALUE}">')
    s = swap(s, """<div class="field" data-field>
<label for="qf-length">Boat length (feet) <span aria-hidden="true">*</span></label>
<input id="qf-length" name="length" type="number" min="8" max="200" step="1" required aria-required="true" placeholder="26">
<span class="err" id="qf-length-err">A length between 8 and 200 feet, please.</span>
</div>""", """<div class="field" data-field>
<label for="qf-boat">Boat make and model</label>
<input id="qf-boat" name="boat" type="text" placeholder="Grady-White 232 Gulfstream">
</div>""")
    s = swap(s, "Marina, yacht club, dock, or your driveway. We come to the boat.", "Marina, yacht club, dock, or your driveway.")
    s = swap(s, """<label for="qf-qual">What teak are we looking at? <span aria-hidden="true">*</span></label>
<select id="qf-qual" name="teak_type" required aria-required="true">
<option value="">Choose one</option><option value="Cockpit and swim platform">Cockpit and swim platform</option><option value="Decks">Decks</option><option value="Trim, rails and caprails">Trim, rails and caprails</option><option value="Interior teak">Interior teak</option>
</select>""", """<label for="qf-qual">What needs recovering? <span aria-hidden="true">*</span></label>
<select id="qf-qual" name="upholstery_item" required aria-required="true">
<option value="">Choose one</option><option value="Seats">Seats</option><option value="Bench or lounge seating">Bench or lounge seating</option><option value="Cushions">Cushions</option><option value="A few different pieces">A few different pieces</option><option value="Not sure yet">Not sure yet</option>
</select>""")
    s = swap(s, 'placeholder="Make and model, when you need it done, access details, anything unusual."',
             'placeholder="How many pieces, what shape they are in, when you need them back, anything unusual."')
    s = swap(s, "<h2>Boat teak restoration, done properly.</h2>", "<h2>Boat upholstery, done properly.</h2>")
    s = swap(s, f"<p>{teak}</p>", f"<p>{lead}</p>")
    s = swap(s, '<p class="muted">Quoted after we look at her, because the honest number depends on condition.</p>',
             '<p class="muted">Quoted by the job, because one cushion and a full cockpit are not the same amount of work.</p>')
    s = swap(s, "<li>Cleaned and brightened rather than aggressively sanded</li><li>Grain protected, because teak does not grow back</li><li>Sealed or left natural, your call</li><li>Honest word when a piece belongs with a finish carpenter</li>",
             "<li>New marine vinyl, made for sun, salt, and wet</li><li>Seats, benches, and cushions, one piece or the whole set</li><li>Clean seams and piping, like the seat in the photo</li><li>Quoted up front, by the job</li>")
    b, a = PHOTOS["before"], PHOTOS["after"]
    s = swap(s, 'aria-label="Compare boat teak before and after restoration"', 'aria-label="Compare a boat bench seat before and after reupholstery"')
    s = swap(s, """<img src="../../img/teak/teak-after.jpg" alt="Boat teak after cleaning, brightening and sealing"
 width="598" height="861" loading="lazy" decoding="async">""",
             f"""<img src="../../img/upholstery/{a['file']}" alt="{esc(a['alt'])}"
 width="{a['w']}" height="{a['h']}" loading="lazy" decoding="async">""")
    s = swap(s, """<img src="../../img/teak/teak-before.jpg" alt="The same teak gone gray and dull before restoration"
 width="598" height="861" loading="lazy" decoding="async">""",
             f"""<img src="../../img/upholstery/{b['file']}" alt="{esc(b['alt'])}"
 width="{b['w']}" height="{b['h']}" loading="lazy" decoding="async">""")
    s = swap(s, "Drag to compare. Real teak we restored, not a stock photo.", "Drag to compare. A real seat we recovered, not a stock photo.")
    s = swap(s, "We are mobile, so we bring water, power, and everything else to the boat rather than asking you to move her.",
             "We already service the marinas and yards here, so tell us where she is kept and we will work out the simplest way to get the seats done.")
    i = s.rindex("<section", 0, s.index(f'<span class="eyebrow">Why {name} is like this</span>'))
    j = s.index("</section>", i) + len("</section>")
    s = s[:i] + f"""<section>
<div class="wrap">
<div class="measure">
<span class="eyebrow">Why seats give up</span>
<h2>Sun, rain, and damp, all season.</h2>
<p class="waters">{t["waters"]}</p>
<p class="lead">{t["lead"]}</p>
<p>Vinyl fails the same way everywhere on the shoreline. The sun hardens it, the seams split, and once water gets into the foam underneath, the stains follow.</p>
<p><strong>Boat upholstery in {name}:</strong> New marine vinyl on the seats, benches, and cushions that need it, quoted by the job once we know what you have.</p>
</div>
<div class="priceband">
<span class="amt num">Quoted by the job</span>
<p>Tell us how many pieces there are and what shape they are in, and we will come back with a number.</p>
</div>
</div>
</section>""" + s[j:]
    s = swap(s, "Tell us the length and where she is kept, and we will come back with a number.",
             "Tell us what needs recovering and where she is kept, and we will come back with a number.")
    s = swap(s, "'My teak looks closer to the before in your photo.'", "'My seats look closer to the before in your photo.'")
    s = swap(s, "'Boat length: '+(o.length||'')+' ft'", "'Boat: '+(o.boat||'')")
    for leftover in ("teak", "Teak"):
        if leftover in s:
            raise SystemExit(f"teak wording left in the {name} landing page")
    return s


# ------------------------------------------------ patches to old pages ----
def patch_footers():
    n = 0
    for dirpath, _, files in os.walk(ROOT):
        rel_dir = os.path.relpath(dirpath, ROOT)
        if rel_dir.startswith((".git", "lp", "tools")):
            continue
        for f in files:
            if not f.endswith(".html"):
                continue
            rel = os.path.normpath(os.path.join(rel_dir, f))
            s = read(rel)
            if "boat-upholstery/\">Boat upholstery</a>" in s:
                continue
            new = re.sub(r'([ \t]*)<a href="((?:\.\./)*)services/">Services &amp; pricing</a>',
                         lambda m: m.group(0) + f'\n{m.group(1)}<a href="{m.group(2)}{HUB}/">Boat upholstery</a>', s)
            n += write(rel, new)
    return n


def patch_knows_about():
    n = 0
    for dirpath, _, files in os.walk(ROOT):
        if os.path.relpath(dirpath, ROOT).startswith((".git", "tools")):
            continue
        for f in files:
            if not f.endswith(".html"):
                continue
            rel = os.path.relpath(os.path.join(dirpath, f), ROOT)
            s = read(rel)
            if '"Marine upholstery"' in s:
                continue
            new = re.sub(r'"Boat winterization"\n(\s*)\]',
                         lambda m: f'"Boat winterization",\n{m.group(1)}  "Marine upholstery",\n{m.group(1)}  "Boat seat reupholstery"\n{m.group(1)}]', s)
            n += write(rel, new)
    return n


def patch_services():
    rel = "services/index.html"
    s = read(rel)
    if 'id="upholstery"' in s:
        return 0
    tick = must(r'<ul class="incl">\s*<li>(<svg.*?</svg>)', s, re.S).group(1)
    a = PHOTOS["after"]
    items = "\n".join(f"            <li>{tick}{x}</li>" for x in
                      ("Boat seats", "Bench and lounge seating", "Cushions", "Marine vinyl, made for sun and salt"))
    row = f"""

      <article class="svc-row" id="upholstery">
        <img class="svc-photo" src="../img/upholstery/boat-bench-seat-recovered-marine-vinyl.jpg" alt="{esc(a['alt'])}" width="1400" height="1050" loading="lazy" decoding="async">
        <div>
          <span class="svc-tag">Marine upholstery</span>
          <h2>Boat Upholstery</h2>
          <p class="muted">Cracked, stained, sun-hardened seats recovered in new marine vinyl, so the interior keeps up with the hull.</p>
          <div class="svc-price quote">By quote</div>
          <p class="note">Priced by the job, not by the foot. <a href="../{HUB}/">See boat upholstery, with before and after photos &rarr;</a></p>
        </div>
        <div>
          <ul class="incl">
{items}
          </ul>
        </div>
      </article>"""
    i = s.index("</article>", s.index('<article class="svc-row" id="seasonal">')) + len("</article>")
    s = s[:i] + row + s[i:]
    data, dump = load_ld(s)
    if dump:
        cat = node(data["@graph"], "OfferCatalog")
        cat["itemListElement"].append(offer("Boat Upholstery", "Boat seats, bench seating, and cushions recovered in new marine vinyl."))
        s = put_ld(s, dump(data))
    return write(rel, s)


def patch_home():
    rel = "index.html"
    s = read(rel)
    if "upholstery-css:start" in s:
        return 0
    s = swap(s, "</style>", "\n/* upholstery-css:start */\n" + BA_CSS + "/* upholstery-css:end */\n</style>", 1)
    block = f"""<section class="bg-mist">
    <div class="wrap">
      <span class="eyebrow">New: boat upholstery</span>
      <h2>Bring your interior back to life.</h2>
      <p class="lead muted">Cracked, stained seats recovered in new marine vinyl. Seats, benches, cushions, and more.</p>
      {pair("before", "after", "")}
      <div class="chips" style="margin-top:1.6rem">
        <a class="chip" href="{HUB}/">Boat upholstery</a>
        <a class="chip" href="{contact_href('')}">Get a quote</a>
      </div>
    </div>
  </section>

  """
    i = s.rindex("<section>", 0, s.index('<span class="eyebrow">Shrink wrap gallery</span>'))
    s = s[:i] + block + s[i:]
    data, dump = load_ld(s)
    if dump:
        cat = node(data["@graph"], "LocalBusiness").get("hasOfferCatalog")
        if cat:
            cat["itemListElement"].append(offer("Boat Upholstery", "Boat seats, bench seating, and cushions recovered in new marine vinyl."))
            s = put_ld(s, dump(data))
    return write(rel, s)


def patch_town(t):
    rel = f'{t["slug"]}-boat-detailing/index.html'
    s = read(rel)
    if f'{t["slug"]}-boat-upholstery/' in s:
        return 0
    i = s.index('<div class="svc">', s.index('<span class="eyebrow">Services in '))
    j = s.index("\n      </div>", i) + len("\n      </div>")
    line = (f'\n      <p class="muted" style="margin:1.4rem 0 0">New in {t["name"]}: '
            f'<a href="../{t["slug"]}-boat-upholstery/">boat upholstery</a>. Seats, benches, and cushions '
            f'recovered in marine vinyl, quoted by the job.</p>')
    return write(rel, s[:j] + line + s[j:])


def patch_faqs():
    rel = "faqs/index.html"
    s = read(rel)
    q, a = SITE_FAQ
    if q in s:
        return 0
    n = len(re.findall(r'<div class="qa">', s)) + 1
    block = f"""

      <div class="qa">
        <span class="n">{n:02d}</span>
        <div class="rule" aria-hidden="true"></div>
        <h2>{esc(q)}</h2>
        <p>{esc(a)} See <a href="../{HUB}/">boat upholstery</a> for before and after photos.</p>
      </div>"""
    last = s.rindex('<div class="qa">')
    end = s.index("</div>\n", s.index("</p>", last)) + len("</div>")
    s = s[:end] + block + s[end:]
    data, dump = load_ld(s)
    if dump:
        node(data["@graph"], "FAQPage")["mainEntity"].append(
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}})
        s = put_ld(s, dump(data))
    return write(rel, s)


def patch_contact():
    rel = "contact/index.html"
    s = read(rel)
    if f'<option value="{SERVICE_VALUE}">' in s:
        return 0
    opt = '<option value="Not sure yet, please advise">'
    indent = must(r"([ \t]*)" + re.escape(opt), s).group(1)
    s = swap(s, indent + opt, f'{indent}<option value="{SERVICE_VALUE}">{SERVICE_VALUE}</option>\n{indent}{opt}', 1)
    hook = "if(lenEl && L >= 8 && L <= 200){ lenEl.value = L; }"
    s = swap(s, hook, hook + """
    // Upholstery pages link here with the service and town already chosen.
    [['qf-service', qs.get('service')], ['qf-town', qs.get('town')]].forEach(function(p){
      var el = document.getElementById(p[0]);
      if(!el || !p[1]) return;
      for(var i = 0; i < el.options.length; i++){
        if(el.options[i].value === p[1]){ el.selectedIndex = i; break; }
      }
    });""", 1)
    return write(rel, s)


def patch_sitemap(towns):
    rel = "sitemap.xml"
    s = read(rel)
    urls = dict(re.findall(r"<url>\s*<loc>(.*?)</loc>\s*<lastmod>(.*?)</lastmod>\s*</url>", s))
    if len(urls) != s.count("<url>"):
        raise SystemExit("sitemap has entries this script does not understand")
    first_run = f"{SITE}/{HUB}/" not in urls
    for u in [f"{SITE}/{HUB}/"] + [f'{SITE}/{t["slug"]}-boat-upholstery/' for t in towns]:
        urls.setdefault(u, LASTMOD)
    if first_run:   # pages whose content changed when upholstery was added
        for u in (f"{SITE}/", f"{SITE}/services/", f"{SITE}/faqs/"):
            urls[u] = LASTMOD
    key = lambda u: u[len(SITE) + 1:] + "index.html"
    body = "".join(f"  <url>\n    <loc>{u}</loc>\n    <lastmod>{urls[u]}</lastmod>\n  </url>\n"
                   for u in sorted(urls, key=key))
    return write(rel, s[:s.index("  <url>")] + body + "</urlset>\n")


# ---------------------------------------------------------------- main ----
def main():
    towns = [town_data(slug) for slug in TOWNS]
    by_slug = {t["slug"]: t for t in towns}
    changed = {
        "footers": patch_footers(),
        "business schema": patch_knows_about(),
        "services page": patch_services(),
        "homepage": patch_home(),
        "town pages": sum(patch_town(t) for t in towns),
        "faqs": patch_faqs(),
        "contact form": patch_contact(),
    }
    # Re-read the town pages so new pages inherit the patched footer and schema.
    towns = [town_data(slug) for slug in TOWNS]
    by_slug = {t["slug"]: t for t in towns}
    changed["service page"] = write_page(f"{HUB}/index.html", hub_page(towns))
    changed["town upholstery pages"] = sum(write_page(f'{t["slug"]}-boat-upholstery/index.html', town_page(t, by_slug)) for t in towns)
    changed["landing pages"] = sum(write(f'lp/boat-upholstery-{t["slug"]}-ct/index.html', landing_page(t)) for t in towns)
    changed["sitemap"] = patch_sitemap(towns)
    for k, v in changed.items():
        print(f"{k}: {int(v)} file(s) written")


if __name__ == "__main__":
    main()
