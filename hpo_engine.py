import json
import pandas as pd
import networkx as nx
from rapidfuzz import process, fuzz

class HPOEngine:
    def __init__(self, hp_path="data/hp-base.json", genes_path="data/genes_to_phenotype.txt"):
        self.g = nx.DiGraph()
        self.terms = {}
        self.phrases = []
        self.p2id = {}
        self.genes = {}
        self.load_hpo(hp_path)
        self.load_genes(genes_path)

    def load_hpo(self, path):
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)
        gdata = raw["graphs"][0]

        for node in gdata.get("nodes", []):
            nid = node.get("id", "")
            if "/HP_" not in nid:
                continue
            hp_id = "HP:" + nid.split("/HP_")[-1]
            lbl = node.get("lbl", "")
            meta = node.get("meta", {})
            if not lbl or meta.get("deprecated", False):
                continue

            syns = []
            for s in meta.get("synonyms", []):
                if s.get("val"):
                    syns.append(s["val"])

            self.terms[hp_id] = {"label": lbl, "synonyms": syns}
            self.g.add_node(hp_id, label=lbl)

            for p in [lbl] + syns:
                clean = p.lower().strip()
                if clean and clean not in self.p2id:
                    self.p2id[clean] = hp_id
                    self.phrases.append(clean)

        for edge in gdata.get("edges", []):
            if edge.get("pred") == "is_a":
                sub = edge.get("sub", "")
                obj = edge.get("obj", "")
                if "/HP_" in sub and "/HP_" in obj:
                    cid = "HP:" + sub.split("/HP_")[-1]
                    pid = "HP:" + obj.split("/HP_")[-1]
                    if cid in self.g and pid in self.g:
                        self.g.add_edge(pid, cid)

    def load_genes(self, path):
        df = pd.read_csv(path, sep="\t")
        for hid, sym in zip(df["hpo_id"], df["gene_symbol"]):
            hp_id = str(hid).strip()
            gene = str(sym).strip()
            if hp_id not in self.genes:
                self.genes[hp_id] = set()
            self.genes[hp_id].add(gene)


    def find_term(self, q, thr=75):
        q = q.lower().strip()
        if not q:
            return None
        res = process.extractOne(q, self.phrases, scorer=fuzz.token_sort_ratio)
        if not res or res[1] < thr:
            return None

        best_p = res[0]
        score = res[1]
        hp_id = self.p2id[best_p]
        kids = []
        for c in list(self.g.successors(hp_id))[:5]:
            kids.append({"id": c, "label": self.terms[c]["label"]})

        return {
            "hp_id": hp_id,
            "label": self.terms[hp_id]["label"],
            "syn": best_p,
            "score": round(score, 1),
            "kids": kids
        }

    def get_genes(self, hp_ids, top_n=5):
        cnt = {}
        for hid in hp_ids:
            for gene in self.genes.get(hid, []):
                cnt[gene] = cnt.get(gene, 0) + 1
        ans = sorted(cnt.items(), key=lambda x: (-x[1], x[0]))
        out = []
        for g, c in ans[:top_n]:
            out.append({"gene": g, "count": c})
        return out
