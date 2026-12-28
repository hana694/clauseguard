"""Look of the app: one highlighter colour per clause type, used everywhere."""
import html

from clauseguard.explain import INFO

INK = "#17181B"


def slug(label: str) -> str:
    return label.lower().replace(" ", "_")


def css() -> str:
    cards = "".join(f'[class*="st-key-card_{slug(l)}_"]{{background:color-mix(in srgb,{v[0]} 26%,white);border:2px solid {v[0]};border-radius:14px;padding:16px 18px}}' for l, v in INFO.items())
    samples = "".join(f'.st-key-sample{i} button{{background:{c}!important;border:2px solid {INK}!important;color:{INK}!important}}' for i, c in enumerate(["#FF9D9D", "#B6E67A", "#9CC8FF", "#FFBD73"]))
    return f"""<style>
.block-container{{padding-top:3.6rem;max-width:1240px}}
.hero{{background:#FFE44D;color:{INK};border-radius:22px;padding:34px 38px 30px;margin-bottom:10px}}
.hero h1{{font-size:clamp(38px,5.4vw,60px);line-height:1;margin:0 0 12px;padding:0;font-weight:800;letter-spacing:-.02em;color:{INK}}}
.hero p{{font-size:19px;line-height:1.45;margin:0 0 20px;max-width:60ch}}
.chips{{display:flex;flex-wrap:wrap;gap:8px}}
.chip{{color:{INK};border:2px solid {INK};border-radius:999px;padding:4px 13px;font-weight:600;font-size:15px}}
.stats{{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:14px;margin:8px 0 6px}}
.stats div{{border-radius:16px;padding:16px 20px;color:{INK};font-size:16px}}
.stats b{{display:block;font-size:44px;line-height:1.05;font-weight:800}}
.doc{{background:#fff;border:2px solid {INK};border-radius:14px;padding:22px 24px;max-height:760px;overflow-y:auto}}
.doc p{{margin:0 0 9px;font-size:16px;line-height:1.6}}
mark{{color:{INK};padding:2px 5px;border-radius:4px;box-decoration-break:clone;-webkit-box-decoration-break:clone}}
.tag{{display:inline-block;color:{INK};border-radius:6px;padding:3px 10px;font-weight:700;font-size:17px}}
.quote{{font-style:italic;margin:10px 0 6px}} .why{{margin:0}}
.cmp{{display:grid;grid-template-columns:minmax(120px,190px) 1fr;gap:6px 16px;align-items:center;margin:12px 0}}
.cmp span{{display:flex;align-items:center;gap:8px;margin:4px 0}} .cmp i{{display:block;height:20px;border-radius:5px;border:2px solid {INK}}}
.stTabs [data-baseweb="tab"] p{{font-size:17px;font-weight:600}}
.stButton button,.stFormSubmitButton button{{border-radius:10px;font-weight:600}}
{cards}{samples}
</style>"""


def hero() -> str:
    chips = "".join(f'<span class="chip" style="background:{v[0]}">{l}</span>' for l, v in INFO.items())
    return f'<div class="hero"><h1>ClauseGuard</h1><p>Paste a contract and see the clauses that may be unfair to you, highlighted and explained in plain English.</p><div class="chips">{chips}</div></div>'


def stats(sentences: int, flagged: int, types: int) -> str:
    return (f'<div class="stats"><div style="background:#8BE3DC"><b>{sentences}</b>sentences checked</div><div style="background:#FF9D9D"><b>{flagged}</b>sentences flagged</div>'
            f'<div style="background:#C9B3FF"><b>{types} of {len(INFO)}</b>clause types found</div></div>')


def document(sentences: list[str], by_position: dict[int, str]) -> str:
    """The whole contract, with each flagged sentence marked in the colour of its main type."""
    rows = "".join(f'<p><mark style="background:{INFO[by_position[i]][0]}" title="{by_position[i]}">{html.escape(s)}</mark></p>' if i in by_position else f"<p>{html.escape(s)}</p>" for i, s in enumerate(sentences))
    return f'<div class="doc">{rows}</div>'


def comparison(a: dict[str, int], b: dict[str, int], name_a: str, name_b: str) -> str:
    top = max([1, *a.values(), *b.values()])
    bar = lambda n, colour: f'<span><i style="width:{n / top * 75:.0f}%;min-width:{6 if n else 0}px;background:{colour}{"" if n else ";border:0"}"></i>{n}</span>'
    key = f'<p><b>Coloured bar:</b> {html.escape(name_a)} &nbsp; <b>White bar:</b> {html.escape(name_b)}</p>'
    return key + "".join(f'<div class="cmp"><b>{l}</b><div>{bar(a.get(l, 0), v[0])}{bar(b.get(l, 0), "#FFFFFF")}</div></div>' for l, v in INFO.items())
