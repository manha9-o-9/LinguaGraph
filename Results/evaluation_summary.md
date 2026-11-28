# Evaluation summary (Tasks 7 and 8)

Model: `openai/gpt-oss-120b` on Groq, temperature 0, the same in both settings.
Marks were checked by the team (see `marked_by` in `cq_evaluation.csv`): Manha checked CQ1, 2, 3, 5, 6; Maira checked CQ7, 8, 10, 12, 13.

## Task 7: accuracy of the multi-hop reasoner

**Method.** The reasoner (`RDF_Knowledge_Graph/reasoner.py`) loads only the explicitly stored
triples and walks them with its own Python code. Its outputs are compared with GraphDB's
OWL-Horst inference, which reaches the same facts independently. Precision = share of the
reasoner's answers that are correct; recall = share of the correct answers it found.
Script: `app/evaluate_reasoner.py`.

| Test | Expected | Found | Correct | Precision | Recall |
|---|---|---|---|---|---|
| Ancestor pairs (all entries) | 3,429 | 3,429 | 3,429 | 1.0 | 1.0 |
| Family of each entry | 646 | 646 | 646 | 1.0 | 1.0 |
| Status and at-risk classes | 211 | 211 | 211 | 1.0 | 1.0 |
| Language members of each group | 639 | 639 | 639 | 1.0 | 1.0 |
| Dialect members of each group | 1,897 | 1,897 | 1,897 | 1.0 | 1.0 |
| Meeting point of same-family language pairs | 3,114 | 3,114 | 3,114 | 1.0 | 1.0 |
| Valid paths between different families (sample) | 32 | 32 | 32 | 1.0 | 1.0 |

**Interpretation.** The reasoner agrees with GraphDB on every test. This validates the
reasoning code, not the source data: both use the same Glottolog and WALS facts. The
different-family path test uses a sample of 32 pairs (every 200th pair). All conclusions are
logically inferred from stored facts; the reasoner makes no predictions.
Example outputs with full paths: `Results/reasoner_examples.txt`.

## Task 8: LLM only (A) vs. KG-grounded (B)

Script: `app/evaluate_llm.py`. Expected answers come from the Iteration 1 SPARQL queries.
Full answers: `Results/cq_evaluation.csv`; evidence and queries: `Results/cq_evidence.txt`.

| CQ / question | Expected answer | LLM only (A) | KG-grounded (B) | Correct? A / B | Evidence available? A / B |
|---|---|---|---|---|---|
| CQ1 Other at-risk languages in North Saami's family | 36 languages | 6 Saami languages | All 36 | No / Yes | No / Yes |
| CQ2 OV languages outside Turkish's family | 18 languages | Languages outside the graph (Japanese, Korean …) | 16 of 18 (Enets, Slave missing) | No / No | No / Yes |
| CQ3 Countries and macroarea of moribund-or-worse Saami languages | RU, FI, NO, SE; Eurasia | Omits Norway; wrong statuses | RU, FI, SE, NO; Eurasia | No / Yes | No / Yes |
| CQ5 Classification path of North Saami | North Saami → Central Western Saami → Western Saami → Saami → Uralic | Skips a level, adds Finno-Ugric | Exact path | No / Yes | No / Yes |
| CQ6 Dialects of the Turkic family | 200 dialects | General examples | 100 of 200 | No / No | No / Yes |
| CQ7 Languages inferred as at-risk | 92 languages | "I don't know" | Not enough information | No / No | No / No |
| CQ8 Languages in Finnmárku Saami's family | 49 languages | Partial, general list | All 49 | No / Yes | No / Yes |
| CQ10 Family with highest share at risk | Uralic (75.5%) | Australian Aboriginal | Uralic | No / Yes | No / Yes |
| CQ12 Number of moribund Uralic languages | 9 | "I do not know" | 9 | No / Yes | No / Yes |
| CQ13 Direct sub-group with most nearly extinct/extinct | California Athabaskan (4) | Athabaskan | Athabaskan-Eyak | No / No | No / Yes |

### Results

| Measure | A: LLM only | B: KG-grounded |
|---|---|---|
| Correct (out of 10) | 0 | 6 |
| Answers with graph evidence | 0 | 9 |
| Answers containing unsupported or contradicted claims | 8 (CQ1, 2, 3, 5, 6, 8, 10, 13) | 0 found |
| Refusals ("don't know" / not enough information) | 2 (CQ7, CQ12) | 1 (CQ7) |

Unsupported claims in A include facts the graph contradicts (Hungarian and Finnish called OV,
Pite Saami called moribund, no endangered Saami language in Norway) and details not in the
graph (speaker numbers, extinction dates, a Finno-Ugric level). No unsupported claim was found
in B; its errors were omissions.

### Where grounding helped

- **Exact lists and counts** (CQ1, CQ8, CQ12): the reasoner returned complete answers that the
  LLM alone could not recall.
- **Multi-hop paths** (CQ5) and **inference** (CQ1, CQ8 use inferred `hasAncestor`): the
  graph supplied the exact chain.
- **Domain scope** (CQ2, CQ10): A answered about languages outside the dataset.

### Where grounding did not help, and why

| CQ | Cause |
|---|---|
| CQ2 | The LLM-generated query asked only for `lg:Language`; Enets and Slave are typed as sub-groups in the graph. |
| CQ6 | Only 100 query rows are passed to the LLM, and it is not told the list is cut. |
| CQ7 | The generated query searched for at-risk languages *outside* the at-risk class, which is always empty. |
| CQ13 | Ambiguous wording: the family's only direct sub-group is Athabaskan-Eyak; the Iteration 1 query counts by each language's direct parent. |

### Limitations

- Small test set (10 questions); one run, so LLM answers may vary between runs.
- Questions refer to this dataset, but setting A is not told its scope, which disadvantages A.
- Keyword rules choose between reasoner and generated query; unusual wording can choose wrongly.
- Generated SPARQL can be wrong (CQ2, CQ7, CQ13); the app shows the query so it can be checked.
- Correctness was judged by comparison with the Iteration 1 query results, which share the
  graph's data and its errors.
