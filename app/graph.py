"""Talk to GraphDB: find the names written in a question and fetch their facts.

Each fact is marked "stored" (written in our data) or "inferred" (added by the reasoner).
Run:  python app/graph.py "Is North Saami at risk?"

An entity is a dictionary: {"uri": ..., "name": ..., "kind": ...}
A fact is a dictionary:    {"subject", "relation", "value", "inferred", "value_uri", "rule"}
"""
import os
import sys
import unicodedata

import requests
from dotenv import load_dotenv

# read the settings from the .env file in the project folder
PROJECT_FOLDER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(PROJECT_FOLDER, ".env"))
GRAPHDB_URL = os.getenv("GRAPHDB_URL", "http://localhost:7200/repositories/linguagraph")

LG = "http://linguagraph.example.org/ontology#"
RDF_TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"
PREFIXES = """
PREFIX lg: <http://linguagraph.example.org/ontology#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
"""
EXPLICIT = "<http://www.ontotext.com/explicit>"  # GraphDB: only the stored triples

# hasDescendant is hasAncestor backwards, and it is very long for a family
SKIPPED_RELATION = LG + "hasDescendant"

# the list of all names is fetched once and then kept here
saved_names = {}


def run(query):
    """Send a SPARQL query to GraphDB and return a list of rows (dictionaries)."""
    response = requests.post(GRAPHDB_URL,
                             data={"query": PREFIXES + query},
                             headers={"Accept": "application/sparql-results+json"},
                             timeout=30)
    response.raise_for_status()  # stop with an error if GraphDB refused the query

    rows = []
    for result in response.json()["results"]["bindings"]:
        row = {}
        for variable in result:
            row[variable] = result[variable]["value"]
        rows.append(row)
    return rows


def make_fact(subject, relation, value, inferred, value_uri="", rule=""):
    """Put one fact into a dictionary."""
    return {"subject": subject, "relation": relation, "value": value,
            "inferred": inferred, "value_uri": value_uri, "rule": rule}


def fact_to_text(fact):
    """Turn a fact into one readable line."""
    if fact["inferred"]:
        mark = "inferred"
    else:
        mark = "stored"
    text = f"{fact['subject']} | {fact['relation']} | {fact['value']}  [{mark}]"
    if fact["rule"] != "":
        text = text + f"  because: {fact['rule']}"
    return text


def normalise(text):
    """Make text lower-case and remove accents, so "Finnmarku" matches "Finnmárku"."""
    result = ""
    # NFKD splits "á" into "a" followed by a separate accent mark
    for character in unicodedata.normalize("NFKD", text):
        if not unicodedata.combining(character):  # skip the accent marks
            result = result + character
    return result.lower()


def all_entities():
    """All families, sub-groups, languages and dialects: {normalised name: [entities]}."""
    if len(saved_names) == 0:
        rows = run("""SELECT ?uri ?name ?kind WHERE {
            VALUES ?kind { lg:Family lg:SubGroup lg:Language lg:Dialect }
            ?uri a ?kind ; rdfs:label ?name . }""")
        for row in rows:
            entity = {"uri": row["uri"], "name": row["name"], "kind": row["kind"].replace(LG, "")}
            key = normalise(entity["name"])
            if key not in saved_names:
                saved_names[key] = []
            saved_names[key].append(entity)
    return saved_names


def is_part_of_word(character):
    return character.isalnum() or character == "_" or character == "-"


def find_name(text, name):
    """Positions where name appears in text as a whole word, not inside a longer word."""
    positions = []
    start = text.find(name)
    while start != -1:
        end = start + len(name)
        free_before = start == 0 or not is_part_of_word(text[start - 1])
        free_after = end == len(text) or not is_part_of_word(text[end])
        if free_before and free_after:
            positions.append(start)
            start = text.find(name, end)
        else:
            start = text.find(name, start + 1)
    return positions


def use_graph_spelling(text, names):
    """Accept "northern saami" for "north saami" (also southern, eastern and western).

    A phrase is only changed when the graph has no name with the longer spelling.
    """
    for direction in ["north", "south", "east", "west"]:
        for name in names:
            if name.startswith(direction + " "):
                longer = direction + "ern " + name[len(direction) + 1:]
                if longer not in names:
                    text = text.replace(longer, name)
    return text


def find_entities(question):
    """Entities named in the question, in the order they appear."""
    names = all_entities()
    text = use_graph_spelling(normalise(question), names)
    matches = []  # (position, name)

    # try long names first, so "north saami" is found before "saami"
    for name in sorted(names, key=len, reverse=True):
        positions = find_name(text, name)
        if len(positions) > 0:
            matches.append((positions[0], name))
            # replace the found name with spaces so a shorter name cannot match inside it
            for start in positions:
                end = start + len(name)
                text = text[:start] + " " * len(name) + text[end:]

    matches.sort()  # sorts by position
    found = []
    for position, name in matches:
        found.extend(names[name])
    return found


def fact_order(fact):
    """Used for sorting: stored facts first, then by relation and value."""
    return (fact["inferred"], fact["relation"], fact["value"])


def get_facts(entity):
    """All facts about one entity, each marked stored or inferred."""
    subject = "<" + entity["uri"] + ">"

    # 1. only the stored facts
    stored = []
    for row in run(f"SELECT ?p ?o FROM {EXPLICIT} WHERE {{ {subject} ?p ?o }}"):
        stored.append((row["p"], row["o"]))

    # 2. all facts (stored and inferred), with readable names where they exist
    rows = run(f"""SELECT ?p ?o ?label ?code ?feature WHERE {{
        {subject} ?p ?o .
        OPTIONAL {{ ?o rdfs:label ?label }}
        OPTIONAL {{ ?o lg:countryCode ?code }}
        OPTIONAL {{ ?o lg:valueOfFeature/rdfs:label ?feature }}
    }}""")

    facts = {}  # a dictionary, so the same fact is not added twice
    for row in rows:
        relation_uri = row["p"]
        value_uri = row["o"]

        if relation_uri == RDF_TYPE and value_uri.startswith(LG):
            relation = "type"
            value = value_uri.replace(LG, "")
        elif relation_uri.startswith(LG) and relation_uri != SKIPPED_RELATION:
            relation = relation_uri.replace(LG, "")
            if "label" in row:
                value = row["label"]
            elif "code" in row:
                value = row["code"]
            else:
                value = value_uri
        else:
            continue  # technical triples (owl:, rdfs:) are not facts about languages

        if "feature" in row:
            value = f"{row['feature']} = {value}"

        inferred = (relation_uri, value_uri) not in stored  # not stored means inferred
        facts[(relation_uri, value_uri)] = make_fact(entity["name"], relation, value,
                                                     inferred, value_uri)

    return sorted(facts.values(), key=fact_order)


def main():
    sys.stdout.reconfigure(encoding="utf-8")  # so accented letters print correctly
    question = " ".join(sys.argv[1:])
    if question == "":
        question = "Is North Saami at risk?"

    entities = find_entities(question)
    if len(entities) == 0:
        print("No entity from the graph was found in:", question)
    for entity in entities:
        print(f"\n== {entity['name']} ({entity['kind']})")
        for fact in get_facts(entity):
            print(fact_to_text(fact))


if __name__ == "__main__":
    main()
