"""面白トピック：世界のニュース見出しから、Claude が10個を選ぶ。

ANTHROPIC_API_KEY が無いときは何もしない（空の一覧を返す）。
"""
import json
import os

from .feeds import parse_rss, get

MODEL = "claude-opus-5-5"

SYSTEM = """あなたは、日本の読者のために毎朝「面白トピック」を選ぶ編集者です。
世界で起きていることのうち、珍しくて注目すべきなのに、あまり話題になっていないものを選びます。
選び方はあなたの感覚に任されています。あなた自身が面白いと思えるものを、自由に選んでください。
大きく報道されている政治・戦争・株価・大事故の続報や、有名人のゴシップは避けてください。
分野（科学、自然、文化、技術、各地の暮らし、歴史の発見など）が偏らないようにしてください。"""


def _candidates(feeds, limit=300):
    seen, out = set(), []
    for url in feeds:
        try:
            items = parse_rss(get(url))
        except Exception as e:  # noqa: BLE001
            print(f"  面白トピック候補の取得に失敗: {url} ({e})")
            continue
        for x in items[:60]:
            key = x["title"].lower()[:80]
            if key in seen:
                continue
            seen.add(key)
            if not x["source"]:
                from urllib.parse import urlparse
                x["source"] = urlparse(x["url"]).netloc.replace("www.", "")
            out.append(x)
    return out[:limit]


def pick(cfg):
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("  ANTHROPIC_API_KEY が未設定のため、面白トピックは省略")
        return [], "ANTHROPIC_API_KEY 未設定"
    cands = _candidates(cfg["feeds"])
    if not cands:
        return [], "候補の見出しを取得できず"
    count = cfg.get("count", 10)
    lines = "\n".join(f"{i}. {c['title']}（{c['source']}）" for i, c in enumerate(cands))
    prompt = (
        f"以下は今朝集めた世界のニュース見出し {len(cands)} 件です。\n"
        f"この中から面白トピックを {count} 個選び、番号と、日本語の短い見出し（40字以内）、"
        "なぜ面白いかの一言（30字以内）を返してください。見出しは元の記事の内容を変えずに訳してください。\n\n"
        + lines
    )
    schema = {
        "type": "object",
        "properties": {
            "picks": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "index": {"type": "integer"},
                        "title_ja": {"type": "string"},
                        "why": {"type": "string"},
                    },
                    "required": ["index", "title_ja", "why"],
                    "additionalProperties": False,
                },
            }
        },
        "required": ["picks"],
        "additionalProperties": False,
    }

    import anthropic

    client = anthropic.Anthropic()
    try:
        resp = client.beta.messages.create(
            model=MODEL,
            max_tokens=16000,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            system=SYSTEM,
            output_config={"effort": "medium", "format": {"type": "json_schema", "schema": schema}},
            messages=[{"role": "user", "content": prompt}],
        )
    except anthropic.APIStatusError as e:
        print(f"  Claude API エラー: {e.status_code} {e.message}")
        return [], f"Claude API エラー（{e.status_code}）"
    except anthropic.APIConnectionError as e:
        print(f"  Claude API に接続できず: {e}")
        return [], "Claude API に接続できず"
    if resp.stop_reason == "refusal":
        return [], "Claude が選定を断った"
    text = next((b.text for b in resp.content if b.type == "text"), "")
    try:
        picks = json.loads(text)["picks"]
    except (ValueError, KeyError):
        return [], "Claude の返答を読み取れず"
    out, used = [], set()
    for p in picks:
        i = p.get("index")
        if not isinstance(i, int) or not 0 <= i < len(cands) or i in used:
            continue
        used.add(i)
        c = cands[i]
        out.append({
            "title": p["title_ja"].strip() or c["title"],
            "original_title": c["title"],
            "why": p.get("why", "").strip(),
            "source": c["source"],
            "url": c["url"],
            "published": c["published"],
        })
    return out[:count], None
