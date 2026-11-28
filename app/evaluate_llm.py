"""Task 8: LLM alone (A) against LLM with the knowledge graph (B) on 10 competency questions.

The expected answers come from the SPARQL queries written in Iteration 1.
The "correct" columns are left empty: they must be marked by a person.

Run:  python app/evaluate_llm.py
Saves Results/cq_evaluation.csv and Results/cq_evidence.txt
"""
import csv
import os
import sys
import time

from graph import PROJECT_FOLDER, find_name, run
from llm import MODEL, TEMPERATURE, ask_alone
from retrieval import answer_question
from test_app import clean

QUERY_FOLDER = os.path.join(PROJECT_FOLDER, "SPARQL_Queries")
RESULTS_FOLDER = os.path.join(PROJECT_FOLDER, "Results")
TABLE_FILE = os.path.join(RESULTS_FOLDER, "cq_evaluation.csv")
EVIDENCE_FILE = os.path.join(RESULTS_FOLDER, "cq_evidence.txt")
WAIT_SECONDS = 30  # the free LLM service limits how much we can send per minute

# the questions use the wording of the Iteration 1 report, without changes
QUESTIONS = [
    {"id": "CQ1", "type": "Multi-hop + inference", "scorer": "Manha",
     "query": "Q01_CQ1_atrisk_relatives.rq",
     "question": "Which other at-risk languages belong to the same family as North Saami?"},
    {"id": "CQ2", "type": "Multi-hop (Glottolog + WALS)", "scorer": "Manha",
     "query": "Q02_CQ2_same_value_other_family.rq",
     "question": "Which languages with Object-Verb order (WALS 83A = OV), like Turkish, "
                 "belong to a different family from Turkish?"},
    {"id": "CQ3", "type": "Multi-hop", "scorer": "Manha",
     "query": "Q03_CQ3_saami_countries.rq",
     "question": "In which countries and macroareas are the Saami languages with status "
                 "moribund or worse spoken?"},
    {"id": "CQ5", "type": "Multi-hop, property path", "scorer": "Manha",
     "query": "Q05_CQ5_classification_path.rq",
     "question": "What is the full classification path from North Saami to its top-level family?"},
    {"id": "CQ6", "type": "Inference", "scorer": "Manha",
     "query": "Q06_CQ6_turkic_dialects.rq",
     "question": "Which dialects belong to the Turkic family, even though each is linked only "
                 "to its parent?"},
    {"id": "CQ7", "type": "Inference (class restriction)", "scorer": "Maira",
     "query": "Q07_CQ7_inferred_atrisk.rq",
     "question": "Which languages are classified as at-risk without that class being stored "
                 "for them?"},
    {"id": "CQ8", "type": "Inference", "scorer": "Maira",
     "query": "Q08_CQ8_same_family_as_dialect.rq",
     "question": "Which languages belong to the same family as the dialect Finnmárku Saami?"},
    {"id": "CQ10", "type": "Aggregation + filtering", "scorer": "Maira",
     "query": "Q10_CQ10_atrisk_share.rq",
     "question": "Which family has the highest proportion of at-risk languages?"},
    {"id": "CQ12", "type": "Exact count", "scorer": "Maira",
     "query": "Q12_CQ12_uralic_moribund.rq",
     "question": "Exactly how many Uralic languages have the status “moribund”?"},
    {"id": "CQ13", "type": "Aggregation, small-language detail", "scorer": "Maira",
     "query": "Q13_CQ13_subgroup_most_extinct.rq",
     "question": "Which direct sub-group of Athabaskan-Eyak-Tlingit has the most nearly "
                 "extinct or extinct languages?"},
]


def column(rows, variable):
    values = []
    for row in rows:
        values.append(row[variable])
    return values


def expected_answer(item):
    """Run the Iteration 1 query. Return (readable answer, values to look for)."""
    path = os.path.join(QUERY_FOLDER, item["query"])
    with open(path, encoding="utf-8") as file:
        lines = []
        for line in file.read().split("\n"):
            if not line.startswith("PREFIX"):  # graph.run adds the prefixes itself
                lines.append(line)
    rows = run("\n".join(lines))
    number = item["id"]

    if number == "CQ3":
        parts = []
        for row in rows:
            parts.append(f"{row['label']} ({row.get('countries', '')}; {row.get('macroarea', '')})")
        return "; ".join(parts), column(rows, "label")
    if number == "CQ6":  # the query gives the count; list the names as well
        names = column(run("""SELECT ?name WHERE { ?t lg:glottocode "turk1311" .
            ?d a lg:Dialect ; lg:hasAncestor ?t ; rdfs:label ?name } ORDER BY ?name"""), "name")
        return f"{rows[0]['dialects']} dialects: " + "; ".join(names), names
    if number == "CQ10":
        first = rows[0]
        return f"{first['familyLabel']} ({first['percent']}%)", [first["familyLabel"]]
    if number == "CQ12":
        return f"{rows[0]['moribund']}: {rows[0]['languages']}", [rows[0]["moribund"]]
    if number == "CQ13":
        first = rows[0]
        text = f"{first['subgroupLabel']} ({first['nearlyExtinctOrExtinct']})"
        return text, [first["subgroupLabel"]]
    values = column(rows, "label")
    return "; ".join(values), values


def count_mentioned(answer, values):
    """A hint for the person marking: how many expected values appear in the answer."""
    found = 0
    for value in values:
        if len(find_name(clean(answer), clean(value))) > 0:  # whole words only
            found = found + 1
    return f"{found} of {len(values)}"


def ask_twice(item):
    """Ask the same question without and with the graph."""
    try:
        alone = ask_alone(item["question"])
    except Exception as error:
        alone = f"ERROR: {error}"
    time.sleep(WAIT_SECONDS)
    try:
        grounded = answer_question(item["question"])
    except Exception as error:
        grounded = {"answer": f"ERROR: {error}", "evidence": None, "enough": False}
    time.sleep(WAIT_SECONDS)
    return alone, grounded


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if os.path.exists(TABLE_FILE):
        print(TABLE_FILE, "already exists. Rename it first, so no marks are lost.")
        return

    rows = []
    evidence_text = [f"Model: {MODEL}, temperature: {TEMPERATURE}\n"]
    for item in QUESTIONS:
        expected, values = expected_answer(item)
        alone, grounded = ask_twice(item)
        evidence = grounded["evidence"]

        method = ""
        query = ""
        lines = []
        if evidence is not None:
            query = evidence["query"]
            lines = evidence["lines"]
            if len(evidence["reasoning"]) > 0:
                method = "reasoner"
            elif query != "":
                method = "generated SPARQL"
            else:
                method = "facts only"
        available = "No"
        if len(lines) > 0 and grounded["enough"]:
            available = "Yes"

        rows.append({
            "cq": item["id"], "type": item["type"], "question": item["question"],
            "expected_answer": expected,
            "llm_only_answer": alone, "kg_grounded_answer": grounded["answer"],
            "expected_mentioned_A": count_mentioned(alone, values),
            "expected_mentioned_B": count_mentioned(grounded["answer"], values),
            "correct_A": "", "correct_B": "",
            "evidence_available_A": "No", "evidence_available_B": available,
            "unsupported_claims_A": "", "unsupported_claims_B": "",
            "method_B": method, "did_grounding_help": "", "scorer": item["scorer"]})

        evidence_text.append(f"===== {item['id']}: {item['question']}\n"
                             f"Method: {method}\nQuery: {query}\n"
                             "Evidence sent to the LLM:\n" + "\n".join(lines) + "\n")
        print(f"\n{item['id']}  expected: {expected[:150]}")
        print(f"A ({rows[-1]['expected_mentioned_A']}): {alone[:300]}")
        print(f"B ({rows[-1]['expected_mentioned_B']}, {method}): {grounded['answer'][:300]}")

    with open(TABLE_FILE, "w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    with open(EVIDENCE_FILE, "w", encoding="utf-8") as file:
        file.write("\n".join(evidence_text))
    print("\nSaved", TABLE_FILE, "and", EVIDENCE_FILE)


if __name__ == "__main__":
    main()
