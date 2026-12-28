import html
import secrets
from pathlib import Path

import pandas as pd
import streamlit as st

from clauseguard import db, style
from clauseguard.explain import INFO
from clauseguard.model import ClauseModel
from clauseguard.sample import SAMPLE
from clauseguard.text import read_pdf, split_sentences

st.set_page_config(page_title="ClauseGuard", page_icon="⚖️", layout="wide")

DEMO = Path(__file__).parent / "demo_files"
SAMPLES = {"Many unfair clauses": ("StreamBox (sample)", "1_StreamBox_many_unfair_clauses.txt"), "Mostly fair": ("GreenNotes (sample)", "2_GreenNotes_mostly_fair.txt"),
           "Mixed contract": ("RideNow (sample)", "3_RideNow_mixed_contract.txt"), "Difficult cases": ("PhotoShare (sample)", "4_PhotoShare_difficult_cases.txt")}


@st.cache_resource(show_spinner="Loading the model...")
def get_model():
    return ClauseModel()


@st.cache_resource
def get_engine():
    try:
        url = st.secrets.get("DATABASE_URL")
    except Exception:  # no secrets file: use the environment or local SQLite
        url = None
    return db.make_engine(url)


model, engine = get_model(), get_engine()
if "w" not in st.query_params:  # a private, random workspace per visitor, kept in the page address
    st.query_params["w"] = secrets.token_hex(8)
ws = st.query_params["w"][:32]

st.html(style.css())
st.html(style.hero())


def run(service, sentences):
    aid = db.save(engine, ws, service.strip() or "Untitled", len(sentences), model.analyse(sentences))
    st.session_state.current = aid
    # The full text stays in this browser session only; the database keeps flagged sentences.
    st.session_state.setdefault("texts", {})[aid] = sentences


def card(clause, pred):
    label = pred["label"]
    colour, what, why = INFO[label]
    with st.container(key=f"card_{style.slug(label)}_{pred['id']}"):
        st.html(f'<span class="tag" style="background:{colour}">{label}</span> &nbsp;score {pred["probability"]:.0%}<p class="quote">"{html.escape(clause["text"])}"</p><p class="why"><b>{what}</b> {why}</p>')
        old = {"correct": 1, "wrong": 0}.get(pred["feedback"])
        key = f"fb{pred['id']}"
        if key not in st.session_state and old is not None:
            st.session_state[key] = old
        new = st.feedback("thumbs", key=key)
        if new is not None and new != old:
            db.set_feedback(engine, ws, pred["id"], "correct" if new else "wrong")


def show(analysis_id):
    clauses = db.load(engine, ws, analysis_id)
    meta = next((h for h in db.history(engine, ws) if h["id"] == analysis_id), None)
    if meta is None:
        return
    counts = db.label_counts(engine, ws, analysis_id)
    st.subheader(f"Results for {meta['service']}")
    st.html(style.stats(meta["sentences"], meta["flagged"], len(counts)))
    if not clauses:
        st.success("No potentially unfair clause was detected. This does not guarantee that the contract is fair.")
    pick = st.pills("Show only", list(counts), format_func=lambda l: f"{l} ({counts[l]})", selection_mode="multi", key=f"f{analysis_id}") if counts else []
    shown = [(c, [p for p in c["predictions"] if not pick or p["label"] in pick]) for c in clauses]
    shown = [(c, ps) for c, ps in shown if ps]
    text = st.session_state.get("texts", {}).get(analysis_id)
    if text:
        left, right = st.columns([1.15, 1], gap="large")
        with left:
            st.markdown("#### The contract")
            st.html(style.document(text, {c["position"]: ps[0]["label"] for c, ps in shown}))
    else:
        right = st.container()
    if shown:
        with right:
            st.markdown("#### What was flagged")
            for c, ps in shown:
                for p in ps:
                    card(c, p)


tab_new, tab_hist, tab_cmp, tab_about = st.tabs(["🔍 Check a contract", "🕘 History", "📊 Compare", "💡 How it works"])

with tab_new:
    st.markdown("**Try a sample contract**")
    for i, (col, (title, (name, file))) in enumerate(zip(st.columns(len(SAMPLES)), SAMPLES.items())):
        if col.button(title, width="stretch", key=f"sample{i}"):
            path = DEMO / file
            st.session_state.service, st.session_state.text = name, path.read_text(encoding="utf-8") if path.exists() else SAMPLE
            run(name, split_sentences(st.session_state.text))
    with st.expander("Or use your own contract", expanded="current" not in st.session_state):
        with st.form("new"):
            service = st.text_input("Service name", key="service", placeholder="For example: a streaming service")
            text = st.text_area("Paste the Terms of Service, in English", key="text", height=200)
            up = st.file_uploader("Or upload a file", type=["pdf", "txt"])
            go = st.form_submit_button("Check this contract", type="primary")
    if go:
        try:
            raw = text if up is None else (read_pdf(up.getvalue()) if up.name.lower().endswith(".pdf") else up.getvalue().decode("utf-8", "replace"))
        except Exception:
            raw = ""
            st.error("This PDF could not be read. Paste the text instead.")
        sents = split_sentences(raw)
        if not sents:
            st.warning("No full sentences found. Paste the contract text, or use a PDF that is not a scan.")
        else:
            with st.spinner(f"Checking {len(sents)} sentences..."):
                from_sample = service in [name for name, _ in SAMPLES.values()]
                run(Path(up.name).stem if up is not None and (from_sample or not service.strip()) else service, sents)
    if "current" in st.session_state:
        show(st.session_state.current)
    st.caption("A student project, not legal advice. Labels follow EU consumer law. The model misses some clauses and raises false alarms.")

rows = db.history(engine, ws)
with tab_hist:
    st.write("Only flagged sentences are saved. Bookmark this page's address to return to your history. A restart of the server can clear it.")
    if rows:
        st.dataframe(pd.DataFrame(rows).rename(columns=dict(service="Service", created_at="Date (UTC)", sentences="Sentences", flagged="Flagged")).drop(columns="id"), hide_index=True)
        sel = st.selectbox("Saved analysis", rows, format_func=lambda r: f"{r['service']} · {r['created_at']:%d %b %Y %H:%M}")
        x, y, _ = st.columns([1, 1, 5])
        if x.button("Open", type="primary"):
            st.session_state.current = sel["id"]
            st.toast("Opened in the first tab.")
            st.rerun()
        if y.button("Delete"):
            db.delete(engine, ws, sel["id"])
            if st.session_state.get("current") == sel["id"]:
                del st.session_state["current"]
            st.rerun()
    else:
        st.info("No saved analyses yet.")

with tab_cmp:
    if len(rows) < 2:
        st.info("Check at least two contracts to compare them.")
    else:
        fmt = lambda r: f"{r['service']} (#{r['id']})"
        l, r = st.columns(2)
        one, two = l.selectbox("First", rows, index=1, format_func=fmt), r.selectbox("Second", rows, index=0, format_func=fmt)
        st.html(style.comparison(db.label_counts(engine, ws, one["id"]), db.label_counts(engine, ws, two["id"]), fmt(one), fmt(two)))
        st.caption("Number of flagged sentences per type. A longer contract can have more flags without being less fair.")

with tab_about:
    st.markdown("""
**Model.** Legal-BERT small, fine-tuned on the UNFAIR-ToS part of the LexGLUE benchmark (50 contracts), exported to 8-bit ONNX.

**Database.** SQL tables for analyses, clauses, predictions and feedback. Feedback is stored for future retraining; it does not change the model by itself.

**Limits.** English only. One sentence is judged at a time, so context from other paragraphs is lost.
""")
    for l, (colour, what, why) in INFO.items():
        st.html(f'<span class="tag" style="background:{colour}">{l}</span> &nbsp;{what} {why}')
