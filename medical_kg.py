from rdflib import Graph, Namespace, RDF
from rdflib.term import URIRef

# Load the graph
g = Graph()
g.parse("medical_graph.ttl", format="turtle")

EX = Namespace("http://example.org/medical#")

def get_disease_symptom_map(graph):
    """
    Return dict:
    {
      'Flu': {'Fever', 'Cough'},
      'Covid': {'Fever', 'Cough', 'Tiredness'},
      'Allergy': {'Sneezing'}
    }
    """
    mapping = {}
    for disease, _, _ in graph.triples((None, RDF.type, EX.Disease)):
        d_name = disease.split("#")[-1]
        # find all ex:diseaseHasSymptom triples
        symptoms = set()
        for _, _, symptom in graph.triples((disease, EX.diseaseHasSymptom, None)):
            s_name = symptom.split("#")[-1]
            symptoms.add(s_name)
        mapping[d_name] = symptoms
    return mapping

def ask_user_symptoms():
    print("\nAvailable symptoms: Fever, Cough, Sneezing, Tiredness")
    print("Enter your symptoms separated by commas (e.g. Fever,Cough):")
    raw = input("Your symptoms: ")
    user_symptoms = {s.strip().capitalize() for s in raw.split(",") if s.strip()}
    return user_symptoms

def reason_diseases(disease_map, user_symptoms):
    """
    Very simple reasoning:
    - Score each disease = how many of its symptoms match user symptoms
    - Return diseases with highest score (> 0)
    """
    scores = {}
    for disease, required_symptoms in disease_map.items():
        match_count = len(required_symptoms.intersection(user_symptoms))
        if match_count > 0:
            scores[disease] = match_count

    if not scores:
        return []

    # find max score
    max_score = max(scores.values())
    # return all diseases with that score
    best = [d for d, s in scores.items() if s == max_score]
    return best, scores

from rdflib.plugins.sparql import prepareQuery

def show_diseases_with_symptoms(graph):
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
    # group by disease
    temp = {}
    for row in results:
        d = row.disease.split("#")[-1]
        s = row.symptom.split("#")[-1]
        temp.setdefault(d, []).append(s)
    for d, syms in temp.items():
        print(f"- {d}: {', '.join(syms)}")


def main():
    print("=== Medical Logical AI System ===")
    show_diseases_with_symptoms(g)
    disease_map = get_disease_symptom_map(g)
    print("Loaded diseases and their symptoms:")
    for d, syms in disease_map.items():
        print(f"  {d}: {', '.join(syms)}")

    user_symptoms = ask_user_symptoms()
    print("\nYou reported symptoms:", ", ".join(user_symptoms) if user_symptoms else "None")

    if not user_symptoms:
        print("No symptoms entered. Cannot reason.")
        return

    result = reason_diseases(disease_map, user_symptoms)
    if not result:
        print("No matching disease found in knowledge base.")
        return

    best_diseases, scores = result

    print("\n=== Reasoning Result ===")
    for d in best_diseases:
        print(f"- Possible disease: {d} (matched {scores[d]} symptom(s))")

    print("\nNote: This is a simple AI reasoning demo, not real medical advice.")

if __name__ == "__main__":
    main()

