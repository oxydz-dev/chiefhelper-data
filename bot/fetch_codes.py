#!/usr/bin/env python3
"""
Bot des codes cadeaux de Chief Helper.

Lancé par GitHub Actions (voir .github/workflows/gift-codes.yml), il :
  1. lit plusieurs pages web qui listent les codes Whiteout Survival (bot/sources.json) ;
  2. garde seulement les codes rangés dans une partie « actifs / working » de la page ;
  3. accepte un code quand il est vu sur au moins `min_sources` sites différents ;
  4. retire un code quand plus aucun site ne le donne comme actif depuis `forget_after_days` jours,
     ou quand au moins 2 sites le marquent comme expiré ;
  5. met à jour content.json (liste "codes") et monte sa version dans manifest.json.

Les codes ajoutés à la main dans content.json avec "manual": true ne sont jamais touchés.
Uniquement la bibliothèque standard de Python : rien à installer.
"""
import json
import re
import sys
import urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCES = ROOT / "bot" / "sources.json"
STATE = ROOT / "bot" / "state.json"
CONTENT = ROOT / "content.json"
MANIFEST = ROOT / "manifest.json"

UA = "Mozilla/5.0 (compatible; ChiefHelperBot/1.0; +https://oxydz-dev.github.io/chiefhelper-data/)"

ACTIVE_WORDS = ("active", "working", "valid", "new", "current", "latest", "available", "live")
EXPIRED_WORDS = ("expired", "inactive", "old", "no longer", "invalid", "past")

# Mots qui ressemblent à des codes mais n'en sont pas.
STOP = {w.lower() for w in """
code codes reward rewards gems gem free speedup speedups resources resource meat wood coal iron
whiteout survival redeem gift gifts update updated new active expired working list game games
march april may june july august september october november december january february
the and for with how what where when list table rewards1 none click here more steel keys key
open type copy enter tap go select click visit launch claim paste log login logout settings avatar
profile confirm captcha step steps note tip tips check head press find scroll choose input submit
player chief account mail inbox email android ios iphone ipad pc windows mac discord facebook
twitter youtube reddit instagram tiktok official website site page menu button icon screen
""".split()}

CODE_RE = re.compile(r"^[A-Za-z0-9]{4,20}$")

REWARD_TEXT = {
    "en": "Free rewards", "fr": "Récompenses gratuites", "de": "Gratis-Belohnungen",
    "es": "Recompensas gratis", "pt": "Recompensas grátis", "it": "Ricompense gratuite",
    "ru": "Бесплатные награды", "tr": "Ücretsiz ödüller", "ar": "مكافآت مجانية",
    "ko": "무료 보상", "ja": "無料報酬", "zh": "免费奖励", "zh-TW": "免費獎勵",
    "in": "Hadiah gratis", "vi": "Phần thưởng miễn phí", "th": "รางวัลฟรี",
}


class Sections(HTMLParser):
    """Découpe une page en sections (titre h1–h4) et récupère le début de chaque élément de liste/tableau."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.sections = [["", []]]  # [titre, [textes d'éléments]]
        self.skip = 0
        self.in_heading = False
        self.heading = ""
        self.item = None

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript", "nav", "footer", "aside"):
            self.skip += 1
        elif tag in ("h1", "h2", "h3", "h4"):
            self.in_heading, self.heading = True, ""
        elif tag in ("li", "td", "code", "strong", "b") and self.item is None:
            self.item = ""

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript", "nav", "footer", "aside"):
            self.skip = max(0, self.skip - 1)
        elif tag in ("h1", "h2", "h3", "h4") and self.in_heading:
            self.in_heading = False
            self.sections.append([self.heading.strip(), []])
        elif tag in ("li", "td", "code", "strong", "b") and self.item is not None:
            self.sections[-1][1].append(self.item.strip())
            self.item = None

    def handle_data(self, data):
        if self.skip:
            return
        if self.in_heading:
            self.heading += data
        elif self.item is not None:
            self.item += data


def kind_of(title: str) -> str:
    t = title.lower()
    if any(w in t for w in ("how ", "redeem", "where", "what ", "why ", "faq", "get more", "find more")):
        return ""
    if any(w in t for w in EXPIRED_WORDS):
        return "expired"
    if "code" not in t and "gift" not in t:
        return ""
    if any(w in t for w in ACTIVE_WORDS) or "codes" in t:
        return "active"
    return ""


def token(text: str):
    """Premier mot d'un élément de liste, s'il ressemble à un code."""
    first = re.split(r"\s+[-–—:|(]\s*|\s*[:|–—]\s+|\s+", text.strip(), maxsplit=1)[0].strip(" .,;:!*\"'")
    if not CODE_RE.match(first) or first.lower() in STOP:
        return None
    if first.isdigit():
        return None
    if first.isalpha():
        # Un mot ordinaire ("redeem", "Open") n'est presque jamais un code : un code purement
        # alphabétique a au moins deux majuscules (HappyMayDay, gogoWOS, OFFICIALSTORE).
        if sum(ch.isupper() for ch in first) < 2:
            return None
        # Une phrase d'explication qui commence par un mot n'est pas une ligne de code.
        if len(text.split()) > 8:
            return None
    return first


def scan(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en"})
    with urllib.request.urlopen(req, timeout=20) as r:
        html = r.read().decode("utf-8", "replace")
    p = Sections()
    p.feed(html)
    active, expired = set(), set()
    current = ""
    for title, items in p.sections:
        k = kind_of(title)
        if title:
            current = k
        for it in items:
            c = token(it)
            if not c:
                continue
            if current == "active":
                active.add(c)
            elif current == "expired":
                expired.add(c)
    return active, expired


def load(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def main():
    cfg = load(SOURCES, {})
    min_sources = int(cfg.get("min_sources", 2))
    forget_days = int(cfg.get("forget_after_days", 4))
    now = datetime.now(timezone.utc)
    today = now.strftime("%Y-%m-%d")

    seen_active, seen_expired = {}, {}
    ok_sources = 0
    for url in cfg.get("sources", []):
        try:
            a, e = scan(url)
            ok_sources += 1
            print(f"OK  {url}: {len(a)} actifs, {len(e)} expirés")
        except Exception as ex:
            print(f"ERR {url}: {ex}")
            continue
        for c in a:
            seen_active.setdefault(c.lower(), {})[c] = seen_active.get(c.lower(), {}).get(c, 0) + 1
        for c in e:
            seen_expired[c.lower()] = seen_expired.get(c.lower(), 0) + 1

    if ok_sources < 2:
        print("Moins de 2 sources lisibles : on ne change rien.")
        return 0

    state = load(STATE, {"codes": {}})
    codes = state.setdefault("codes", {})
    # Nettoyage : retire ce qui ne passe plus les règles (faux codes d'une ancienne version).
    for low in list(codes):
        if token(codes[low].get("code", "")) is None:
            print(f"Faux code retiré : {codes[low].get('code')}")
            del codes[low]

    for low, spellings in seen_active.items():
        count = sum(spellings.values())
        if count < min_sources or seen_expired.get(low, 0) >= 2:
            continue
        spelling = max(spellings.items(), key=lambda kv: kv[1])[0]  # les codes sont sensibles à la casse
        entry = codes.setdefault(low, {"code": spelling, "first_seen": today})
        entry["code"] = spelling
        entry["last_seen"] = today
        entry["sources"] = count

    for low in list(codes):
        last = datetime.strptime(codes[low].get("last_seen", today), "%Y-%m-%d").replace(tzinfo=timezone.utc)
        if seen_expired.get(low, 0) >= 2 or (now - last).days >= forget_days:
            print(f"Retiré : {codes[low]['code']}")
            del codes[low]

    content = load(CONTENT, {"version": 1, "codes": [], "tips": []})
    manual = [c for c in content.get("codes", []) if c.get("manual")]
    manual_low = {c.get("code", "").lower() for c in manual}
    auto = []
    for low, entry in sorted(codes.items(), key=lambda kv: kv[1].get("first_seen", ""), reverse=True):
        if low in manual_low:
            continue
        auto.append({"code": entry["code"], "reward": REWARD_TEXT, "expires": "", "added": entry["first_seen"]})
    new_codes = manual + auto

    old = [c.get("code") for c in content.get("codes", [])]
    new = [c.get("code") for c in new_codes]
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    if old == new:
        print("Aucun changement de codes.")
        return 0

    content["codes"] = new_codes
    content["version"] = int(content.get("version", 1)) + 1
    CONTENT.write_text(json.dumps(content, ensure_ascii=False, indent=2), encoding="utf-8")

    manifest = load(MANIFEST, {"files": {}})
    f = manifest.setdefault("files", {}).setdefault("content.json", {"version": 1, "min_app": 1})
    f["version"] = int(f.get("version", 1)) + 1
    MANIFEST.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("Codes mis à jour :", ", ".join(new) or "(aucun)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
