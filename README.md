# After the Headlines: Multilingual HPO & Phenopacket Standardizer

Built for **Blind Spot Hackathon 2026** (Kickoff theme: *After the headlines*).

## Why I Built This
Every few months, a new gene therapy or N-of-1 treatment makes the news for a day or two, and then everyone moves on.

While around 300 million people live with rare diseases worldwide, each ultra-rare mutation only affects a handful of patients (sometimes 1 to 50 people across different countries). To find a diagnosis or get into clinical trials, doctors need to upload standardized patient profiles into global registries like Matchmaker Exchange or PhenomeCentral using **Human Phenotype Ontology (HPO)** codes and **GA4GH Phenopackets v2**.

The problem is that almost all phenotyping tools only work in English. If a patient lives in a regional clinic outside the English-speaking world, their records stay locked in local PDFs because:
1. Doctors cannot paste raw medical notes with patient names, birthdates, and addresses into public translators due to privacy laws (GDPR, HIPAA, local regulations).
2. Simple keyword tools fail on negations. Phrases like "microcephaly is absent" or "микроцефалия не выявлена" get recorded as present symptoms, which ruins genetic matching.

## Checking Existing Tools (Proof of Neglectedness)
Before writing code, I checked what already exists:
* **Doc2Hpo** (Columbia University) only accepts English text.
  ![Doc2Hpo English Only](doc2hpo_english_only.jpg)
* **ClinPhen** has not been updated since 2019 and only supports English via command line.
  ![ClinPhen Abandoned](clinphen_abandoned.jpg)
* **PhenoSeq** does not handle negations (`excluded: true`) or hide personal info locally.
  ![PhenoSeq Limitations](phenoseq_limitations.jpg)
* **GitHub search** (`multilingual HPO phenopacket`) returned 0 tools combining local anonymization, multilingual translation, negation detection, and Phenopacket v2 export.
  ![GitHub Zero Results](github_0_results.jpg)

## What the App Does
* **Local Privacy Filter (`privacy_nlp.py`):** Strips patient names, birthdates, phone numbers, and addresses locally before anything gets translated.
* **Negation & Clause Parser:** Splits clinical notes (tested on Russian, Chinese, Spanish, and English) and catches negation words (`не выявлена`, `无`, `sin`, `absent`) to set `excluded: true` or `false`.
* **HPO 2026 Graph (`hpo_engine.py`):** Loads **19,999 HPO terms** and **45,510 synonyms** from the `2026-12-09` HPO release into a `networkx` directed graph to suggest more specific sub-terms.
* **Gene Ranking:** Matches present HPO codes against **10,636 HPO-gene links** (`genes_to_phenotype.txt`) to list top candidate genes.
* **GA4GH Phenopacket v2 Export (`app.py`):** Generates a downloadable JSON file ready for rare disease registries.

![Demo Output](demo_multilingual.png)

## Honest Limitations
* **String matching vs. medical meaning:** Using fuzzy string matching (`rapidfuzz`) keeps the app fast on a normal laptop without a GPU, but it can sometimes pick an anatomically close term. For example, Chinese "刻板手部动作" translates to "Stereotypical hand movements" and matches "Stereotypic movements of face and head" (75.8%). Using biomedical embeddings like SapBERT would fix this.
* **Regex privacy limits:** Pattern matching catches standard names, dates, and addresses, but messy hospital headers still need a quick human check.
* **Not a medical device:** This is a data standardization prototype for research workflows, not a diagnostic tool.

## How to Run Locally
1. Download `hp-base.json` and `genes_to_phenotype.txt` from the official HPO release and put them inside a `data/` folder.
2. Install packages:
```bash
pip install -r requirements.txt
```
3. Run the app:
```bash
streamlit run app.py
```
