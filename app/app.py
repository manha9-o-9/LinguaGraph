"""The LinguaGraph question-answering screen.

Run:  streamlit run app/app.py
The look of the page is in app/style.css.
"""
import html
import os

import requests
import streamlit as st
from openai import OpenAIError

from graph import fact_to_text
from llm import MODEL, ask_alone
from retrieval import answer_question

APP_FOLDER = os.path.dirname(os.path.abspath(__file__))
EXAMPLES = [
    "Is North Saami at risk?",
    "How are Finnmarku Saami and Kildin Saami related?",
    "How many speakers does Navajo have?",
]

# a small branching tree drawn as a picture, used on both sides of the title
TREE = """<svg width="70" height="44" viewBox="0 0 70 44" fill="none" stroke="#2b2f2e" stroke-width="1.6">
<path d="M8 22 H26 M26 22 L44 8 M26 22 L44 36 M26 22 H48 M44 8 H60 M44 36 H60"/>
<g fill="#2b2f2e"><circle cx="8" cy="22" r="3.5"/><circle cx="26" cy="22" r="3"/>
<circle cx="44" cy="8" r="3"/><circle cx="44" cy="36" r="3"/><circle cx="48" cy="22" r="3"/>
<circle cx="60" cy="8" r="3"/><circle cx="60" cy="36" r="3"/></g></svg>"""


# ---------------------------------------------------------------- small helpers
def unique_lines(facts):
    """Facts as text lines, without repeats."""
    lines = []
    for fact in facts:
        line = fact_to_text(fact)
        if line not in lines:
            lines.append(line)
    return lines


def code_box(lines, empty_text):
    """A dark box listing lines. The 'because:' part of a line is shown in a lighter colour.

    Each line is its own <div>, because Streamlit removes line breaks inside HTML.
    """
    if len(lines) == 0:
        return f'<div class="lg-code"><div>{html.escape(empty_text)}</div></div>'
    parts = []
    for line in lines:
        if "  because: " in line:
            fact, why = line.split("  because: ", 1)
            parts.append("<div>" + html.escape(fact) + ' <span class="why">because: '
                         + html.escape(why) + "</span></div>")
        else:
            parts.append("<div>" + (html.escape(line) or "&nbsp;") + "</div>")
    return '<div class="lg-code">' + "".join(parts) + "</div>"


def fact_card(title, kind, note, lines, empty_text):
    """One of the three cards with a coloured header."""
    return (f'<div class="fact-card"><div class="fact-head {kind}"><h3>{title}</h3>'
            f'<span class="count">{len(lines)}</span></div><div class="fact-body">'
            f'<div class="small-note">{note}</div>{code_box(lines, empty_text)}</div></div>')


def short(fact):
    return f"{fact['relation']} = {fact['value']}"


def chips(result):
    """Small labels under the answer: the main stored and inferred facts behind it."""
    if not result["enough"]:
        return '<span class="chip refused">No supporting facts in the graph</span>'
    evidence = result["evidence"]
    text = ""
    if len(evidence["stored"]) > 0:
        text = text + f'<span class="chip stored">Stored: {html.escape(short(evidence["stored"][0]))}</span>'
    for fact in evidence["inferred"]:
        if fact["rule"] != "":  # an inferred fact that comes with its rule
            label = fact["value"] if fact["relation"] == "type" else short(fact)
            text = text + f'<span class="chip inferred">Inferred: {html.escape(label)}</span>'
            break
    return text


def table_html(rows):
    """Query result rows as a table. Long addresses are cut to their last part."""
    columns = list(rows[0].keys())
    text = '<div class="table-scroll"><table class="lg-table"><tr>'
    for column in columns:
        text = text + f"<th>{html.escape(column)}</th>"
    text = text + "</tr>"
    for row in rows:
        text = text + "<tr>"
        for column in columns:
            value = row.get(column, "")
            if value.startswith("http"):
                value = value.split("/")[-1].split("#")[-1]
            text = text + f"<td>{html.escape(value)}</td>"
        text = text + "</tr>"
    return text + "</table></div>"


# ---------------------------------------------------------------- page parts
def show_header():
    st.markdown(f"""<div class="lg-header">{TREE}<div class="lg-header-text">
        <p class="lg-title">LinguaGraph</p>
        <p class="lg-sub">Ask about the Uralic, Turkic and Athabaskan-Eyak-Tlingit language families.
        Every answer is built from facts in the knowledge graph.</p>
        <span class="lg-badge dark">Model: {html.escape(MODEL)}</span>
        <span class="lg-badge light">Glottolog + WALS</span></div>
        <div style="transform: scaleX(-1)">{TREE}</div></div>""", unsafe_allow_html=True)


def use_example(text):
    """Called when an example button is clicked: put its text in the question box."""
    st.session_state["question"] = text


def show_question_card():
    with st.container(key="askcard"):
        st.markdown('<p class="card-title">Ask a question</p>'
                    '<p class="card-note">Example questions</p>', unsafe_allow_html=True)
        for number in range(len(EXAMPLES)):
            st.button(EXAMPLES[number], key=f"ex{number}", on_click=use_example,
                      args=(EXAMPLES[number],))
        st.text_input("Your question", key="question")
        st.checkbox("Also show the LLM alone (without the graph), for comparison", key="compare")
        return st.button("Ask", key="ask")


def show_answer_card(result):
    with st.container(key="answercard"):
        st.markdown('<p class="card-title">Answer</p>'
                    '<p class="card-note">Text generated by the LLM from the graph evidence</p>',
                    unsafe_allow_html=True)
        if result is None:
            st.markdown("Ask a question to see an answer built from the knowledge graph.")
            return
        st.markdown(result["answer"])
        st.markdown(chips(result), unsafe_allow_html=True)


def show_alone_card(answer):
    with st.container(key="alonecard"):
        st.markdown('<p class="card-title">LLM alone</p>'
                    '<p class="card-note">Not checked against the graph, shown only for comparison</p>',
                    unsafe_allow_html=True)
        st.markdown(answer)


def show_evidence(evidence):
    st.markdown('<div class="ev-heading"><div class="ev-title">Evidence from the knowledge graph</div>'
                '<span>what the answer was built from</span></div>', unsafe_allow_html=True)
    left, right = st.columns(2, gap="medium")

    # names found and the reasoner result
    names = ""
    for entity in evidence["entities"]:
        names = names + f'<span class="name-chip">{html.escape(entity["name"])} ({entity["kind"]})</span> '
    if names == "":
        names = '<span class="small-note">none</span>'
    if len(evidence["reasoning"]) > 0:
        reasoning = ""
        for answer in evidence["reasoning"]:
            reasoning = reasoning + f'<div class="reasoner-box">{html.escape(answer)}</div>'
    else:
        reasoning = '<div class="small-note">The reasoner was not used for this question.</div>'
    with left:
        st.markdown(f'<div class="ev-card"><span class="small-note">Names found in the question: </span>'
                    f'{names}<h3>Reasoner result</h3>{reasoning}</div>', unsafe_allow_html=True)

    # the SPARQL query, if one was written
    if evidence["query"] != "":
        rows = ""
        if len(evidence["rows"]) > 0:
            rows = '<div class="small-note" style="margin-top:.6rem">Query results</div>' + table_html(evidence["rows"])
        query_part = (code_box(evidence["query"].split("\n"), "")
                      + f'<div class="small-note">{html.escape(evidence["note"])}</div>' + rows)
    else:
        query_part = ('<div class="small-note">No query was needed: the reasoner and the stored facts '
                      'answered this question.</div>')
        if evidence["note"] != "":
            query_part = f'<div class="small-note">{html.escape(evidence["note"])}</div>'
    with right:
        st.markdown(f'<div class="ev-card"><h3>SPARQL query written by the LLM</h3>'
                    f'<div class="small-note">results may include inferred facts</div>{query_part}</div>',
                    unsafe_allow_html=True)

    # the three fact cards
    one, two, three = st.columns(3, gap="medium")
    with one:
        st.markdown(fact_card("Stored facts", "stored", "Written in the graph (explicit knowledge)",
                              unique_lines(evidence["stored"]), "No stored facts."), unsafe_allow_html=True)
    with two:
        st.markdown(fact_card("Inferred facts", "inferred", "Concluded by rules (inferred knowledge)",
                              unique_lines(evidence["inferred"]), "No inferred facts."), unsafe_allow_html=True)
    with three:
        st.markdown(fact_card("Exact text sent to the LLM", "sent",
                              "What the model actually received (generated text starts here)",
                              evidence["lines"], "Nothing was sent: the graph had no evidence."),
                    unsafe_allow_html=True)


# ---------------------------------------------------------------- the page
st.set_page_config(page_title="LinguaGraph", layout="wide")
with open(os.path.join(APP_FOLDER, "style.css"), encoding="utf-8") as css_file:
    st.markdown(f"<style>{css_file.read()}</style>", unsafe_allow_html=True)

if "question" not in st.session_state:
    st.session_state["question"] = EXAMPLES[0]
if "result" not in st.session_state:
    st.session_state["result"] = None
    st.session_state["alone"] = ""

show_header()
ask_column, answer_column = st.columns([1, 2.1], gap="medium")
with ask_column:
    asked = show_question_card()

if asked and st.session_state["question"].strip() != "":
    question = st.session_state["question"]
    try:
        with st.spinner("Searching the graph and asking the LLM..."):
            st.session_state["result"] = answer_question(question)
            st.session_state["alone"] = ""
            if st.session_state["compare"]:
                st.session_state["alone"] = ask_alone(question)
    except requests.ConnectionError:
        st.error("Cannot reach GraphDB. Start GraphDB and try again.")
    except (OpenAIError, ValueError, requests.RequestException) as error:
        st.error(f"Could not answer: {error}")

result = st.session_state["result"]
with answer_column:
    show_answer_card(result)
    if st.session_state["alone"] != "":
        show_alone_card(st.session_state["alone"])

if result is not None:
    show_evidence(result["evidence"])

st.markdown('<div class="lg-footer">LinguaGraph · AI-3001 Knowledge Representation &amp; Reasoning · '
            'Fall 2026</div>', unsafe_allow_html=True)
