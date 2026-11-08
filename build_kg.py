"""
LinguaGraph - build the RDF knowledge graph (Iteration 1)
Reads Glottolog + WALS CLDF CSVs from ./Dataset, keeps 3 families,
writes RDF/Turtle to ./RDF_Knowledge_Graph/linguagraph_data.ttl
Run:  pip install pandas rdflib   then   python build_kg.py
"""
import os, re, urllib.request
import pandas as pd
from rdflib import Graph, Namespace, Literal, URIRef
from rdflib.namespace import RDF, RDFS, XSD

# ------------------------------------------------------------------ settings
FAMILIES = {"ural1272": "Uralic", "turk1311": "Turkic",
            "atha1245": "Athabaskan-Eyak-Tlingit"}
WALS_FEATURES = ["83A", "82A", "87A", "85A", "26A", "51A"]
HERE = os.path.dirname(os.path.abspath(__file__))   # folders are created next to this script
DATA_DIR = os.path.join(HERE, "Dataset")
OUT_DIR  = os.path.join(HERE, "RDF_Knowledge_Graph")
BASE = "https://raw.githubusercontent.com/"
FILES = {  # local name -> source URL
 "glottolog_languages.csv": BASE + "glottolog/glottolog-cldf/master/cldf/languages.csv",
 "glottolog_values.csv":    BASE + "glottolog/glottolog-cldf/master/cldf/values.csv",
 "wals_languages.csv":      BASE + "cldf-datasets/wals/master/cldf/languages.csv",
 "wals_values.csv":         BASE + "cldf-datasets/wals/master/cldf/values.csv",
 "wals_codes.csv":          BASE + "cldf-datasets/wals/master/cldf/codes.csv",
 "wals_parameters.csv":     BASE + "cldf-datasets/wals/master/cldf/parameters.csv",
}
LG = Namespace("http://linguagraph.example.org/ontology#")   # T-Box vocabulary
D  = Namespace("http://linguagraph.example.org/data/")       # A-Box instances
log = []
def note(msg): print(msg); log.append(msg)

# ------------------------------------------------------------------ 1. load
os.makedirs(DATA_DIR, exist_ok=True); os.makedirs(OUT_DIR, exist_ok=True)
for name, url in FILES.items():
    p = os.path.join(DATA_DIR, name)
    if not os.path.exists(p):
        note(f"downloading {name}"); urllib.request.urlretrieve(url, p)
gl  = pd.read_csv(f"{DATA_DIR}/glottolog_languages.csv")
glv = pd.read_csv(f"{DATA_DIR}/glottolog_values.csv")
wl  = pd.read_csv(f"{DATA_DIR}/wals_languages.csv")
wv  = pd.read_csv(f"{DATA_DIR}/wals_values.csv")
wc  = pd.read_csv(f"{DATA_DIR}/wals_codes.csv")
wp  = pd.read_csv(f"{DATA_DIR}/wals_parameters.csv")
note(f"loaded Glottolog: {len(gl)} languoids; WALS: {len(wl)} languages, {len(wv)} values")

# ------------------------------------------------------------------ 2. clean / select
def param(name):  # Glottolog long table -> {languoid id: value}
    return glv[glv.Parameter_ID == name].set_index("Language_ID").Value.to_dict()
path, aes, cat = param("classification"), param("aes"), param("category")
# 'classification' = slash-separated ancestors, top family first, parent LAST.
# Top-level families have no classification entry.
keep = [i for i in gl.ID if i in FAMILIES or str(path.get(i, "")).split("/")[0] in FAMILIES]
sub = gl[gl.ID.isin(keep)].copy()
note(f"selected 3 families: {len(sub)} languoids ({sub.Level.value_counts().to_dict()})")
bk = sub[sub.ID.map(cat).eq("Bookkeeping")]
if len(bk): sub = sub[~sub.ID.isin(bk.ID)]; note(f"dropped {len(bk)} Bookkeeping entries")
sub["parent"] = sub.ID.map(lambda i: path[i].split("/")[-1] if i in path else None)
ids = set(sub.ID)
orphan = sub[sub.parent.notna() & ~sub.parent.isin(ids)]
assert orphan.empty, "parent missing from subset"
sub["status"] = sub.ID.map(lambda i: int(aes[i]) if i in aes and str(aes[i]).isdigit() else None)
note(f"languages without endangerment status: "
     f"{int(((sub.Level=='language') & sub.status.isna()).sum())} of {int((sub.Level=='language').sum())}")
note(f"Pseudo_Family nodes kept as SubGroup: {int(sub.ID.map(cat).eq('Pseudo_Family').sum())}")

extra = int(((sub.Level != 'language') & sub.status.notna()).sum())
note(f"endangerment status given to dialect/family nodes in Glottolog, excluded (status modelled for languages only): {extra}")
STATUS = {1:"NotEndangered",2:"Threatened",3:"Shifting",4:"Moribund",5:"NearlyExtinct",6:"Extinct"}
STATUS_LABEL = {1:"not endangered",2:"threatened",3:"shifting",4:"moribund",5:"nearly extinct",6:"extinct"}

# ------------------------------------------------------------------ 3. build RDF
g = Graph(); g.bind("lg", LG); g.bind("lgd", D); g.bind("rdfs", RDFS)
def uri(kind, key): return D[f"{kind}/{re.sub(r'[^A-Za-z0-9_.-]+', '_', str(key))}"]
SRC_G, SRC_W = uri("source", "glottolog"), uri("source", "wals")
for s, lab, url in [(SRC_G, "Glottolog (CC BY 4.0)", "https://glottolog.org"),
                    (SRC_W, "WALS Online (CC BY 4.0)", "https://wals.info")]:
    g.add((s, RDF.type, LG.DataSource)); g.add((s, RDFS.label, Literal(lab))); g.add((s, RDFS.seeAlso, URIRef(url)))

for k, v in STATUS.items():   # status individuals (A-Box, small controlled vocabulary)
    s = uri("status", v)
    g.add((s, RDF.type, LG.EndangermentStatus)); g.add((s, RDFS.label, Literal(STATUS_LABEL[k])))
    g.add((s, LG.severityLevel, Literal(k, datatype=XSD.integer)))

macro_seen, country_seen = set(), set()
for r in sub.itertuples():
    s = uri("languoid", r.ID)
    if pd.isna(r.parent):            cls = LG.Family       # top-level family
    elif r.Level == "family":       cls = LG.SubGroup     # intermediate node
    elif r.Level == "language":     cls = LG.Language
    else:                           cls = LG.Dialect
    g.add((s, RDF.type, cls)); g.add((s, RDFS.label, Literal(r.Name)))
    g.add((s, LG.glottocode, Literal(r.Glottocode)))
    g.add((s, RDFS.seeAlso, URIRef(f"https://glottolog.org/resource/languoid/id/{r.ID}")))
    g.add((s, LG.derivedFrom, SRC_G))
    if pd.notna(r.parent): g.add((s, LG.hasParent, uri("languoid", r.parent)))   # ONLY the direct parent is stored
    if pd.notna(r.ISO639P3code): g.add((s, LG.iso639Code, Literal(r.ISO639P3code)))
    if pd.notna(r.Latitude) and pd.notna(r.Longitude):
        g.add((s, LG.latitude, Literal(round(float(r.Latitude), 4), datatype=XSD.decimal)))
        g.add((s, LG.longitude, Literal(round(float(r.Longitude), 4), datatype=XSD.decimal)))
    if pd.notna(r.Macroarea):
        m = uri("macroarea", r.Macroarea); g.add((s, LG.inMacroarea, m)); macro_seen.add((m, r.Macroarea))
    if pd.notna(r.Countries):
        for c in str(r.Countries).split(";"):
            cu = uri("country", c); g.add((s, LG.spokenIn, cu)); country_seen.add((cu, c))
    if r.status in STATUS and r.Level == 'language': g.add((s, LG.hasStatus, uri("status", STATUS[r.status])))
for m, lab in macro_seen: g.add((m, RDF.type, LG.Macroarea)); g.add((m, RDFS.label, Literal(lab)))
for c, lab in country_seen: g.add((c, RDF.type, LG.Country)); g.add((c, LG.countryCode, Literal(lab)))
n_glot = len(g); note(f"Glottolog part: {n_glot} triples")

# ------------------------------------------------------------------ 4. WALS join (via Glottocode)
wl2 = wl[wl.Glottocode.isin(sub.ID)][["ID", "Glottocode"]]
note(f"WALS languages matched to the subset by Glottocode: {len(wl2)}")
fmap = wl2.set_index("ID").Glottocode.to_dict()
vals = wv[wv.Language_ID.isin(fmap) & wv.Parameter_ID.isin(WALS_FEATURES)]
pname = wp.set_index("ID").Name.to_dict(); cname = wc.set_index("ID").Name.to_dict()
for f in WALS_FEATURES:
    fu = uri("feature", f)
    g.add((fu, RDF.type, LG.TypologicalFeature)); g.add((fu, RDFS.label, Literal(f"{f} {pname[f]}")))
    g.add((fu, LG.derivedFrom, SRC_W))
for r in vals.itertuples():
    lang = uri("languoid", fmap[r.Language_ID]); vu = uri("featurevalue", r.Code_ID)
    if (vu, RDF.type, LG.FeatureValue) not in g:
        g.add((vu, RDF.type, LG.FeatureValue)); g.add((vu, RDFS.label, Literal(cname.get(r.Code_ID, r.Code_ID))))
        g.add((vu, LG.valueOfFeature, uri("feature", r.Parameter_ID)))
    g.add((lang, LG.hasFeatureValue, vu))
    g.add((lang, LG.derivedFrom, SRC_W))
note(f"WALS part: {len(g)-n_glot} triples from {len(vals)} feature values")

# ------------------------------------------------------------------ 5. save + summary
g.serialize(f"{OUT_DIR}/linguagraph_data.ttl", format="turtle")
note(f"TOTAL triples: {len(g)}")
open(f"{OUT_DIR}/cleaning_log.txt", "w").write("\n".join(log))
