# LinguaGraph

A knowledge-grounded question-answering system about language families and endangered
languages (AI-3001 Knowledge Representation and Reasoning, Iterations 1 and 2).

It covers three families from Glottolog and WALS: Uralic, Turkic and Athabaskan-Eyak-Tlingit
(649 entries, 6,864 data triples). A user asks a question in English; the system retrieves
facts and reasoning paths from the knowledge graph, and an LLM answers from that evidence only.
If the graph has no evidence, the system replies "Not enough information in the graph."

```
question -> find names -> multi-hop reasoner  or  LLM-generated SPARQL query
         -> evidence (stored + inferred facts) -> LLM -> answer + evidence
```

## Repository contents

| Folder or file | Contents |
|---|---|
| `Dataset/` | Original Glottolog and WALS CLDF files |
| `build_kg.py` | Cleans the data and builds the RDF graph |
| `Ontology/` | Ontology (Turtle, OWL/RDF-XML, OWL/XML) made in Protégé |
| `RDF_Knowledge_Graph/` | RDF data, cleaning log and the multi-hop reasoner (`reasoner.py`) |
| `SPARQL_Queries/` | Iteration 1 SPARQL queries (one per competency question) |
| `Results/` | Query outputs, test and evaluation results |
| `Visualization/` | GraphDB screenshots |
| `app/` | Iteration 2 application code |
| `Report.docx` | Iteration 1 report (the final report covering both iterations is submitted as a PDF) |

### Application code (`app/`)

| File | Job |
|---|---|
| `check_setup.py` | Checks that GraphDB and the LLM key work |
| `graph.py` | Finds names in a question; fetches facts marked stored or inferred |
| `llm.py` | Sends requests to the LLM (alone, or with graph facts) |
| `retrieval.py` | Chooses the reasoner or a generated query and collects the evidence |
| `app.py` | Streamlit screen |
| `test_app.py` | Tests the app on new and unanswerable questions |
| `evaluate_reasoner.py` | Accuracy of the reasoner against GraphDB inference |
| `evaluate_llm.py` | LLM alone vs. LLM + graph on 10 competency questions |
| `explain.py` | Three explained answers (stored, inferred, generated) |

## Prerequisites

- Python 3.13 (3.10 or newer should work)
- GraphDB (Desktop or Free edition), running on `http://localhost:7200`
- A free API key from [Groq](https://console.groq.com) (model `openai/gpt-oss-120b`)
- Internet connection for the LLM

## Setup

1. Install the libraries:
   ```
   pip install -r requirements.txt
   ```
2. Create the settings file. Copy `.env.example` to `.env` and paste your Groq key after
   `GROQ_API_KEY=`. Never commit `.env`.
3. Load the graph into GraphDB:
   - Setup → Repositories → Create new repository → GraphDB Repository
   - Repository ID: `linguagraph`, Ruleset: **OWL-Horst (Optimized)**
   - Import → Upload RDF files: `Ontology/linguagraph_ontology.ttl` and
     `RDF_Knowledge_Graph/linguagraph_data.ttl`
   - If you loaded an older ontology before, clear the repository first and import both files again.
4. Check the setup:
   ```
   python app/check_setup.py
   ```
   Both lines must show `[ OK ]`.

To rebuild the RDF data from the CSV files (optional): `python build_kg.py`.

## Running

Run all commands from the `LinguaGraph` folder.

| Command | What it does |
|---|---|
| `streamlit run app/app.py` | Opens the question-answering screen in the browser |
| `python app/retrieval.py "How many moribund Uralic languages are there?"` | One question in the terminal |
| `python app/llm.py "Is North Saami at risk?"` | LLM alone vs. LLM with direct facts |
| `python app/graph.py "Is North Saami at risk?"` | Facts about the names in a question |

The reasoner on its own (PowerShell; the first line lets it find `graph.py`):

```
$env:PYTHONPATH="app"
python RDF_Knowledge_Graph/reasoner.py family "Finnmarku Saami"
python RDF_Knowledge_Graph/reasoner.py connect "Finnmarku Saami" "Kildin Saami"
python RDF_Knowledge_Graph/reasoner.py risk "North Saami"
python RDF_Knowledge_Graph/reasoner.py relatives "North Saami"
python RDF_Knowledge_Graph/reasoner.py members "Western Saami"
```

## Evaluation

| Command | Output |
|---|---|
| `python app/evaluate_reasoner.py` | `Results/reasoner_accuracy.csv`, `Results/reasoner_examples.txt` |
| `python app/evaluate_llm.py` | `Results/cq_evaluation.csv`, `Results/cq_evidence.txt` (about 10 minutes; rename the old CSV first) |
| `python app/test_app.py` | `Results/app_tests.csv` |
| `python app/explain.py` | `Results/explainability_examples.md` |

A written summary of both evaluations (tables, scores, where grounding helped, limitations) is in
`Results/evaluation_summary.md`.

LLM answers can vary between runs, so new runs may differ slightly from the saved results.

## Data sources

- Glottolog CLDF (CC BY 4.0): https://github.com/glottolog/glottolog-cldf
- WALS Online CLDF (CC BY 4.0): https://github.com/cldf-datasets/wals

`build_kg.py` downloads the files into `Dataset/` if they are missing.

## Team

| Member | GitHub |
|---|---|
| Manha Aamir (24I-0092) | manha9-o-9 |
| Maira Sohail (24I-3075) | Maira-Sohail |
