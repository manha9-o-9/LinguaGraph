"""Find the evidence for a question, then let the LLM answer from that evidence only.

Two ways of getting evidence:
  1. the reasoner, for questions about families, relations, risk and group members
  2. a SPARQL query written by the LLM, for all other questions

Run:  python app/retrieval.py "How many moribund Uralic languages are there?"
"""
import os
import sys

import requests
from openai import OpenAIError

from graph import PROJECT_FOLDER, fact_to_text, find_entities, get_facts, normalise, run
from llm import NOT_ENOUGH, ask_llm, ask_with_facts

# the reasoner is kept in the RDF_Knowledge_Graph folder, so tell Python to look there too
sys.path.append(os.path.join(PROJECT_FOLDER, "RDF_Knowledge_Graph"))
import reasoner

MAX_FACT_LINES = 60   # the free LLM service limits how much text we can send
MAX_QUERY_ROWS = 100

# questions containing these words need counting or comparing, so we write a query
QUERY_WORDS = ["sister", "share", "word order", "object", "verb", "adjective", "adposition",
               "suffix", "prefix", "most", "highest", "lowest", "proportion", "percentage",
               "each", "compare", "without", "source", "subgroup", "sub-group"]

SCHEMA = """You write SPARQL for a GraphDB knowledge graph about language families.
Prefixes lg: and rdfs: are already declared. Do not declare them.

Classes: lg:Family, lg:SubGroup, lg:Language, lg:Dialect, lg:Languoid (any of these),
lg:AtRiskLanguage, lg:Country, lg:Macroarea, lg:FeatureValue, lg:TypologicalFeature,
lg:EndangermentStatus, lg:DataSource

Properties:
  languoid lg:hasParent parent            (direct parent)
  languoid lg:hasAncestor ancestor        (any level above)
  languoid lg:hasStatus status            (languages only)
  status   lg:severityLevel integer       1 not endangered, 2 threatened, 3 shifting,
                                          4 moribund, 5 nearly extinct, 6 extinct
  languoid lg:spokenIn country            country lg:countryCode "NO" (two-letter code)
  languoid lg:inMacroarea area
  languoid lg:hasFeatureValue value       value lg:valueOfFeature feature
  languoid lg:derivedFrom source          source rdfs:seeAlso website
  languoid lg:glottocode text
Names are rdfs:label. At risk means lg:AtRiskLanguage (levels 2 to 5).
Features are <http://linguagraph.example.org/data/feature/ID> with ID:
  83A object-verb order (values "OV", "VO"), 82A subject-verb order ("SV", "VS"),
  87A adjective-noun order, 85A adposition-noun order, 26A prefixing or suffixing,
  51A position of case affixes
Only three families exist: "Uralic", "Turkic", "Athabaskan-Eyak-Tlingit".

Rules:
- Reply with ONE SELECT query only, with no explanation.
- Return readable names (rdfs:label), not only addresses.
- Use only the classes and properties listed above.
- If the graph does not hold the information needed, reply exactly: NONE"""


def has_word(question, words):
    """Is any of these words (or beginnings of words) in the question?"""
    text = " " + question + " "
    for word in words:
        if " " + word in text:
            return True
    return False


def read_status_filter(question):
    """Which endangerment filter does the question ask for? Returns arguments for members()."""
    levels = {"not endangered": 1, "threatened": 2, "shifting": 3, "moribund": 4,
              "nearly extinct": 5, "extinct": 6}
    for name in ["not endangered", "nearly extinct", "threatened", "shifting",
                 "moribund", "extinct"]:  # longer names are checked first
        if name in question:
            if name + " or worse" in question:
                return {"min_severity": levels[name]}
            return {"min_severity": levels[name], "exact_status": name}
    if "not at risk" in question:
        return {"at_risk": False}
    if "at risk" in question or "at-risk" in question or "endangered" in question:
        return {"at_risk": True}
    return {}


def keep_exact_status(result, group_name, kind, status_name):
    """Keep only the matches of a members() result that have exactly this status."""
    wanted = []
    for fact in result["stored"]:
        if fact["relation"] == "hasStatus" and fact["value"] == status_name:
            wanted.append(fact["subject"])

    stored = []
    for fact in result["stored"]:
        if fact["relation"] != "hasStatus" or fact["subject"] in wanted:
            stored.append(fact)
    inferred = []
    for fact in result["inferred"]:
        if fact["subject"] in wanted:
            inferred.append(fact)

    answer = (f"{len(wanted)} {kind.lower()} entries under {group_name} have the status "
              f"{status_name}: {', '.join(wanted)}")
    return {"answer": answer, "stored": stored, "inferred": inferred}


def add_places(result):
    """Add where each match of a members() result is spoken."""
    uris = {}
    for uri in reasoner.names:
        if "/languoid/" in uri:
            uris[reasoner.names[uri]] = uri

    for match in result["inferred"]:
        uri = uris[match["subject"]]
        countries = []
        for country in reasoner.get_values(uri, "spokenIn"):
            result["stored"].insert(0, reasoner.new_fact(uri, "spokenIn", country))
            countries.append(reasoner.name_of(country))
        areas = []
        for area in reasoner.get_values(uri, "inMacroarea"):
            areas.append(reasoner.name_of(area))
        result["answer"] += (f" | {match['subject']}: countries {', '.join(countries)}; "
                             f"macroarea {', '.join(areas)}")


def search_group(question, group, kind):
    """Answer a question about the languages or dialects below a family or sub-group."""
    filters = read_status_filter(question)
    exact_status = filters.pop("exact_status", None)
    result = reasoner.members(group["uri"], kind, **filters)
    if exact_status is not None:
        result = keep_exact_status(result, group["name"], kind, exact_status)
    if has_word(question, ["countr", "where", "spoken", "macroarea"]):
        add_places(result)
    return result


def use_reasoner(question, entities):
    """Pick the reasoning function that fits the question. Returns a list of results."""
    if len(entities) == 0 or has_word(question, QUERY_WORDS):
        return []

    first = entities[0]
    if len(entities) >= 2:
        if has_word(question, ["related", "relation", "connect", "common", "link",
                               "between", "same family"]):
            return [reasoner.connect(first["uri"], entities[1]["uri"])]
        return []

    if has_word(question, ["relative", "same family"]):
        only_at_risk = "risk" in question or "endangered" in question
        return [reasoner.relatives(first["uri"], only_at_risk)]

    if first["kind"] in ["Family", "SubGroup"]:
        if has_word(question, ["language", "dialect", "how many", "which", "list", "count"]):
            kind = "Language"
            if "dialect" in question:
                kind = "Dialect"
            return [search_group(question, first, kind)]
        return []

    # "how many dialects does X have" needs every level below the language
    if first["kind"] == "Language" and has_word(question, ["dialects", "how many dialect"]):
        return [search_group(question, first, "Dialect")]

    results = []
    if has_word(question, ["risk", "endanger", "safe", "status", "extinct", "moribund"]):
        results.append(reasoner.risk(first["uri"]))
    if has_word(question, ["family", "path", "classification", "ancestor", "belong"]):
        results.append(reasoner.family(first["uri"]))
    return results


def clean_query(reply):
    """Remove the ``` marks an LLM sometimes puts around code."""
    text = reply.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        text = "\n".join(lines[1:-1]).strip()
    return text


def is_safe_query(query):
    """Accept only a plain SELECT query that stays inside our own graph."""
    upper = query.upper()
    for word in ["SERVICE", "INSERT", "DELETE", "DROP", "CLEAR", "LOAD "]:
        if word in upper:
            return False
    return upper.startswith("SELECT")


def row_to_text(row):
    parts = []
    for variable in row:
        parts.append(f"{variable} = {row[variable]}")
    return ", ".join(parts)


def use_query(question, entities):
    """Ask the LLM for a SPARQL query, run it and return (query, rows, note)."""
    message = "Question: " + question
    for entity in entities:
        message = message + (f"\nThe name '{entity['name']}' is the {entity['kind']} "
                             f"<{entity['uri']}>")

    query = clean_query(ask_llm(SCHEMA, message))
    if query == "NONE":
        return "", [], "The graph does not hold the information needed for a query."
    if not is_safe_query(query):
        return query, [], "The generated query was not accepted."
    try:
        rows = run(query)
    except requests.HTTPError:
        return query, [], "GraphDB could not run the generated query."

    useful_rows = []
    for row in rows[:MAX_QUERY_ROWS]:
        if len(row) > 0:
            useful_rows.append(row)
    note = f"The query returned {len(rows)} rows."
    return query, useful_rows, note


def retrieve(question):
    """Collect all evidence for a question."""
    evidence = {"entities": [], "reasoning": [], "stored": [], "inferred": [],
                "query": "", "rows": [], "note": "", "lines": []}
    entities = find_entities(question)
    evidence["entities"] = entities
    text = normalise(question)

    results = use_reasoner(text, entities)
    for result in results:
        if reasoner.has_facts(result):
            evidence["reasoning"].append(result["answer"])
        evidence["stored"].extend(result["stored"])
        evidence["inferred"].extend(result["inferred"])

    # add the direct facts about one or two named languages or dialects
    group_question = len(results) > 0 and (
        entities[0]["kind"] in ["Family", "SubGroup"] or "dialects" in text)
    if len(entities) <= 2 and not group_question:
        for entity in entities:
            for fact in get_facts(entity):
                if fact["inferred"]:
                    evidence["inferred"].append(fact)
                else:
                    evidence["stored"].append(fact)

    if len(results) == 0:  # the reasoner does not cover this question
        query, rows, note = use_query(question, entities)
        evidence["query"] = query
        evidence["rows"] = rows
        evidence["note"] = note

    # the text lines sent to the LLM: summaries and query rows first, then single facts
    lines = []
    for answer in evidence["reasoning"]:
        lines.append(f"[reasoner result] {answer}")
    if len(evidence["rows"]) > 0:
        # without the query the LLM does not know what the rows mean
        one_line_query = " ".join(evidence["query"].split())
        lines.append(f"[query result] This SPARQL query was run on the graph: {one_line_query}")
        lines.append("[query result] Every row below already satisfies all conditions of "
                     "that query:")
    for row in evidence["rows"]:
        lines.append(f"[query result] {row_to_text(row)}")
    fact_lines = []
    for fact in evidence["inferred"] + evidence["stored"]:
        line = fact_to_text(fact)
        if line not in fact_lines:
            fact_lines.append(line)
    evidence["lines"] = lines + fact_lines[:MAX_FACT_LINES]

    # tell the LLM which graph entry each name means, because the spelling may differ
    if len(evidence["lines"]) > 0 and len(entities) > 0:
        matched = []
        for entity in entities:
            matched.append(f"{entity['name']} ({entity['kind']})")
        note = ("[note] The names written in the question, even if spelled a little "
                "differently, mean these graph entries: " + ", ".join(matched))
        evidence["lines"].insert(0, note)
    return evidence


def answer_question(question):
    """The whole pipeline: question -> evidence -> LLM -> answer."""
    evidence = retrieve(question)
    answer = ask_with_facts(question, evidence["lines"])
    return {"answer": answer, "evidence": evidence, "enough": answer != NOT_ENOUGH}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    question = " ".join(sys.argv[1:])
    if question == "":
        question = "How many moribund Uralic languages are there?"
    try:
        result = answer_question(question)
    except (OpenAIError, ValueError, requests.RequestException) as error:
        print("Could not answer:", error)
        return
    print("Question:", question)
    print("Answer:  ", result["answer"])
    if result["evidence"]["query"] != "":
        print("\nGenerated query:\n" + result["evidence"]["query"])
        print(result["evidence"]["note"])
    print("\nEvidence sent to the LLM (first 15 lines):")
    for line in result["evidence"]["lines"][:15]:
        print("  " + line)


if __name__ == "__main__":
    main()
