import html
import os
import secrets

import pandas as pd
import streamlit as st

from clauseguard import db
from clauseguard.explain import INFO
from clauseguard.model import ClauseModel
from clauseguard.sample import SAMPLE
from clauseguard.text import read_pdf, split_sentences

st.set_page_config(page_title="ClauseGuard", page_icon="⚖️", layout="wide")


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

st.title("ClauseGuard")
st.write("Finds potentially unfair clauses in English Terms of Service with a fine-tuned Legal-BERT model.")
st.caption("A student project, not legal advice. Labels follow EU consumer law. The model misses some clauses and raises false alarms.")


def show(analysis_id):
    clauses = db.load(engine, ws, analysis_id)
    meta = next((h for h in db.history(engine, ws) if h["id"] == analysis_id), None)
    if meta is None:
        return
    counts = db.label_counts(engine, ws, analysis_id)
    a, b, c = st.columns(3)
    a.metric("Sentences checked", meta["sentences"])
    b.metric("Sentences flagged", meta["flagged"])
    c.metric("Clause types found", f"{len(counts)} of {len(INFO)}")
    if not clauses:
        st.success("No potentially unfair clause was detected. This does not guarantee that there is none.")
        return
    pick = st.multiselect("Show only", list(counts), format_func=lambda l: f"{l} ({counts[l]})", key=f"f{analysis_id}")
    for cl in clauses:
        preds = [p for p in cl["predictions"] if not pick or p["label"] in pick]
        if not preds:
            continue
        with st.container(border=True):
            colour = INFO[preds[0]["label"]][0]
            st.markdown(f"<div style='border-left:5px solid {colour};padding-left:12px'>{html.escape(cl['text'])}</div>", unsafe_allow_html=True)
            for p in preds:
                _, what, why = INFO[p["label"]]
                left, right = st.columns([5, 1])
                left.markdown(f"**{p['label']}** · model score {p['probability']:.0%}  \n{what} {why}")
                old = {"correct": 1, "wrong": 0}.get(p["feedback"])
                key = f"fb{p['id']}"
                if key not in st.session_state and old is not None:
                    st.session_state[key] = old
                with right:
                    new = st.feedback("thumbs", key=key)
                if new is not None and new != old:
                    db.set_feedback(engine, ws, p["id"], "correct" if new else "wrong")


tab_new, tab_hist, tab_cmp, tab_about = st.tabs(["Analyse", "History", "Compare", "About"])

with tab_new:
    if st.button("Use the sample contract"):
        st.session_state.text, st.session_state.service = SAMPLE, "CloudNest (sample)"
    with st.form("new"):
        service = st.text_input("Service name", key="service", placeholder="For example: a streaming service")
        text = st.text_area("Paste the Terms of Service", key="text", height=240)
        up = st.file_uploader("Or upload a file", type=["pdf", "txt"])
        go = st.form_submit_button("Analyse", type="primary")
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
                st.session_state.current = db.save(engine, ws, service.strip() or "Untitled", len(sents), model.analyse(sents))
    if "current" in st.session_state:
        show(st.session_state.current)

rows = db.history(engine, ws)
with tab_hist:
    st.write("Only flagged sentences are saved. Bookmark this page's address to return to your history.")
    if rows:
        st.dataframe(pd.DataFrame(rows).rename(columns=dict(service="Service", created_at="Date (UTC)", sentences="Sentences", flagged="Flagged")).drop(columns="id"), hide_index=True)
        sel = st.selectbox("Saved analysis", rows, format_func=lambda r: f"{r['service']} · {r['created_at']:%d %b %Y %H:%M}")
        x, y, _ = st.columns([1, 1, 5])
        if x.button("Open"):
            st.session_state.current = sel["id"]
            st.info("Opened in the Analyse tab.")
        if y.button("Delete"):
            db.delete(engine, ws, sel["id"])
            if st.session_state.get("current") == sel["id"]:
                del st.session_state["current"]
            st.rerun()
    else:
        st.info("No saved analyses yet.")

with tab_cmp:
    if len(rows) < 2:
        st.info("Analyse at least two services to compare them.")
    else:
        fmt = lambda r: f"{r['service']} (#{r['id']})"
        l, r = st.columns(2)
        one, two = l.selectbox("First", rows, format_func=fmt), r.selectbox("Second", rows, index=1, format_func=fmt)
        t = pd.DataFrame({fmt(q): db.label_counts(engine, ws, q["id"]) for q in (one, two)}, index=list(INFO)).fillna(0).astype(int)
        st.dataframe(t)
        st.caption("Number of flagged sentences per type. A longer contract can have more flags without being less fair.")

with tab_about:
    st.markdown("""
**Model.** Legal-BERT small, fine-tuned on the UNFAIR-ToS part of the LexGLUE benchmark (50 contracts), exported to 8-bit ONNX.

**Database.** SQL tables for analyses, clauses, predictions and feedback. Feedback is stored for future retraining; it does not change the model by itself.

**Limits.** English only. One sentence is judged at a time, so context from other paragraphs is lost.
""")
    st.dataframe(pd.DataFrame([(k, v[1], v[2]) for k, v in INFO.items()], columns=["Type", "Meaning", "What to check"]), hide_index=True)
