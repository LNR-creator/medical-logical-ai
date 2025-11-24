import re

"""
NLP layer: map free-text phrases to EXACT ontology symptom names.

Ontology symptom names (from medical_graph.ttl) must match these keys:
- Fever
- Cough
- Sneezing
- Tiredness
- Headache
- RunnyNose
- BodyPain
- SoreThroat
"""

SYMPTOM_SYNONYMS = {
    "Fever": [
        "fever",
        "feverish",
        "high temperature",
        "high temp",
        "hot body",
        "shivering",
        "chills",
        "body is shivering",
    ],
    "Cough": [
        "cough",
        "coughing",
        "dry cough",
        "wet cough",
    ],
    "Sneezing": [
        "sneeze",
        "sneezing",
        "sneezes",
    ],
    "RunnyNose": [
        "runny nose",
        "running nose",
        "blocked nose",
        "stuffy nose",
        "nasal congestion",
        "cold",        # user says “I have cold” → map to RunnyNose
        "common cold",
    ],
    "Tiredness": [
        "tired",
        "tiredness",
        "weak",
        "weakness",
        "exhausted",
        "fatigued",
        "no energy",
    ],
    "Headache": [
        "headache",
        "head pain",
        "head is hurting",
        "head hurting",
        "migraine",
        "pressure in head",
    ],
    "BodyPain": [
        "body pain",
        "body ache",
        "whole body is paining",
        "muscle pain",
        "joint pain",
        "body is paining",
    ],
    "SoreThroat": [
        "sore throat",
        "throat pain",
        "throat is paining",
        "throat hurting",
    ],
}


def extract_symptoms_nlp(text: str):
    """
    Return a set of ontology symptom names (e.g. {'Fever', 'RunnyNose'})
    based on fuzzy NLP matching of phrases in the user text.
    """
    text_l = text.lower()
    detected = set()

    for ont_name, phrases in SYMPTOM_SYNONYMS.items():
        for phrase in phrases:
            if phrase in text_l:
                detected.add(ont_name)
                break  # avoid duplicates

    return detected
