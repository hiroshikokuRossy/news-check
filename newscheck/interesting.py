"""面白トピック：世界の「珍しくて注目すべきなのに、あまり話題になっていない」記事を、毎日10個選ぶ。

料金のかかるサービスは使わない。Googleニュース（日本語）を「世界初」「新種」などの切り口で検索し、
次の決まりで選ぶ。
- 政治・事件事故・スポーツ・芸能・相場などの大きな話題の語を含む見出しは外す
- 直近24時間に出て、過去の日に載せていないものだけにする
- 同じ話題を報じる媒体が少ないもの（＝あまり話題になっていない）を優先する
- 切り口と媒体が偏らないよう、それぞれ2件までにする
"""
import time

from .feeds import google_news


def _bigrams(s):
    s = "".join(s.split())
    return {s[i:i + 2] for i in range(len(s) - 1)}


def _similar(a, b, th=0.5):
    if not a or not b:
        return False
    return len(a & b) / min(len(a), len(b)) >= th


def pick(cfg, keep=lambda x: True):
    count = cfg.get("count", 10)
    exclude = cfg["exclude_words"]
    per_theme, per_source = cfg.get("per_theme", 2), cfg.get("per_source", 2)
    cands, errors = [], []
    for theme in cfg["themes"]:
        try:
            items = google_news(theme["query"])
        except Exception as e:  # noqa: BLE001
            errors.append(f"「{theme['label']}」（{type(e).__name__}）")
            continue
        for x in items:
            x["why"] = theme["label"]
        cands += items
        time.sleep(1)
    if not cands:
        return [], "取得できず" + ("：" + "、".join(errors) if errors else "")

    for x in cands:
        x["_bg"] = _bigrams(x["title"])
    # 何媒体がその話題を報じているか（似た見出しの数）
    for x in cands:
        x["_cover"] = len({y["source"] for y in cands if _similar(x["_bg"], y["_bg"])})

    ok = [x for x in cands if keep(x) and not any(w in x["title"] for w in exclude) and len(x["title"]) >= 12]
    ok.sort(key=lambda x: (x["_cover"], -(x["published"].timestamp() if x["published"] else 0)))

    out, themes, sources, picked = [], {}, {}, []
    for x in ok:
        if themes.get(x["why"], 0) >= per_theme or sources.get(x["source"], 0) >= per_source:
            continue
        if any(_similar(x["_bg"], p, 0.3) for p in picked):
            continue
        themes[x["why"]] = themes.get(x["why"], 0) + 1
        sources[x["source"]] = sources.get(x["source"], 0) + 1
        picked.append(x["_bg"])
        out.append({k: v for k, v in x.items() if not k.startswith("_")})
        if len(out) >= count:
            break
    return out, None
