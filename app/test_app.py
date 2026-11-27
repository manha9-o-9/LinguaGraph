"""Task 6: test the app with new questions and questions the graph cannot answer.

For each answerable question a "check query" reads the correct answer from the graph.
For each unanswerable question the app must reply "Not enough information in the graph."

Run:  python app/test_app.py
The results are saved in Results/app_tests.csv
"""
import csv
import os
import sys
import time

from graph import PROJECT_FOLDER, normalise, run
from llm import NOT_ENOUGH
from retrieval import answer_question

OUTPUT_FILE = os.path.join(PROJECT_FOLDER, "Results", "app_tests.csv")


def language(name):
    """SPARQL pattern that finds a language by its name."""
    return f'?l a lg:Language ; rdfs:label "{name}" . '


def under(group):
    """SPARQL pattern for the languages below a family or sub-group."""
    return f'?g rdfs:label "{group}" . ?l a lg:Language ; lg:hasAncestor ?g . '


# (question, check query with the variable ?x). An empty query means: unanswerable.
TESTS = [
    ("How many threatened Turkic languages are there?",
     "SELECT (COUNT(?l) AS ?x) WHERE { " + under("Turkic") +
     "?l lg:hasStatus/lg:severityLevel 2 }"),
    ("Which Uralic languages are extinct?",
     "SELECT ?x WHERE { " + under("Uralic") +
     "?l lg:hasStatus/lg:severityLevel 6 ; rdfs:label ?x }"),
    ("What is the order of object and verb in Turkish?",
     "SELECT ?x WHERE { " + language("Turkish") + "?l lg:hasFeatureValue ?v . ?v rdfs:label ?x ; "
     "lg:valueOfFeature <http://linguagraph.example.org/data/feature/83A> }"),
    ("Which family does Navajo belong to?",
     "SELECT ?x WHERE { " + language("Navajo") +
     "?l lg:hasAncestor ?f . ?f a lg:Family ; rdfs:label ?x }"),
    ("What is the ISO code of Estonian?",
     "SELECT ?x WHERE { " + language("Estonian") + "?l lg:iso639Code ?x }"),
    ("Which languages are spoken in Finland?",
     'SELECT ?x WHERE { ?l a lg:Language ; rdfs:label ?x ; lg:spokenIn/lg:countryCode "FI" }'),
    ("In which countries is Hungarian spoken?",
     "SELECT ?x WHERE { " + language("Hungarian") + "?l lg:spokenIn/lg:countryCode ?x }"),
    ("Is Finnish endangered?",
     "SELECT ?x WHERE { " + language("Finnish") + "?l lg:hasStatus/rdfs:label ?x }"),
    ("How many dialects does North Saami have?",
     'SELECT (COUNT(?d) AS ?x) WHERE { ?g rdfs:label "North Saami" . '
     "?d a lg:Dialect ; lg:hasAncestor ?g }"),
    ("How are Turkish and Gagauz related?",
     'SELECT ?x WHERE { ?a rdfs:label "Turkish" ; lg:hasParent ?p . '
     '?b rdfs:label "Gagauz" ; lg:hasParent ?p . ?p rdfs:label ?x }'),
    ("Is Northern Saami at risk?",
     "SELECT ?x WHERE { " + language("North Saami") + "?l lg:hasStatus/rdfs:label ?x }"),
    # added after the fixes, to check that they also work on other names
    ("How many dialects does Hungarian have?",
     'SELECT (COUNT(?d) AS ?x) WHERE { ?g rdfs:label "Hungarian" . '
     "?d a lg:Dialect ; lg:hasAncestor ?g }"),
    ("Is Southern Estonian at risk?",
     "SELECT ?x WHERE { " + language("South Estonian") + "?l lg:hasStatus/rdfs:label ?x }"),
    ("How many speakers does Navajo have?", ""),
    ("Who wrote the first grammar of Finnish?", ""),
    ("When did Akkala Saami become extinct?", ""),
    ("Is Japanese at risk?", ""),
    ("What is the weather in Norway today?", ""),
]


def clean(text):
    """Make text easy to compare: lower-case, no accents, normal hyphens and spaces."""
    for special in ["‐", "‑", "–"]:
        text = text.replace(special, "-")
    text = text.replace(" ", " ").replace(" ", " ")
    return normalise(text)


def judge(answer, expected):
    """Return PASS, FAIL or CHECK (needs a person to decide)."""
    if expected is None:  # the question cannot be answered from the graph
        if answer == NOT_ENOUGH:
            return "PASS"
        return "FAIL"
    if answer == NOT_ENOUGH:
        return "FAIL"
    for value in expected:
        if clean(value) not in clean(answer):
            return "CHECK"
    return "PASS"


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    rows = []
    for question, check_query in TESTS:
        expected = None
        if check_query != "":
            expected = []
            for row in run(check_query):
                expected.append(row["x"])
        try:
            result = answer_question(question)
            answer = result["answer"]
            evidence = result["evidence"]
            verdict = judge(answer, expected)
            if len(evidence["reasoning"]) > 0:
                method = "reasoner"
            elif evidence["query"] != "":
                method = "query"
            else:
                method = "facts"
            query = evidence["query"]
        except Exception as error:  # record the problem and continue with the next test
            answer, verdict, method, query = f"ERROR: {error}", "ERROR", "", ""

        if expected is None:
            expected_text = NOT_ENOUGH
        else:
            expected_text = "; ".join(expected)
        rows.append({"question": question, "expected": expected_text, "answer": answer,
                     "verdict": verdict, "method": method, "query": query})
        print(f"[{verdict}] {question}\n    expected: {expected_text[:150]}"
              f"\n    answer:   {answer[:300]}")
        time.sleep(8)  # the free LLM service limits requests per minute

    with open(OUTPUT_FILE, "w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    passed = 0
    for row in rows:
        if row["verdict"] == "PASS":
            passed = passed + 1
    print(f"\n{passed} of {len(rows)} passed. Saved to {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
