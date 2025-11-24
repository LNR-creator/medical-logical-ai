from flask import Flask, render_template, request, session, redirect, url_for
from engine import g, get_all_symptoms, get_disease_symptom_map, reason_diseases
from nlp_processing import extract_symptoms_nlp

app = Flask(__name__)
app.secret_key = "change_this_to_any_random_string"  # required for session


# ---------------- Helper: simple checks ---------------- #

def user_said_no(text: str) -> bool:
    text = text.lower().strip()
    return text in ["no", "nope", "nothing", "nothing else", "that's all", "thats all", "no more"]


def smalltalk(text: str, known_symptoms):
    t = text.lower().strip()

    for s in known_symptoms:
        if s.lower() in t:
            return None

    greetings = ["hi", "hello", "hey", "hii", "heyy"]
    if any(t.startswith(g) for g in greetings):
        return (
            "Hi, I'm your offline medical assistant.\n"
            "Tell me what symptoms you are feeling. For example:\n"
            "- fever and cough\n"
            "- headache with tiredness\n"
            "- body pain and cold"
        )

    if "how are you" in t:
        return "I'm running fine here. The important question is how you are feeling."

    if "who are you" in t or "what are you" in t:
        return (
            "I'm a small offline medical reasoning bot.\n"
            "I use a knowledge graph, rules and a bit of NLP to think about symptoms."
        )

    if "help" in t or "what can you do" in t or "how can you help" in t:
        return (
            "I can help you think about basic symptoms and possible conditions using simple rules.\n"
            "Try something like:\n"
            "- I have fever and cough\n"
            "- My body is shivering and I feel weak"
        )

    if t in ["thanks", "thank you", "thank u"]:
        return "You're welcome. Let me know if you notice any other symptoms."

    if len(t.split()) <= 3:
        return (
            "I'm mainly here to understand health symptoms.\n"
            "Try a message like: I have fever, or I feel headache and tiredness."
        )

    return None


# ---------------- Main route ---------------- #

@app.route("/", methods=["GET", "POST"])
def index():
    if "chat" not in session:
        session["chat"] = []
    chat = session["chat"]

    disease_map = get_disease_symptom_map(g)
    all_symptoms = get_all_symptoms(g)
    known_symptoms = {s.lower(): s for s in all_symptoms}

    if request.method == "POST":
        user_text = request.form.get("message", "").strip()
        if not user_text:
            return redirect(url_for("index"))

        chat.append({"sender": "user", "text": user_text})

        awaiting = session.get("awaiting_more", False)
        pending_list = session.get("pending_symptoms", [])
        pending = set(pending_list)

        # smalltalk only when we are not in the middle of collecting symptoms
        if not awaiting:
            st = smalltalk(user_text, known_symptoms)
            if st:
                chat.append({"sender": "ai", "text": st})
                session["chat"] = chat
                return redirect(url_for("index"))

        # --- NLP + keyword detection ---
        nlp_sym = extract_symptoms_nlp(user_text)
        raw = user_text.lower()
        keyword_sym = set()

        for w in raw.replace(".", " ").split():
            token = "".join(c for c in w if c.isalpha())
            if token in known_symptoms:
                keyword_sym.add(known_symptoms[token])

        detected_now = nlp_sym.union(keyword_sym)

        # ---------- FOLLOW-UP QUESTION MODE ----------
        if awaiting:
            if user_said_no(user_text):
                awaiting = False
            else:
                pending = pending.union(detected_now)

            session["pending_symptoms"] = list(pending)
            session["awaiting_more"] = awaiting

            if awaiting:
                remaining = [s for s in all_symptoms if s not in pending]
                if remaining:
                    ai_text = (
                        "Got it. Right now I have these symptoms for you: "
                        + ", ".join(sorted(pending))
                        + ".\n"
                        "Do you also have any of these: "
                        + ", ".join(remaining[:5])
                        + "?"
                    )
                else:
                    ai_text = (
                        "So far I have these symptoms: "
                        + ", ".join(sorted(pending))
                        + ".\n"
                        "Is there anything else you want to mention? If not, you can say 'no'."
                    )

                chat.append({"sender": "ai", "text": ai_text})
                session["chat"] = chat
                return redirect(url_for("index"))

        # ---------- START QUESTION MODE ----------
        if not awaiting and detected_now:
            pending = set(detected_now)
            session["pending_symptoms"] = list(pending)
            session["awaiting_more"] = True

            remaining = [s for s in all_symptoms if s not in pending]
            if remaining:
                ai_text = (
                    "I picked up these symptoms from your message: "
                    + ", ".join(sorted(pending))
                    + ".\n"
                    "Do you also have any of these: "
                    + ", ".join(remaining[:5])
                    + "?"
                )
            else:
                ai_text = (
                    "I picked up these symptoms from your message: "
                    + ", ".join(sorted(pending))
                    + ".\n"
                    "Any other symptom you want to add?"
                )

            chat.append({"sender": "ai", "text": ai_text})
            session["chat"] = chat
            return redirect(url_for("index"))

        # ---------- REASONING PHASE ----------
        final_symptoms = set(session.get("pending_symptoms", []))

        if not final_symptoms:
            ai_text = (
                "I couldn't clearly detect any symptoms from your messages.\n"
                "Please describe at least one symptom, such as fever, cough, headache, or body pain."
            )
            chat.append({"sender": "ai", "text": ai_text})
            session["chat"] = chat
            return redirect(url_for("index"))

        best_diseases, scores, explanations = reason_diseases(
            disease_map, final_symptoms
        )

        # ---- simplified doctor-style reply ----
        if not best_diseases:
            ai_text = (
                "From the symptoms I have noted ("
                + ", ".join(sorted(final_symptoms))
                + "), I couldn't match any condition inside this small project knowledge base.\n"
                  "Because this system is very limited, you should talk to a real doctor "
                  "if these symptoms continue or worry you."
            )
        else:
            # choose main condition
            primary = max(scores, key=scores.get)
            info = explanations[primary]
            matched = ", ".join(sorted(info["matched"])) if info["matched"] else "none"
            missing = ", ".join(sorted(info["missing"])) if info["missing"] else "none"
            score = info["score"]

            if score >= 8:
                confidence = "quite a strong match"
            elif score >= 5:
                confidence = "a reasonable match"
            else:
                confidence = "only a weak match"

            lines = []

            # short summary
            # lines.append(
            #     "Here is how this demo system is interpreting your symptoms."
            # )
            lines.append(
                "You mentioned: " + ", ".join(sorted(final_symptoms)) + "."
            )
            lines.append(
                "Within the limited knowledge I have, the condition that fits best is: "
                + primary
                + "."
            )

            # reasoning
            lines.append(
                "This fits because I see these symptoms connecting to "
                + primary
                + ": "
                + matched
                + "."
            )
            if missing != "none":
                lines.append(
                    "I usually also expect these symptoms in "
                    + primary
                    + ": "
                    + missing
                    + ". You did not mention them, so this is "
                    + confidence
                    + " rather than a certain conclusion."
                )
            else:
                lines.append(
                    "You mentioned most of the common symptoms I store for this condition."
                )

            lines.append(
                "Inside this project the overall match is "
                + confidence
                + " (internal score "
                + str(score)
                + ")."
            )

            # gentle suggestions
            lines.append("")
            lines.append("Some general self-care ideas you can discuss with a professional and consider:")
            for step in info["treatments"]:
                lines.append("- " + step)

            # other candidates
            others = [d for d in best_diseases if d != primary]
            if others:
                lines.append("")
                lines.append(
                    "I also see these conditions as possible but less likely from the current information: "
                    + ", ".join(others)
                    + "."
                )

            # disclaimer
            lines.append("")
            lines.append(
                "Please remember: this is only a small logical AI project running offline. "
                "It cannot give real medical diagnoses. If your symptoms are strong, last many days, "
                "or you feel worried, you should contact a doctor or visit a hospital."
            )

            ai_text = "\n".join(lines)

        chat.append({"sender": "ai", "text": ai_text})

        # reset state
        session["awaiting_more"] = False
        session["pending_symptoms"] = []
        session["chat"] = chat

        return redirect(url_for("index"))

    return render_template("index.html", chat=chat, symptoms=all_symptoms)


@app.route("/reset")
def reset():
    session.clear()
    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run(debug=True)
