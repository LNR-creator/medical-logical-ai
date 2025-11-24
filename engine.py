from rdflib import Graph, Namespace, RDF
from rdflib.plugins.sparql import prepareQuery

# Load RDF graph
g = Graph()
g.parse("medical_graph.ttl", format="turtle")

EX = Namespace("http://example.org/medical#")

# Symptom severity weights (for scoring)
SYMPTOM_WEIGHTS = {
    "Fever": 3,
    "Cough": 2,
    "Sneezing": 1,
    "Tiredness": 2,
    "Headache": 3,
    "RunnyNose": 1,
    "BodyPain": 3,
    "SoreThroat": 2,
}

# Very simple, NON-MEDICAL self-care suggestions per disease
TREATMENT_SUGGESTIONS = {
    "Flu": [
        "Get plenty of rest and sleep more than usual.",
        "Drink lots of fluids like water and warm soups.",
        "Monitor your fever and consult a doctor if it stays high or lasts many days.",
    ],
    "Covid": [
        "Follow local health guidelines and isolate if advised.",
        "Rest, stay hydrated, and monitor breathing and fever.",
        "Seek medical help quickly if you have trouble breathing or chest pain.",
    ],
    "Allergy": [
        "Try to avoid dust, pollen, or other known triggers as much as possible.",
        "Keep your room clean and well-ventilated.",
        "Consult a doctor or allergist for proper diagnosis and treatment.",
    ],
    "Cold": [
        "Rest and avoid over-exerting yourself.",
        "Drink warm fluids and consider saline gargles for a sore throat.",
        "If symptoms last many days or get worse, see a doctor.",
    ],
    "Migraine": [
        "Rest in a quiet, dark room when the headache is strong.",
        "Avoid bright light, loud noise, and known personal triggers if you know them.",
        "Consult a doctor if headaches are frequent or severe.",
    ],
}

def get_disease_symptom_map(graph):
    """
    Return dict:
      {
        'Flu': {'Fever', 'Cough', ...},
        'Covid': {...},
        ...
      }
    """
    mapping = {}
    for disease, _, _ in graph.triples((None, RDF.type, EX.Disease)):
        d_name = disease.split("#")[-1]
        symptoms = set()
        for _, _, symptom in graph.triples((disease, EX.diseaseHasSymptom, None)):
            s_name = symptom.split("#")[-1]
            symptoms.add(s_name)
        mapping[d_name] = symptoms
    return mapping

def get_all_symptoms(graph):
    """
    Return sorted list of all symptom names defined in RDF.
    """
    symptoms = set()
    for s, _, _ in graph.triples((None, RDF.type, EX.Symptom)):
        symptoms.add(s.split("#")[-1])
    return sorted(symptoms)

def show_diseases_with_symptoms(graph):
    """
    Print diseases and their symptoms using SPARQL.
    Useful for debugging / CLI demo.
    """
    print("\n=== Diseases and Their Symptoms (via SPARQL) ===")
    q = prepareQuery("""
        PREFIX ex: <http://example.org/medical#>
        SELECT ?disease ?symptom
        WHERE {
            ?disease a ex:Disease .
            ?disease ex:diseaseHasSymptom ?symptom .
        }
    """)
    results = graph.query(q)
    temp = {}
    for row in results:
        d = row.disease.split("#")[-1]
        s = row.symptom.split("#")[-1]
        temp.setdefault(d, []).append(s)
    for d, syms in temp.items():
        print(f"- {d}: {', '.join(syms)}")

def get_treatment_suggestions(disease_name: str):
    """
    Return a list of simple self-care suggestions for a disease.
    This is NOT real medical advice; just text for the project.
    """
    return TREATMENT_SUGGESTIONS.get(disease_name, [
        "Consult a qualified doctor for proper diagnosis and treatment.",
    ])

def reason_diseases(disease_map, user_symptoms):
    """
    Reasoning with:
      - severity scoring
      - explanation of why disease is suggested
      - simple self-care suggestions

    Returns:
      best_diseases: [disease names with highest score]
      scores: {disease: score}
      explanations: {
        disease: {
          'matched': set(...),
          'missing': set(...),
          'score': int,
          'treatments': [list of strings]
        }
      }
    """
    scores = {}
    explanations = {}

    for disease, required_symptoms in disease_map.items():
        matched = required_symptoms.intersection(user_symptoms)
        if not matched:
            continue

        # severity scoring
        score = sum(SYMPTOM_WEIGHTS.get(sym, 1) for sym in matched)

        scores[disease] = score
        explanations[disease] = {
            "matched": matched,
            "missing": required_symptoms - user_symptoms,
            "score": score,
            "treatments": get_treatment_suggestions(disease),
        }

    if not scores:
        return [], {}, {}

    max_score = max(scores.values())
    best_diseases = [d for d, s in scores.items() if s == max_score]

    return best_diseases, scores, explanations

# Simple CLI interface for testing (run: python engine.py)
def _cli_demo():
    print("=== Medical Logical AI System (CLI) ===")
    show_diseases_with_symptoms(g)

    disease_map = get_disease_symptom_map(g)
    print("\nLoaded diseases and their symptoms:")
    for d, syms in disease_map.items():
        print(f"  {d}: {', '.join(syms)}")

    all_symptoms = get_all_symptoms(g)
    print("\nAvailable symptoms:", ", ".join(all_symptoms))
    print("Enter your symptoms separated by commas, using same names as above.")
    raw = input("Your symptoms: ")
    user_symptoms = {s.strip() for s in raw.split(",") if s.strip()}

    if not user_symptoms:
        print("No symptoms entered. Cannot reason.")
        return

    best_diseases, scores, explanations = reason_diseases(disease_map, user_symptoms)

    if not best_diseases:
        print("\nNo matching disease found in knowledge base.")
        return

    print("\n=== Reasoning Result ===")
    for d in best_diseases:
        info = explanations[d]
        matched = ", ".join(info["matched"]) if info["matched"] else "none"
        missing = ", ".join(info["missing"]) if info["missing"] else "none"
        print(f"\nSuggested disease: {d}")
        print(f"  Severity-based score: {info['score']}")
        print(f"  Reasoning: I suggested {d} because you reported: {matched}.")
        print(f"  Typical symptoms of {d} you did not report: {missing}.")
        print("  Possible self-care steps (NOT medical advice):")
        for step in info["treatments"]:
            print("   -", step)

    print("\nImportant: This system is for educational/demo purposes only.")
    print("It is NOT real medical advice or a replacement for a doctor.")

if __name__ == "__main__":
    _cli_demo()
