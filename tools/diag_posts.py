"""投稿の取得元の診断（手動実行用）。"""
import sys, urllib.parse
sys.path.insert(0, ".")
from newscheck import feeds
q = "農業"
e = urllib.parse.quote
tests = {
 "note v3": f"https://note.com/api/v3/searches?context=note&q={e(q)}&size=5&start=0&sort=new",
 "note v2": f"https://note.com/api/v2/searches?context=note&q={e(q)}&size=5&start=0",
 "note hashtag rss": f"https://note.com/hashtag/{e(q)}/rss",
 "hatena q": f"https://b.hatena.ne.jp/q/{e(q)}?target=all&date_range=1w&sort=recent&mode=rss",
 "hatena search": f"https://b.hatena.ne.jp/search/text?q={e(q)}&mode=rss&sort=recent",
 "gnews site:note": f"https://news.google.com/rss/search?q={e('site:note.com '+q+' when:1d')}&hl=ja&gl=JP&ceid=JP:ja",
 "gnews site:hatenablog": f"https://news.google.com/rss/search?q={e('site:hatenablog.com '+q+' when:1d')}&hl=ja&gl=JP&ceid=JP:ja",
 "bing site:note": f"https://www.bing.com/search?q={e('site:note.com '+q)}&format=rss&setlang=ja&cc=JP&qft=interval%3d%227%22",
 "bing news": f"https://www.bing.com/news/search?q={e(q)}&format=rss&cc=JP",
 "ameblo": f"https://ameblo.jp/s/?q={e(q)}",
}
for name, url in tests.items():
    try:
        data = feeds.get(url, retries=0)
        head = data[:200].decode("utf-8", "replace").replace("\n", " ")
        try:
            items = feeds.parse_rss(data)
            print(f"OK {name}: {len(data)}B, items={len(items)}", [i["title"][:30] for i in items[:3]])
        except Exception:
            print(f"OK {name}: {len(data)}B (not rss) {head[:120]}")
    except Exception as ex:
        print(f"NG {name}: {ex}")
