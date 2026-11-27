"""Multi-hop reasoning over the LinguaGraph knowledge graph.

The reasoner loads ONLY the stored triples, then searches them itself. Every answer
comes with the stored facts it walked through and the facts it concluded from them.

Run:  python app/reasoner.py family    "Finnmarku Saami"
      python app/reasoner.py connect   "Finnmarku Saami" "Kildin Saami"
      python app/reasoner.py risk      "North Saami"
      python app/reasoner.py relatives "North Saami"
      python app/reasoner.py members   "Saami"

A result is a dictionary: {"answer": text, "stored": [facts], "inferred": [facts]}
"""
import sys

from graph import EXPLICIT, LG, RDF_TYPE, find_entities, make_fact, fact_to_text, run

LABEL = "http://www.w3.org/2000/01/rdf-schema#label"
ANCESTOR_RULE = "hasParent is a sub-property of hasAncestor, and hasAncestor is transitive"
# relations a connection may pass through (source and macroarea would link almost everything)
LINKS = ["hasParent", "hasFeatureValue", "valueOfFeature", "spokenIn", "hasStatus"]

# the graph is loaded once into these dictionaries
graph_data = {}    # graph_data[subject][relation] = list of objects   (used to go up)
children = {}      # children[parent] = list of entries directly below (used to go down)
names = {}         # names[uri] = readable name
status_rules = {}  # status_rules[status] = (class name, parent class name)


# ---------------------------------------------------------------- loading
def load_graph():
    """Load all stored facts from GraphDB. Does nothing if already loaded."""
    if len(graph_data) > 0:
        return

    rows = run(f"""SELECT ?s ?p ?o FROM {EXPLICIT} WHERE {{ ?s ?p ?o
        FILTER(STRSTARTS(STR(?p), "{LG}") || ?p IN (rdfs:label, <{RDF_TYPE}>)) }}""")

    for row in rows:
        subject = row["s"]
        predicate = row["p"]
        value = row["o"]

        if predicate == LABEL:
            names[subject] = value
            continue

        if predicate == RDF_TYPE:
            relation = "type"
            value = value.replace(LG, "")
        else:
            relation = predicate.replace(LG, "")

        if subject not in graph_data:
            graph_data[subject] = {}
        if relation not in graph_data[subject]:
            graph_data[subject][relation] = []
        graph_data[subject][relation].append(value)

        if relation == "hasParent":
            if value not in children:
                children[value] = []
            children[value].append(subject)

    # countries have a code instead of a name
    for subject in graph_data:
        if "countryCode" in graph_data[subject]:
            names[subject] = graph_data[subject]["countryCode"][0]

    load_status_rules()


def load_status_rules():
    """Read from the ontology which class each status implies, and that class's parent."""
    rows = run(f"""PREFIX owl: <http://www.w3.org/2002/07/owl#>
        SELECT ?status ?class ?super FROM {EXPLICIT} WHERE {{
          ?class owl:equivalentClass [ owl:onProperty lg:hasStatus ; owl:hasValue ?status ] .
          OPTIONAL {{ ?class rdfs:subClassOf ?super }} }}""")
    for row in rows:
        class_name = row["class"].replace(LG, "")
        parent_class = ""
        if "super" in row:
            parent_class = row["super"].replace(LG, "")
        status_rules[row["status"]] = (class_name, parent_class)


# ---------------------------------------------------------------- small helpers
def name_of(uri):
    if uri in names:
        return names[uri]
    return uri.split("/")[-1]  # the last part of the address


def get_values(uri, relation):
    """All objects for one subject and relation (an empty list if there are none)."""
    if uri in graph_data and relation in graph_data[uri]:
        return graph_data[uri][relation]
    return []


def get_value(uri, relation):
    """The first object, or None."""
    values = get_values(uri, relation)
    if len(values) > 0:
        return values[0]
    return None


def new_fact(subject, relation, value_uri, rule=""):
    """Make a readable fact. A fact with a rule is inferred, without a rule it is stored."""
    value = value_uri
    if value_uri.startswith("http"):
        value = name_of(value_uri)
    if relation == "hasFeatureValue":  # "SV" alone does not say which feature
        feature = get_value(value_uri, "valueOfFeature")
        value = f"{name_of(feature)} = {value}"
    inferred = rule != ""
    return make_fact(name_of(subject), relation, value, inferred, value_uri, rule)


def chain(uri):
    """The entry itself followed by its parents, up to the family."""
    nodes = [uri]
    parent = get_value(uri, "hasParent")
    while parent is not None and parent not in nodes:
        nodes.append(parent)
        parent = get_value(parent, "hasParent")
    return nodes


def parent_steps(nodes):
    """The hasParent facts between each entry in a chain and the next one."""
    facts = []
    for i in range(len(nodes) - 1):
        facts.append(new_fact(nodes[i], "hasParent", nodes[i + 1]))
    return facts


def remove_repeats(items):
    unique = []
    for item in items:
        if item not in unique:
            unique.append(item)
    return unique


def make_result(answer, stored=None, inferred=None):
    if stored is None:
        stored = []
    if inferred is None:
        inferred = []
    return {"answer": answer, "stored": stored, "inferred": inferred}


def has_facts(result):
    """False means the graph gave no evidence."""
    return len(result["stored"]) > 0 or len(result["inferred"]) > 0


def result_to_text(result):
    lines = [result["answer"]]
    for fact in result["stored"] + result["inferred"]:
        lines.append("  " + fact_to_text(fact))
    return "\n".join(lines)


# ---------------------------------------------------------------- reasoning
def family(uri):
    """Which family does an entry belong to?"""
    load_graph()
    nodes = chain(uri)
    if len(nodes) == 1:
        return make_result(f"{name_of(uri)} is a top-level family.",
                           [new_fact(uri, "type", "Family")])
    top = nodes[-1]  # the last entry in the chain
    answer = f"{name_of(uri)} belongs to the {name_of(top)} family ({len(nodes) - 1} steps up)."
    conclusion = new_fact(uri, "hasAncestor", top, ANCESTOR_RULE)
    return make_result(answer, parent_steps(nodes), [conclusion])


def risk(uri):
    """Is a language at risk? status -> status class -> AtRiskLanguage."""
    load_graph()
    status = get_value(uri, "hasStatus")

    if status is None:
        return make_result(f"{name_of(uri)} has no endangerment status in the graph.")

    status_fact = new_fact(uri, "hasStatus", status)
    if status not in status_rules:  # no rule exists for "not endangered"
        return make_result(f"{name_of(uri)} is not endangered.", [status_fact])

    class_name, parent_class = status_rules[status]
    rule = f"{class_name} is defined as anything with status {name_of(status)}"
    inferred = [new_fact(uri, "type", class_name, rule)]

    if parent_class == "AtRiskLanguage":
        rule = f"{class_name} is a subclass of {parent_class}"
        inferred.append(new_fact(uri, "type", parent_class, rule))
        answer = f"{name_of(uri)} is at risk ({name_of(status)})."
    else:
        answer = f"{name_of(uri)} is {name_of(status)}, which is not counted as at risk."
    return make_result(answer, [status_fact], inferred)


def connect(a, b):
    """How are two entries related? First try the family tree, otherwise any shortest path."""
    load_graph()
    up_a = chain(a)
    up_b = chain(b)

    meet = None  # the first entry that is in both chains
    for node in up_a:
        if node in up_b:
            meet = node
            break
    if meet is None:
        return shortest_path(a, b)

    side_a = up_a[:up_a.index(meet) + 1]  # from a up to the meeting point
    side_b = up_b[:up_b.index(meet) + 1]  # from b up to the meeting point
    inferred = []
    for start in [a, b]:
        if start != meet:
            inferred.append(new_fact(start, "hasAncestor", meet, ANCESTOR_RULE))
    answer = f"{name_of(a)} and {name_of(b)} are related: they meet at {name_of(meet)}."
    return make_result(answer, parent_steps(side_a) + parent_steps(side_b), inferred)


def build_links():
    """For every entry, list its neighbours in both directions."""
    links = {}
    for subject in graph_data:
        for relation in LINKS:
            for value in get_values(subject, relation):
                triple = (subject, relation, value)
                if subject not in links:
                    links[subject] = []
                if value not in links:
                    links[value] = []
                links[subject].append((value, triple))
                links[value].append((subject, triple))
    return links


def shortest_path(a, b):
    """Breadth-first search: look 1 step away, then 2 steps, and so on until b is found."""
    load_graph()
    links = build_links()
    waiting = [a]            # entries still to be checked, in order
    came_from = {a: None}    # came_from[entry] = (previous entry, fact used to reach it)

    position = 0
    while position < len(waiting) and b not in came_from:
        node = waiting[position]
        position = position + 1
        for neighbour, triple in links.get(node, []):
            if neighbour not in came_from:  # not visited yet
                came_from[neighbour] = (node, triple)
                waiting.append(neighbour)

    if b not in came_from:
        return make_result(f"The graph has no connection between {name_of(a)} and {name_of(b)}.")

    path = []
    node = b
    while node != a:  # walk backwards from b to a
        previous, triple = came_from[node]
        subject, relation, value = triple
        path.append(new_fact(subject, relation, value))
        node = previous
    path.reverse()

    answer = (f"{name_of(a)} and {name_of(b)} are not in the same family. "
              f"They are linked only through shared facts ({len(path)} hops).")
    return make_result(answer, path)


def entries_below(group):
    """Every entry anywhere under a family or sub-group."""
    below = list(children.get(group, []))
    position = 0
    while position < len(below):  # the list grows while we walk down the tree
        below.extend(children.get(below[position], []))
        position = position + 1
    return below


def is_at_risk(status):
    if status not in status_rules:
        return False
    class_name, parent_class = status_rules[status]
    return parent_class == "AtRiskLanguage"


def members(group, kind="Language", at_risk=None, min_severity=None):
    """Entries of one kind below a group.

    at_risk:      True = only at-risk, False = only not at-risk, None = all
    min_severity: 1 (not endangered) to 6 (extinct), None = all
    """
    load_graph()
    matches = []
    for node in entries_below(group):
        if kind not in get_values(node, "type"):
            continue
        status = get_value(node, "hasStatus")
        if at_risk is not None and is_at_risk(status) != at_risk:
            continue
        if min_severity is not None:
            if status is None or int(get_value(status, "severityLevel")) < min_severity:
                continue
        matches.append(node)
    matches.sort(key=name_of)  # alphabetical order

    stored = []
    inferred = []
    match_names = []
    for node in matches:
        nodes = chain(node)
        path_to_group = nodes[:nodes.index(group) + 1]
        stored.extend(parent_steps(path_to_group))
        status = get_value(node, "hasStatus")
        if status is not None:
            stored.append(new_fact(node, "hasStatus", status))
        inferred.append(new_fact(node, "hasAncestor", group, ANCESTOR_RULE))
        match_names.append(name_of(node))

    answer = f"{len(matches)} matching {kind.lower()} entries under {name_of(group)}"
    if len(matches) > 0:
        answer = answer + ": " + ", ".join(match_names)
    else:
        answer = answer + "."
    return make_result(answer, remove_repeats(stored), inferred)


def relatives(uri, only_at_risk=True):
    """Other languages in the same family (by default only the at-risk ones)."""
    load_graph()
    nodes = chain(uri)
    top = nodes[-1]

    if only_at_risk:
        found = members(top, at_risk=True)
        adjective = "at-risk "
    else:
        found = members(top)
        adjective = ""

    others = []  # everyone except the language we asked about
    other_names = []
    for fact in found["inferred"]:
        if fact["subject"] != name_of(uri):
            others.append(fact)
            other_names.append(fact["subject"])

    answer = (f"{len(others)} other {adjective}languages share the {name_of(top)} family "
              f"with {name_of(uri)}: {', '.join(other_names)}")
    stored = remove_repeats(parent_steps(nodes) + found["stored"])
    return make_result(answer, stored, others)


# ---------------------------------------------------------------- command line
def main():
    sys.stdout.reconfigure(encoding="utf-8")
    arguments = sys.argv[1:]
    # how many names each command needs
    commands = {"family": 1, "connect": 2, "risk": 1, "relatives": 1, "members": 1}

    if len(arguments) == 0 or arguments[0] not in commands:
        print(__doc__)
        return
    command = arguments[0]
    if len(arguments) != commands[command] + 1:
        print(__doc__)
        return

    uris = []
    for text in arguments[1:]:
        entities = find_entities(text)
        if len(entities) != 1:
            print(f'Could not match "{text}" to exactly one entry in the graph.')
            return
        uris.append(entities[0]["uri"])

    if command == "family":
        result = family(uris[0])
    elif command == "connect":
        result = connect(uris[0], uris[1])
    elif command == "risk":
        result = risk(uris[0])
    elif command == "relatives":
        result = relatives(uris[0])
    else:
        result = members(uris[0])
    print(result_to_text(result))


if __name__ == "__main__":
    main()