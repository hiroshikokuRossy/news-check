"""RSS / API からの取得。見出し・媒体名・リンク・日時だけを扱い、本文は持たない。"""
import email.utils
import json
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

JST = timezone(timedelta(hours=9))
UA = "Mozilla/5.0 (compatible; news-check/1.0)"
HT = "{https://trends.google.com/trending/rss}"


def get(url, timeout=30, retries=2):
    last = None
    for i in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "ja,en;q=0.8"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(2 * (i + 1))
    raise last


def parse_date(s):
    if not s:
        return None
    try:
        d = email.utils.parsedate_to_datetime(s)
    except (TypeError, ValueError):
        try:
            d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        except ValueError:
            return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d.astimezone(JST)


def _text(el, tag):
    x = el.find(tag)
    return (x.text or "").strip() if x is not None and x.text else ""


def parse_rss(data):
    """RSS 2.0 / Atom を {title, source, url, published} の一覧にする。"""
    root = ET.fromstring(data)
    out = []
    for it in root.iter("item"):
        src_el = it.find("source")
        out.append({
            "title": _text(it, "title"),
            "source": (src_el.text or "").strip() if src_el is not None and src_el.text else "",
            "url": _text(it, "link"),
            "published": parse_date(_text(it, "pubDate") or _text(it, "{http://purl.org/dc/elements/1.1/}date")),
        })
    atom = "{http://www.w3.org/2005/Atom}"
    for it in root.iter(atom + "entry"):
        link = it.find(atom + "link")
        out.append({
            "title": _text(it, atom + "title"),
            "source": "",
            "url": link.get("href", "") if link is not None else "",
            "published": parse_date(_text(it, atom + "updated") or _text(it, atom + "published")),
        })
    return [x for x in out if x["title"] and x["url"]]


def google_news(query, hl="ja", gl="JP"):
    """Googleニュースのキーワード検索（直近1日）。見出し末尾の「 - 媒体名」を分ける。"""
    q = urllib.parse.quote(f"{query} when:1d")
    url = f"https://news.google.com/rss/search?q={q}&hl={hl}&gl={gl}&ceid={gl}:{hl}"
    items = parse_rss(get(url))
    for x in items:
        if x["source"] and x["title"].endswith(" - " + x["source"]):
            x["title"] = x["title"][: -len(" - " + x["source"])].strip()
    return items


def google_trends(url, count):
    root = ET.fromstring(get(url))
    rows = []
    for it in root.iter("item"):
        traffic = _text(it, HT + "approx_traffic")
        n = int(re.sub(r"[^0-9]", "", traffic) or 0)
        news = []
        for ni in it.findall(HT + "news_item"):
            t, u = _text(ni, HT + "news_item_title"), _text(ni, HT + "news_item_url")
            if t and u:
                news.append({"title": t, "url": u, "source": _text(ni, HT + "news_item_source")})
        kw = _text(it, "title")
        rows.append({
            "keyword": kw,
            "traffic": traffic,
            "traffic_n": n,
            "url": "https://www.google.com/search?q=" + urllib.parse.quote(kw),
            "news": news[:3],
        })
    rows.sort(key=lambda r: r["traffic_n"], reverse=True)
    return rows[:count]


def note_hashtag(tag):
    """note のハッシュタグの新着（RSS）。そのタグが付いた投稿なので、見出しにキーワードが無くても関連とみなす。"""
    url = f"https://note.com/hashtag/{urllib.parse.quote(tag)}/rss"
    items = parse_rss(get(url))
    for x in items:
        x["source"] = "note"
        x["tag"] = tag
    return items


def note_via_google(query):
    """Googleニュース経由で note.com の投稿を探す（ハッシュタグで足りないときの補い）。"""
    items = google_news(f"site:note.com {query}")
    for x in items:
        x["source"] = "note" + ("・" + x["source"] if x["source"] and x["source"] != "note（ノート）" else "")
    return items
