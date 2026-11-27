"""Checks that GraphDB and the LLM API key are ready.  Run:  python app/check_setup.py"""
import os
from pathlib import Path

import requests
import truststore
from dotenv import load_dotenv
from openai import OpenAI, OpenAIError

truststore.inject_into_ssl()  # use the OS certificates (needed when antivirus scans HTTPS)
load_dotenv(Path(__file__).resolve().parent.parent / ".env")
GRAPHDB_URL = os.getenv("GRAPHDB_URL", "http://localhost:7200/repositories/linguagraph")
GROQ_URL = "https://api.groq.com/openai/v1"


def check_graphdb():
    query = """PREFIX lg: <http://linguagraph.example.org/ontology#>
    SELECT (COUNT(?l) AS ?n) WHERE { ?l a lg:AtRiskLanguage }"""
    try:
        r = requests.post(GRAPHDB_URL, data={"query": query},
                          headers={"Accept": "application/sparql-results+json"}, timeout=20)
        r.raise_for_status()
        n = int(r.json()["results"]["bindings"][0]["n"]["value"])
    except requests.RequestException as e:
        print(f"[FAIL] GraphDB: cannot query {GRAPHDB_URL} ({e})")
        return
    if n:
        print(f"[ OK ] GraphDB: connected, {n} inferred at-risk languages")
    else:
        print("[FAIL] GraphDB: connected, but inference returned nothing (check data and ruleset)")


def check_llm():
    key = os.getenv("GROQ_API_KEY")
    if not key:
        print("[FAIL] LLM: GROQ_API_KEY is empty (add it to the .env file)")
        return
    try:
        client = OpenAI(api_key=key, base_url=GROQ_URL)  # Groq uses the OpenAI-style API
        names = sorted(m.id for m in client.models.list())
        model = os.getenv("LLM_MODEL")
        if model not in names:
            print("[TODO] LLM: key works. Set LLM_MODEL in .env to one of these:")
            for name in names:
                print("        ", name)
            return
        # listing models is not enough: a real request shows whether we can use it
        reply = client.chat.completions.create(
            model=model, temperature=0,
            messages=[{"role": "user", "content": "Reply with the word ready"}])
    except OpenAIError as e:
        print(f"[FAIL] LLM: {type(e).__name__}: {str(e)[:250]}")
        return
    print(f"[ OK ] LLM: {model} replied: {reply.choices[0].message.content.strip()}")


if __name__ == "__main__":
    check_graphdb()
    check_llm()
