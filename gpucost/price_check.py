"""Compare Modal's live price page with prices.json. Reports only, never edits prices."""
import html
import re
import sys
import urllib.request

from gpucost.engine import PRICES


def read_page(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        page = r.read().decode("utf-8", "replace")
    page = re.sub(r"(?s)<(script|style|svg).*?</\1>", "", page)
    return re.sub(r"\s*\n\s*", "\n", html.unescape(re.sub(r"<[^>]+>", "\n", page)))


def compare(text, modal=PRICES["modal"]):
    """List every GPU whose price moved or can no longer be found."""
    problems = []
    for gpu in modal["gpus"].values():
        found = re.search(re.escape(gpu["name"]) + r"\n\$\n(0\.\d+)", text)
        if not found:
            problems.append(f"{gpu['name']}: price not found on the page")
        elif abs(float(found[1]) - gpu["sec"]) > 1e-9:
            problems.append(f"{gpu['name']}: page says {found[1]}, prices.json says {gpu['sec']}")
    return problems


def main():
    problems = compare(read_page(PRICES["modal"]["source"]))
    print("\n".join(problems) or f"All Modal GPU prices still match (saved {PRICES['checked']}).")
    return problems


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
