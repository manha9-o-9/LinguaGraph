"""Task 9: three explained answers.

For each question it saves the retrieved evidence and the answer, keeping apart:
  explicit knowledge  (facts stored in the graph)
  inferred knowledge  (facts concluded by rules, with the rule)
  generated text      (the LLM's answer)

Run:  python app/explain.py
Saves Results/explainability_examples.md
"""
import os
import sys
import time

from graph import PROJECT_FOLDER, fact_to_text
from llm import MODEL
from retrieval import answer_question

OUTPUT_FILE = os.path.join(PROJECT_FOLDER, "Results", "explainability_examples.md")
MAX_LINES = 15  # facts shown per section, so the file stays readable

QUESTIONS = [
    "Is North Saami at risk?",
    "How are Finnmarku Saami and Kildin Saami related?",
    "How many speakers does Navajo have?",
]


def fact_lines(facts):
    """Facts as text lines, without repeats."""
    lines = []
    for fact in facts:
        line = fact_to_text(fact)
        if line not in lines:
            lines.append(line)
    return lines


def section(title, lines):
    text = f"**{title}** ({len(lines)})\n\n"
    if len(lines) == 0:
        return text + "None.\n\n"
    shown = lines[:MAX_LINES]
    text = text + "```\n" + "\n".join(shown) + "\n```\n"
    if len(lines) > MAX_LINES:
        text = text + f"({len(lines) - MAX_LINES} more not shown)\n"
    return text + "\n"


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parts = ["# Explainability examples\n",
             f"Model: {MODEL}. Created by `python app/explain.py`.\n"]

    for number, question in enumerate(QUESTIONS, start=1):
        result = answer_question(question)
        evidence = result["evidence"]

        names = []
        for entity in evidence["entities"]:
            names.append(f"{entity['name']} ({entity['kind']})")

        parts.append(f"## Example {number}: {question}\n")
        parts.append("Names found in the question: " + (", ".join(names) or "none") + "\n")
        if len(evidence["reasoning"]) > 0:
            parts.append("**Reasoning path (reasoner result)**\n\n> "
                         + "\n> ".join(evidence["reasoning"]) + "\n")
        if evidence["query"] != "":
            parts.append("**Generated SPARQL query**\n\n```sparql\n" + evidence["query"] + "\n```\n")
            parts.append(evidence["note"] + "\n")
        parts.append(section("Explicit knowledge: stored facts", fact_lines(evidence["stored"])))
        parts.append(section("Inferred knowledge: concluded by rules",
                             fact_lines(evidence["inferred"])))
        parts.append("**Generated text: the LLM's answer**\n\n> " + result["answer"] + "\n")
        if result["enough"]:
            parts.append("The answer is supported by the graph evidence above.\n")
        else:
            parts.append("The graph has no evidence for this question, so the system refused "
                         "instead of inventing an answer.\n")
        print(f"{question}\n  -> {result['answer']}")
        time.sleep(10)  # the free LLM service limits requests per minute

    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        file.write("\n".join(parts))
    print("Saved", OUTPUT_FILE)


if __name__ == "__main__":
    main()
