import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

BASE = "https://www.jdsports.co.uk"
CATEGORY_URLS = [
    f"{BASE}/p/bags/",
    f"{BASE}/p/beanies/",
]
MAX_PRICE = 10.00
HEAVY_DISCOUNT_PERCENT = 40
STATE_FILE = Path("seen_deals.json")
WEBHOOK = os.environ.get("JD_DISCORD_WEBHOOK", "").strip()
HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36",
    "Accept-Language": "en-GB,en;q=0.9",
}
PRICE_RE = re.compile(r"£\s*([0-9]+(?:\.[0-9]{1,2})?)")
OLD_PRICE_RE = re.compile(r"(?:was|from)\s*£\s*([0-9]+(?:\.[0-9]{1,2})?)", re.I)
NOW_PRICE_RE = re.compile(r"(?:now|now only)\s*£\s*([0-9]+(?:\.[0-9]{1,2})?)", re.I)


def load_seen():
    try:
        return set(json.loads(STATE_FILE.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return set()


def save_seen(seen):
    STATE_FILE.write_text(json.dumps(sorted(seen), indent=2), encoding="utf-8")


def prices_from_text(text):
    old_match = OLD_PRICE_RE.search(text)
    now_match = NOW_PRICE_RE.search(text)
    all_prices = [float(x) for x in PRICE_RE.findall(text)]
    current = float(now_match.group(1)) if now_match else (all_prices[-1] if all_prices else None)
    previous = float(old_match.group(1)) if old_match else None
    return current, previous


def product_card_text(anchor):
    node = anchor
    for _ in range(6):
        if node.parent is None:
            break
        node = node.parent
        text = node.get_text(" ", strip=True)
        if "£" in text and len(text) < 1500:
            return text
    return anchor.get_text(" ", strip=True)


def parse_listing(html):
    soup = BeautifulSoup(html, "html.parser")
    products = {}
    for anchor in soup.select('a[href*="/product/"]'):
        href = anchor.get("href", "")
        if "/product/" not in href:
            continue
        url = urljoin(BASE, href.split("?")[0])
        name = anchor.get_text(" ", strip=True) or anchor.get("aria-label", "").strip()
        if not name:
            continue
        current, previous = prices_from_text(product_card_text(anchor))
        if current is None:
            continue
        discount = round((previous - current) / previous * 100) if previous and previous > current else 0
        if current <= MAX_PRICE or discount >= HEAVY_DISCOUNT_PERCENT:
            products[url] = {
                "name": name, "url": url, "price": current,
                "previous": previous, "discount": discount,
            }
    next_urls = []
    for anchor in soup.select('a[href*="from="]'):
        next_url = urljoin(BASE, anchor.get("href", ""))
        if urlparse(next_url).netloc.endswith("jdsports.co.uk"):
            next_urls.append(next_url)
    return products, next_urls


def scan_category(session, start_url):
    pending = [start_url]
    visited = set()
    found = {}
    # Follow JD's product-list pagination links, with a safety cap.
    while pending and len(visited) < 10:
        url = pending.pop(0)
        if url in visited:
            continue
        visited.add(url)
        response = session.get(url, timeout=30)
        response.raise_for_status()
        products, next_urls = parse_listing(response.text)
        for product_url, product in products.items():
            name = product["name"].lower()
            if "/p/beanies/" in start_url or any(term in name for term in (
                "crossbody", "waist bag", "bum bag", "belt bag", "sling",
                "shoulder bag", "messenger bag", "pouch", "phone carrier"
            )):
                found[product_url] = product
        for next_url in next_urls:
            if next_url not in visited and next_url not in pending:
                pending.append(next_url)
    return found


def send_alert(session, deal):
    old_price = deal["previous"]
    saving = f" (was £{old_price:.2f}, {deal['discount']}% off)" if old_price and deal["discount"] else ""
    message = f"🔥 **JD Deal Hunter**\n**{deal['name']}**\n£{deal['price']:.2f}{saving}\n{deal['url']}"
    if not WEBHOOK:
        print("JD_DISCORD_WEBHOOK is not set; alert printed instead of sent:")
        print(message)
        return
    response = session.post(WEBHOOK, json={"content": message}, timeout=20)
    response.raise_for_status()


def main():
    session = requests.Session()
    session.headers.update(HEADERS)
    seen = load_seen()
    found_count = 0

    for category_url in CATEGORY_URLS:
        print(f"Checking {category_url}")
        try:
            deals = scan_category(session, category_url)
        except requests.RequestException as exc:
            print(f"Failed to scan {category_url}: {exc}", file=sys.stderr)
            continue

        for url, deal in deals.items():
            found_count += 1
            if url not in seen:
                send_alert(session, deal)
                print(f"NEW DEAL: {deal['name']} £{deal['price']:.2f} — {url}")
                seen.add(url)

    save_seen(seen)
    print(f"Scan complete: {found_count} qualifying listings. Alert history saved.")


if __name__ == "__main__":
    main()
