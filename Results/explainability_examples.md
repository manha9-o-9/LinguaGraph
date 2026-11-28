# Explainability examples

Model: openai/gpt-oss-120b. Created by `python app/explain.py`.

## Example 1: Is North Saami at risk?

Names found in the question: North Saami (Language)

**Reasoning path (reasoner result)**

> North Saami is at risk (shifting).

**Explicit knowledge: stored facts** (20)

```
North Saami | hasStatus | shifting  [stored]
North Saami | derivedFrom | Glottolog (CC BY 4.0)  [stored]
North Saami | derivedFrom | WALS Online (CC BY 4.0)  [stored]
North Saami | glottocode | nort2671  [stored]
North Saami | hasFeatureValue | 26A Prefixing vs. Suffixing in Inflectional Morphology = Strongly suffixing  [stored]
North Saami | hasFeatureValue | 51A Position of Case Affixes = Case suffixes  [stored]
North Saami | hasFeatureValue | 82A Order of Subject and Verb = SV  [stored]
North Saami | hasFeatureValue | 83A Order of Object and Verb = VO  [stored]
North Saami | hasFeatureValue | 85A Order of Adposition and Noun Phrase = Postpositions  [stored]
North Saami | hasFeatureValue | 87A Order of Adjective and Noun = Adjective-Noun  [stored]
North Saami | hasParent | Central Western Saami  [stored]
North Saami | inMacroarea | Eurasia  [stored]
North Saami | iso639Code | sme  [stored]
North Saami | latitude | 68.725  [stored]
North Saami | longitude | 22.1113  [stored]
```
(5 more not shown)


**Inferred knowledge: concluded by rules** (12)

```
North Saami | type | ShiftingLanguage  [inferred]  because: ShiftingLanguage is defined as anything with status shifting
North Saami | type | AtRiskLanguage  [inferred]  because: ShiftingLanguage is a subclass of AtRiskLanguage
North Saami | hasAncestor | Central Western Saami  [inferred]
North Saami | hasAncestor | Saami  [inferred]
North Saami | hasAncestor | Uralic  [inferred]
North Saami | hasAncestor | Western Saami  [inferred]
North Saami | hasChild | Finnmárku Saami  [inferred]
North Saami | hasChild | Sea Lappish  [inferred]
North Saami | hasChild | Torne Saami  [inferred]
North Saami | type | AtRiskLanguage  [inferred]
North Saami | type | Languoid  [inferred]
North Saami | type | ShiftingLanguage  [inferred]
```


**Generated text: the LLM's answer**

> Yes. North Saami is classified as an AtRiskLanguage.

The answer is supported by the graph evidence above.

## Example 2: How are Finnmarku Saami and Kildin Saami related?

Names found in the question: Finnmárku Saami (Dialect), Kildin Saami (Language)

**Reasoning path (reasoner result)**

> Finnmárku Saami and Kildin Saami are related: they meet at Saami.

**Explicit knowledge: stored facts** (22)

```
Finnmárku Saami | hasParent | North Saami  [stored]
North Saami | hasParent | Central Western Saami  [stored]
Central Western Saami | hasParent | Western Saami  [stored]
Western Saami | hasParent | Saami  [stored]
Kildin Saami | hasParent | Peninsular Eastern Saami  [stored]
Peninsular Eastern Saami | hasParent | Eastern Saami  [stored]
Eastern Saami | hasParent | Saami  [stored]
Finnmárku Saami | derivedFrom | Glottolog (CC BY 4.0)  [stored]
Finnmárku Saami | glottocode | finn1320  [stored]
Finnmárku Saami | inMacroarea | Eurasia  [stored]
Finnmárku Saami | latitude | 68.725  [stored]
Finnmárku Saami | longitude | 22.1113  [stored]
Finnmárku Saami | type | Dialect  [stored]
Kildin Saami | derivedFrom | Glottolog (CC BY 4.0)  [stored]
Kildin Saami | glottocode | kild1236  [stored]
```
(7 more not shown)


**Inferred knowledge: concluded by rules** (21)

```
Finnmárku Saami | hasAncestor | Saami  [inferred]  because: hasParent is a sub-property of hasAncestor, and hasAncestor is transitive
Kildin Saami | hasAncestor | Saami  [inferred]  because: hasParent is a sub-property of hasAncestor, and hasAncestor is transitive
Finnmárku Saami | hasAncestor | Central Western Saami  [inferred]
Finnmárku Saami | hasAncestor | North Saami  [inferred]
Finnmárku Saami | hasAncestor | Saami  [inferred]
Finnmárku Saami | hasAncestor | Uralic  [inferred]
Finnmárku Saami | hasAncestor | Western Saami  [inferred]
Finnmárku Saami | hasChild | Eastern Finnmarku Saami  [inferred]
Finnmárku Saami | hasChild | Western Finnmarku Saami  [inferred]
Finnmárku Saami | type | Languoid  [inferred]
Kildin Saami | hasAncestor | Eastern Saami  [inferred]
Kildin Saami | hasAncestor | Peninsular Eastern Saami  [inferred]
Kildin Saami | hasAncestor | Saami  [inferred]
Kildin Saami | hasAncestor | Uralic  [inferred]
Kildin Saami | hasChild | Arsjogg  [inferred]
```
(6 more not shown)


**Generated text: the LLM's answer**

> Finnmárku Saami and Kildin Saami are related as they both descend from the Saami language—they share Saami as a common ancestor.

The answer is supported by the graph evidence above.

## Example 3: How many speakers does Navajo have?

Names found in the question: Navajo (Language)

**Explicit knowledge: stored facts** (17)

```
Navajo | derivedFrom | Glottolog (CC BY 4.0)  [stored]
Navajo | derivedFrom | WALS Online (CC BY 4.0)  [stored]
Navajo | glottocode | nava1243  [stored]
Navajo | hasFeatureValue | 26A Prefixing vs. Suffixing in Inflectional Morphology = Strong prefixing  [stored]
Navajo | hasFeatureValue | 51A Position of Case Affixes = No case affixes or adpositional clitics  [stored]
Navajo | hasFeatureValue | 82A Order of Subject and Verb = SV  [stored]
Navajo | hasFeatureValue | 83A Order of Object and Verb = OV  [stored]
Navajo | hasFeatureValue | 85A Order of Adposition and Noun Phrase = Postpositions  [stored]
Navajo | hasFeatureValue | 87A Order of Adjective and Noun = Noun-Adjective  [stored]
Navajo | hasParent | Western Southwestern Apachean  [stored]
Navajo | hasStatus | not endangered  [stored]
Navajo | inMacroarea | North America  [stored]
Navajo | iso639Code | nav  [stored]
Navajo | latitude | 36.33  [stored]
Navajo | longitude | -109.38  [stored]
```
(2 more not shown)


**Inferred knowledge: concluded by rules** (7)

```
Navajo | hasAncestor | Apachean  [inferred]
Navajo | hasAncestor | Athabaskan  [inferred]
Navajo | hasAncestor | Athabaskan-Eyak  [inferred]
Navajo | hasAncestor | Athabaskan-Eyak-Tlingit  [inferred]
Navajo | hasAncestor | Southwestern Apachean  [inferred]
Navajo | hasAncestor | Western Southwestern Apachean  [inferred]
Navajo | type | Languoid  [inferred]
```


**Generated text: the LLM's answer**

> Not enough information in the graph.

The graph has no evidence for this question, so the system refused instead of inventing an answer.
