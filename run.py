"""ニュース・話題チェック：毎朝の取得と保存。

使い方: python run.py            （今日の分を取得して docs/data/ に保存）
"""
import json
import time
from datetime import datetime, timedelta
from pathlib import Path

from newscheck import feeds, select
from newscheck.feeds import JST

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "docs" / "data"
CFG = json.loads((ROOT / "config" / "sources.json").read_text(encoding="utf-8"))
WINDOW = timedelta(hours=30)  # 取得時の大まかな幅。最終的には select.py で直近24時間に絞る


def norm(t):
    return "".join(t.split()).lower()


def collect(queries, errors, label):
    items = []
    for q in queries:
        try:
            items += feeds.google_news(q)
        except Exception as e:  # noqa: BLE001
            errors.append(f"{label}「{q}」の取得に失敗（{type(e).__name__}）")
            print(f"  {label} {q}: {e}")
        time.sleep(1)
    return items


def dedupe_sort(items, now):
    seen, out = set(), []
    for x in items:
        if x["published"] and now - x["published"] > WINDOW:
            continue
        k = norm(x["title"])
        if k in seen or x["url"] in seen:
            continue
        seen.update({k, x["url"]})
        out.append(x)
    out.sort(key=lambda x: x["published"] or now, reverse=True)
    return out


def is_agri(title, c):
    t = title
    for w in c["exclude_words"]:
        t = t.replace(w, "")
    return any(w in t for w in c["title_words"]) or any(ch in t for ch in c["title_chars"])


def is_aeon(title, c):
    t = title
    for w in c["exclude_words"]:
        t = t.replace(w, "")
    return any(w in t for w in c["title_words"])


def posts(cfg, n, errors, label, match, exclude, history):
    """note のハッシュタグ新着を優先し、足りなければ Googleニュース経由の note 投稿で補う。"""
    now = datetime.now(JST)
    tagged, searched = [], []
    for tag in cfg["hashtags"]:
        try:
            tagged += feeds.note_hashtag(tag)
        except Exception as e:  # noqa: BLE001
            errors.append(f"投稿（{label}・note #{tag}）の取得に失敗（{type(e).__name__}）")
            print(f"  note #{tag}: {e}")
        time.sleep(1)
    for q in cfg["search"]:
        try:
            searched += [x for x in feeds.note_via_google(q) if match(x["title"])]
        except Exception as e:  # noqa: BLE001
            errors.append(f"投稿（{label}・note検索「{q}」）の取得に失敗（{type(e).__name__}）")
            print(f"  note検索 {q}: {e}")
        time.sleep(1)

    def ok(x):
        if any(w in x["title"] for w in exclude) or history.seen(x["title"]):
            return False
        return bool(x["published"]) and now - x["published"] <= select.FRESH

    out, seen = [], set()
    for group in (tagged, searched):
        for x in sorted(filter(ok, group), key=lambda x: x["published"] or now, reverse=True):
            k = norm(x["title"])
            if k in seen or x["url"] in seen:
                continue
            seen.update({k, x["url"]})
            out.append(x)
    out = out[:n]
    out.sort(key=lambda x: x["published"] or now, reverse=True)
    return [{k: v for k, v in x.items() if k != "tag"} for x in out]


def ser(items):
    if isinstance(items, dict):
        return {k: ser(v) for k, v in items.items()}
    return [{**x, "published": x["published"].isoformat(timespec="minutes") if x.get("published") else None} for x in items]


def main():
    now = datetime.now(JST)
    day = now.strftime("%Y-%m-%d")
    errors = []
    history = select.History(select.load_history(DATA, day))
    sc = CFG["select"]

    print("農業の記事")
    agri = [x for x in dedupe_sort(collect(CFG["agri"]["queries"], errors, "農業"), now) if is_agri(x["title"], CFG["agri"])]
    agri = select.split(agri, now, history, sc["top"], sc["rare"])
    print("  " + " / ".join(f"{k} {len(v)}" for k, v in agri.items()))

    print("イオングループの記事")
    aeon = [x for x in dedupe_sort(collect(CFG["aeon"]["queries"], errors, "イオン"), now) if is_aeon(x["title"], CFG["aeon"])]
    aeon = select.split(aeon, now, history, sc["top"], sc["rare"])
    print("  " + " / ".join(f"{k} {len(v)}" for k, v in aeon.items()))

    print("バズっているキーワード")
    try:
        trends = feeds.google_trends(CFG["trends"]["url"], CFG["trends"]["count"])
    except Exception as e:  # noqa: BLE001
        trends = []
        errors.append(f"Googleトレンドの取得に失敗（{type(e).__name__}）")
        print(f"  {e}")
    print(f"  {[t['keyword'] for t in trends]}")

    print("つぶやき・投稿")
    pc = CFG["posts"]
    posts_agri = posts(pc["agri"], pc["per_category"], errors, "農業", lambda t: is_agri(t, CFG["agri"]), [], history)
    posts_aeon = posts(pc["aeon"], pc["per_category"], errors, "イオン", lambda t: is_aeon(t, CFG["aeon"]), CFG["aeon"]["exclude_words"], history)
    print(f"  農業 {len(posts_agri)} 件 / イオン {len(posts_aeon)} 件")

    print("面白トピック")
    from newscheck.interesting import pick
    interesting, why_empty = pick(
        CFG["interesting"],
        keep=lambda x: bool(x["published"]) and now - x["published"] <= select.FRESH and not history.seen(x["title"]),
    )
    if why_empty:
        errors.append(f"面白トピック：{why_empty}")
    print(f"  {len(interesting)} 件")

    out = {
        "date": day,
        "updated_at": now.isoformat(timespec="minutes"),
        "trends": trends,
        "agri": ser(agri),
        "aeon": ser(aeon),
        "posts": {"agri": ser(posts_agri), "aeon": ser(posts_aeon)},
        "interesting": ser(interesting),
        "errors": errors,
    }
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / f"{day}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    dates = sorted({p.stem for p in DATA.glob("????-??-??.json")}, reverse=True)
    (DATA / "dates.json").write_text(json.dumps(dates, ensure_ascii=False), encoding="utf-8")
    print(f"保存: docs/data/{day}.json（エラー {len(errors)} 件）")


if __name__ == "__main__":
    main()
