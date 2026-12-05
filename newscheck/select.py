"""見出しの絞り込み。

1. その日に出たものだけ：直近24時間に公開され、過去の日に一度も載せていない見出しだけを残す
   （Googleニュースは古い記事の日付を付け直して再び出すことがあるため、過去分と照合して外す）
2. 同じ話題をまとめる：似た見出しは1つにまとめ、何媒体が報じたかを数える
3. 2つの欄に分ける
   - 主な話題：多くの媒体が報じた話題（その日の大きな動き）
   - めずらしいネタ：過去2週間の見出しにあまり出てこない言葉を含むもの（普段触れない話題）
   残りは「その他」として畳んでおく
"""
import json
from collections import Counter
from datetime import timedelta
from pathlib import Path

FRESH = timedelta(hours=24)
HISTORY_DAYS = 14


def bigrams(s):
    s = "".join(ch for ch in s if not ch.isspace() and ch not in "「」『』【】()（）［］[]、。・…:：!！?？\"'“”‘’ 　|｜/／-—―~〜")
    return {s[i:i + 2] for i in range(len(s) - 1)}


def similar(a, b, th=0.5):
    if not a or not b:
        return False
    return len(a & b) / min(len(a), len(b)) >= th


def load_history(data_dir, today):
    """過去の日の見出し（今日の分は除く）。"""
    titles = []
    files = sorted(Path(data_dir).glob("????-??-??.json"), reverse=True)
    for f in [f for f in files if f.stem < today][:HISTORY_DAYS]:
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except ValueError:
            continue
        for key in ("agri", "aeon"):
            v = d.get(key)
            if isinstance(v, dict):  # 絞り込み後の形
                v = v.get("top", []) + v.get("rare", []) + v.get("rest", [])
            for x in v or []:
                titles.append(x["title"])
                titles += x.get("also", [])
        titles += [x["title"] for x in d.get("interesting", [])]
        for v in (d.get("posts") or {}).values():
            titles += [x["title"] for x in v]
    return titles


class History:
    def __init__(self, titles):
        self.exact = {"".join(t.split()) for t in titles}
        self.grams = [bigrams(t) for t in titles]
        self.freq = Counter(g for gs in self.grams for g in gs)
        self.n = max(len(titles), 1)

    def seen(self, title):
        if "".join(title.split()) in self.exact:
            return True
        b = bigrams(title)
        return any(similar(b, g, 0.7) for g in self.grams)

    def rarity(self, title):
        """見出しの言葉が過去にどれだけ出てこなかったか（0〜1、大きいほど珍しい）。"""
        b = bigrams(title)
        if not b:
            return 0.0
        return sum(1 for g in b if self.freq[g] <= 1) / len(b)


def fresh(items, now, history):
    return [x for x in items
            if x.get("published") and now - x["published"] <= FRESH and not history.seen(x["title"])]


def cluster(items):
    """似た見出しをまとめる。代表は最も早く出た見出し。"""
    groups = []
    for x in sorted(items, key=lambda x: x["published"]):
        b = bigrams(x["title"])
        for g in groups:
            if similar(b, g["_b"]):
                g["sources"].add(x["source"])
                if x["title"] != g["title"] and len(g["also"]) < 5:
                    g["also"].append(x["title"])
                break
        else:
            groups.append({**x, "_b": b, "sources": {x["source"]}, "also": []})
    return groups


def split(items, now, history, top_n, rare_n):
    groups = cluster(fresh(items, now, history))
    for g in groups:
        g["count"] = len(g.pop("sources"))
        g["rarity"] = round(history.rarity(g["title"]), 2)
        g.pop("_b")
    top = sorted([g for g in groups if g["count"] >= 2], key=lambda g: (-g["count"], -g["published"].timestamp()))[:top_n]
    used = {id(g) for g in top}
    rest = [g for g in groups if id(g) not in used]
    # めずらしいネタ：珍しさ順。同じ媒体ばかりにならないよう1媒体2件まで
    rare, per_src = [], Counter()
    for g in sorted(rest, key=lambda g: (-g["rarity"], -g["published"].timestamp())):
        if per_src[g["source"]] >= 2:
            continue
        per_src[g["source"]] += 1
        rare.append(g)
        if len(rare) >= rare_n:
            break
    used |= {id(g) for g in rare}
    rest = [g for g in groups if id(g) not in used]
    newest = lambda lst: sorted(lst, key=lambda g: g["published"], reverse=True)  # noqa: E731
    return {"top": top, "rare": newest(rare), "rest": newest(rest)}
