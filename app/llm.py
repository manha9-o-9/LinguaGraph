"""Connect to the LLM (hosted by Groq).

There are two ways to ask:
  A. ask_alone(question)             the LLM gets only the question
  B. ask_with_facts(question, facts) the LLM gets the question and facts from our graph

Both use the same model and the same settings, so they can be compared fairly.

Run:  python app/llm.py "Is North Saami at risk?"
"""
import os
import sys

import truststore
from openai import OpenAI, OpenAIError

from graph import fact_to_text, find_entities, get_facts  # graph.py also loads .env

truststore.inject_into_ssl()  # use the Windows certificates (needed because of antivirus)

GROQ_URL = "https://api.groq.com/openai/v1"
MODEL = os.getenv("LLM_MODEL", "openai/gpt-oss-120b")
TEMPERATURE = 0      # 0 = answers change as little as possible between runs
MAX_TOKENS = 2000    # longest reply allowed (this model also uses tokens to think)

NOT_ENOUGH = "Not enough information in the graph."

# the instruction both ways share
BASIC_INSTRUCTION = "Answer the question briefly and clearly. Do not guess."

# the instruction for way A
ALONE_INSTRUCTION = BASIC_INSTRUCTION + " If you do not know, say that you do not know."

# the instruction for way B
GROUNDED_INSTRUCTION = BASIC_INSTRUCTION + f"""
Use ONLY the facts given by the user. Do not use anything else you know.
Each fact is marked [stored] (written in the graph) or [inferred] (concluded by rules).
Lines marked [reasoner result] or [query result] were also computed from the graph.
Country codes such as NO or RU may be written as country names.
If the facts do not answer the question, reply exactly: {NOT_ENOUGH}"""


def ask_llm(instruction, message):
    """Send one new request to the LLM and return the reply as text."""
    key = os.getenv("GROQ_API_KEY")
    if not key:
        raise ValueError("GROQ_API_KEY is empty. Add it to the .env file.")

    client = OpenAI(api_key=key, base_url=GROQ_URL, max_retries=4)  # retries if too busy
    response = client.chat.completions.create(
        model=MODEL,
        temperature=TEMPERATURE,
        max_completion_tokens=MAX_TOKENS,
        messages=[{"role": "system", "content": instruction},
                  {"role": "user", "content": message}])

    reply = response.choices[0].message.content
    if reply is None or reply.strip() == "":
        raise ValueError("The LLM sent an empty reply.")
    return reply.strip()


def ask_alone(question):
    """Way A: no facts from the graph."""
    return ask_llm(ALONE_INSTRUCTION, question)


def build_message(question, facts):
    """Put the facts (a list of text lines) and the question into one message."""
    return "Facts from the knowledge graph:\n" + "\n".join(facts) + "\n\nQuestion: " + question


def ask_with_facts(question, facts):
    """Way B: facts from the graph are sent with the question."""
    if len(facts) == 0:
        return NOT_ENOUGH  # no evidence, so the LLM is not asked at all
    return ask_llm(GROUNDED_INSTRUCTION, build_message(question, facts))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    question = " ".join(sys.argv[1:])
    if question == "":
        question = "Is North Saami at risk?"

    # collect the facts about every name found in the question
    facts = []
    for entity in find_entities(question):
        for fact in get_facts(entity):
            facts.append(fact_to_text(fact))

    try:
        print("Question:", question)
        print("\n--- A. LLM alone")
        print(ask_alone(question))
        print(f"\n--- B. LLM with graph ({len(facts)} facts sent)")
        print(ask_with_facts(question, facts))
    except (OpenAIError, ValueError) as error:
        print("The LLM request failed:", error)


if __name__ == "__main__":
    main()
