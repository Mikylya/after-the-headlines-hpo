import json
import os
from datetime import datetime, timezone
import streamlit as st
from hpo_engine import HPOEngine
from privacy_nlp import read_pdf, hide_pii, parse_clauses, to_eng

st.set_page_config(page_title="After the Headlines - HPO Standardizer", layout="wide")

st.title("After the Headlines: Multilingual HPO & Phenopacket Standardizer")
st.write("Blind Spot Hackathon 2026 | Local privacy protection + HPO 2026 graph + GA4GH Phenopackets v2")

@st.cache_resource
def init_engine():
    return HPOEngine("data/hp-base.json", "data/genes_to_phenotype.txt")

try:
    with st.spinner("Loading HPO 2026 ontology graph & gene associations..."):
        eng = init_engine()
except Exception as e:
    st.error(f"Error loading ontology files: {e}")
    st.stop()

m1, m2, m3, m4 = st.columns(4)
m1.metric("HPO Terms Loaded", f"{len(eng.terms):,}")
m2.metric("Synonyms Indexed", f"{len(eng.phrases):,}")
m3.metric("HPO-Gene Links", f"{len(eng.genes):,}")
m4.metric("Privacy Mode", "100% Local PII Filter")

st.divider()

left, right = st.columns(2)

with left:
    st.subheader("1. Clinical Note Input")
    mode = st.radio("Source:", ["Text", "PDF"], horizontal=True)
    raw = ""

    if mode == "Text":
        raw = st.text_area(
            "Paste clinical notes (Russian, Chinese, Spanish, English, etc.):",
            height=220,
            placeholder="Пациент Иванов Артем Сергеевич, дата рождения 14.05.2022, адрес: г. Пенза, ул. Московская, д. 12. Жалобы на частые фебрильные судороги, выраженную задержку речевого развития и мышечную гипотонию. При осмотре микроцефалия не выявлена, пороков сердца нет."
        )
    else:
        f = st.file_uploader("Upload PDF", type=["pdf"])
        if f:
            raw = read_pdf(f)
            st.text_area("Extracted text:", raw, height=180)

    cid = st.text_input("Case ID:", value="CASE-2026-001")
    sex = st.selectbox("Sex:", ["UNKNOWN_SEX", "FEMALE", "MALE", "OTHER_SEX"])
    thr = st.slider("Match threshold (%):", 60, 95, 75)
    go = st.button("Convert to Phenopacket", type="primary")

if go and raw.strip():
    safe_txt, hidden_cnt = hide_pii(raw)
    clauses = parse_clauses(safe_txt)

    found = []
    used = set()

    with st.spinner("Translating and matching HPO terms..."):
        for item in clauses:
            en = to_eng(item["clean"])
            m = eng.find_term(en, thr=thr)
            if m:
                key = (m["hp_id"], item["excluded"])
                if key not in used:
                    used.add(key)
                    found.append({
                        "orig": item["orig"],
                        "en": en,
                        "hp_id": m["hp_id"],
                        "label": m["label"],
                        "excluded": item["excluded"],
                        "score": m["score"],
                        "kids": m["kids"]
                    })

    active = [x["hp_id"] for x in found if not x["excluded"]]
    top_genes = eng.get_genes(active, top_n=5)

    features = []
    for x in found:
        features.append({
            "type": {"id": x["hp_id"], "label": x["label"]},
            "excluded": x["excluded"]
        })

    packet = {
        "id": cid,
        "subject": {"id": "ANON-" + cid, "sex": sex},
        "phenotypicFeatures": features,
        "metaData": {
            "created": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "createdBy": "After-the-Headlines-HPO-Mapper (BlindSpot 2026)",
            "resources": [
                {
                    "id": "hp",
                    "name": "human phenotype ontology",
                    "url": "http://obolibrary.org",
                    "version": "2026-12-09",
                    "namespacePrefix": "HP",
                    "iriPrefix": "http://obolibrary.org_"
                }
            ],
            "phenopacketSchemaVersion": "2.0.0"
        }
    }

    with right:
        st.subheader("2. Standardized Output")
        st.success(f"Hidden {hidden_cnt} personal data item(s) locally.")
        with st.expander("Check anonymized text", expanded=True):
            st.write(safe_txt)

        if found:
            st.markdown("### Matched HPO Terms")
            for x in found:
                tag = "ABSENT (excluded)" if x["excluded"] else "PRESENT"
                st.markdown(f"**{x['hp_id']} — {x['label']}** (`{tag}`, {x['score']}%)")
                st.caption(f"«{x['orig']}» -> «{x['en']}»")
                if x["kids"]:
                    k_txt = ", ".join([f"{k['id']} ({k['label']})" for k in x["kids"]])
                    st.caption(f"Sub-terms in graph: {k_txt}")

            if top_genes:
                st.markdown("### Candidate Genes")
                for g in top_genes:
                    st.write(f"- **{g['gene']}** ({g['count']} matched symptoms)")

            st.markdown("### 3. GA4GH Phenopacket JSON")
            out_json = json.dumps(packet, indent=2, ensure_ascii=False)
            st.download_button(
                label="Download JSON",
                data=out_json,
                file_name=f"{cid}.json",
                mime="application/json"
            )
            st.code(out_json, language="json")
        else:
            st.warning("Nothing matched. Try lowering the threshold.")
