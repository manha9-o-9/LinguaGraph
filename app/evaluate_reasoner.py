"""Task 7: how accurate is our multi-hop reasoner?

The reasoner searches the stored facts with our own Python code. Here its answers are
compared with GraphDB, which reaches its answers separately with its own inference rules.

Run:  python app/evaluate_reasoner.py
Saves Results/reasoner_accuracy.csv and Results/reasoner_examples.txt
"""
import csv
import os
import sys

from graph import PROJECT_FOLDER, run

# the reasoner is kept in the RDF_Knowledge_Graph folder
sys.path.append(os.path.join(PROJECT_FOLDER, "RDF_Knowledge_Graph"))
import reasoner

RESULTS_FOLDER = os.path.join(PROJECT_FOLDER, "Results")


def score(test_name, expected, found):
    """Compare two sets and work out precision, recall and whether they are identical.

    precision: how much of what the reasoner found is correct
    recall:    how much of the correct answer the reasoner found
    """
    correct = len(expected & found)
    precision = 1.0
    recall = 1.0
    if len(found) > 0:
        precision = correct / len(found)
    if len(expected) > 0:
        recall = correct / len(expected)
    identical = "Yes"
    if expected != found:
        identical = "No"
    return {"test": test_name, "expected": len(expected), "found": len(found),
            "correct": correct, "precision": round(precision, 4), "recall": round(recall, 4),
            "identical": identical}


def query_pairs(query):
    """Run a query with the variables ?a and ?b and return a set of pairs."""
    pairs = set()
    for row in run(query):
        pairs.add((row["a"], row["b"]))
    return pairs


def lowest_common(a, b, ancestors):
    """The deepest entry that is above (or equal to) both a and b, using GraphDB's ancestors."""
    above_a = ancestors.get(a, set()) | {a}
    above_b = ancestors.get(b, set()) | {b}
    best = None
    for node in above_a & above_b:
        # the deeper an entry is, the more ancestors it has
        if best is None or len(ancestors.get(node, set())) > len(ancestors.get(best, set())):
            best = node
    return best


def path_is_valid(a, b, facts):
    """Do the facts of a path exist in the graph and lead from a to b without a gap?"""
    reached = {a}
    for fact in facts:
        end = fact["value_uri"]
        start = None
        for subject in reasoner.graph_data:
            if reasoner.name_of(subject) == fact["subject"]:
                if end in reasoner.get_values(subject, fact["relation"]):
                    if subject in reached or end in reached:
                        start = subject
                        break
        if start is None:
            return False
        reached.add(start)
        reached.add(end)
    return b in reached


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    reasoner.load_graph()
    entries = []
    for uri in reasoner.graph_data:
        if "/languoid/" in uri:
            entries.append(uri)
    entries.sort()
    results = []

    # ---- 1. ancestors of every entry
    expected = query_pairs("SELECT ?a ?b WHERE { ?a lg:hasAncestor ?b }")
    found = set()
    for uri in entries:
        for ancestor in reasoner.chain(uri)[1:]:
            found.add((uri, ancestor))
    results.append(score("Ancestor pairs (all entries)", expected, found))

    ancestors = {}  # GraphDB's ancestors of each entry, used by later tests
    for child, ancestor in expected:
        if child not in ancestors:
            ancestors[child] = set()
        ancestors[child].add(ancestor)

    # ---- 2. the family of every entry
    expected = query_pairs("SELECT ?a ?b WHERE { ?a lg:hasAncestor ?b . ?b a lg:Family }")
    found = set()
    for uri in entries:
        for fact in reasoner.family(uri)["inferred"]:
            found.add((uri, fact["value_uri"]))
    results.append(score("Family of each entry", expected, found))

    # ---- 3. status classes and the at-risk class
    expected = query_pairs("""SELECT ?a ?b WHERE { ?a a ?b . VALUES ?b {
        lg:AtRiskLanguage lg:ThreatenedLanguage lg:ShiftingLanguage lg:MoribundLanguage
        lg:NearlyExtinctLanguage lg:ExtinctLanguage } }""")
    found = set()
    for uri in entries:
        for fact in reasoner.risk(uri)["inferred"]:
            found.add((uri, "http://linguagraph.example.org/ontology#" + fact["value"]))
    results.append(score("Status and at-risk classes", expected, found))

    # ---- 4. all languages and dialects below every family and sub-group
    groups = []
    for uri in entries:
        types = reasoner.get_values(uri, "type")
        if "Family" in types or "SubGroup" in types:
            groups.append(uri)
    for kind in ["Language", "Dialect"]:
        expected = query_pairs(f"""SELECT ?a ?b WHERE {{ ?b lg:hasAncestor ?a . ?b a lg:{kind} .
            {{ ?a a lg:Family }} UNION {{ ?a a lg:SubGroup }} }}""")
        found = set()
        for group in groups:
            for fact in reasoner.members(group, kind)["inferred"]:
                for uri in entries:
                    if reasoner.name_of(uri) == fact["subject"]:
                        found.add((group, uri))
        results.append(score(f"{kind} members of each group", expected, found))

    # ---- 5. meeting point of every pair of languages in the same family
    languages = []
    for uri in entries:
        if "Language" in reasoner.get_values(uri, "type"):
            languages.append(uri)
    expected = set()
    found = set()
    unrelated = []
    for i in range(len(languages)):
        for j in range(i + 1, len(languages)):
            a = languages[i]
            b = languages[j]
            meet = lowest_common(a, b, ancestors)
            if meet is None:
                unrelated.append((a, b))
                continue
            expected.add((a, b, meet))
            result = reasoner.connect(a, b)
            for fact in result["inferred"]:
                found.add((a, b, fact["value_uri"]))
    results.append(score("Meeting point (same-family language pairs)", expected, found))

    # ---- 6. paths between languages of different families (a sample)
    sample = unrelated[::200]
    expected = set(sample)
    found = set()
    for a, b in sample:
        if path_is_valid(a, b, reasoner.connect(a, b)["stored"]):
            found.add((a, b))
    results.append(score("Valid paths (sampled different-family pairs)", expected, found))

    path = os.path.join(RESULTS_FOLDER, "reasoner_accuracy.csv")
    with open(path, "w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=list(results[0].keys()))
        writer.writeheader()
        writer.writerows(results)
    for row in results:
        print(row)
    print("Saved", path)

    save_examples(entries)


def save_examples(entries):
    """Save example inputs and full outputs, including intermediate entries."""
    by_name = {}
    for uri in entries:
        by_name[reasoner.name_of(uri)] = uri

    examples = [
        ("family: Finnmárku Saami", reasoner.family(by_name["Finnmárku Saami"])),
        ("connect: Finnmárku Saami, Kildin Saami",
         reasoner.connect(by_name["Finnmárku Saami"], by_name["Kildin Saami"])),
        ("connect: Turkish, Navajo", reasoner.connect(by_name["Turkish"], by_name["Navajo"])),
        ("risk: North Saami", reasoner.risk(by_name["North Saami"])),
        ("members: Western Saami", reasoner.members(by_name["Western Saami"])),
    ]
    path = os.path.join(RESULTS_FOLDER, "reasoner_examples.txt")
    with open(path, "w", encoding="utf-8") as file:
        for title, result in examples:
            file.write(f"INPUT  {title}\nOUTPUT {reasoner.result_to_text(result)}\n\n")
    print("Saved", path)


if __name__ == "__main__":
    main()
