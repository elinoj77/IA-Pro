import re
from collections import Counter


class LanguageEngine:
    """Détection initiale du français, du malgache et de l'anglais."""

    WORDS = {
        "fr": {
            "bonjour", "salut", "merci", "comment", "pourquoi",
            "comment", "je", "tu", "vous", "nous", "une", "des",
            "les", "pour", "avec", "mais", "est", "suis", "pas",
            "dans", "mon", "ma", "votre", "réponse", "aide",
            "bonjour", "français", "quelle", "quel", "comment",
        },
        "mg": {
            "salama", "misaotra", "azafady", "aho", "ianao",
            "izaho", "izahay", "isika", "izy", "tsy", "ve",
            "inona", "ahoana", "ary", "dia", "fa", "mba",
            "tsara", "andro", "eny", "tsia", "malagasy",
            "manao", "ahoana", "te", "hianatra", "ianareo",
        },
        "en": {
            "hello", "hi", "thanks", "please", "what", "why",
            "how", "where", "when", "who", "the", "and",
            "you", "your", "are", "is", "was", "were",
            "this", "that", "with", "from", "help", "learn",
            "english", "good", "morning",
        },
    }

    SUPPORTED = ("fr", "mg", "en")

    def detect(self, text: str, preferred_language: str | None = None):
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Le texte à analyser ne peut pas être vide.")

        if preferred_language is not None:
            preferred_language = preferred_language.lower().strip()
            if preferred_language not in self.SUPPORTED:
                raise ValueError("Langue préférée non prise en charge.")

        words = re.findall(r"[a-zàâäéèêëïîôöùûüÿç'-]+", text.lower())

        scores = {
            language: sum(word in vocabulary for word in words)
            for language, vocabulary in self.WORDS.items()
        }

        ranked = sorted(scores.items(), key=lambda item: item[1], reverse=True)
        best_language, best_score = ranked[0]
        second_score = ranked[1][1]

        if best_score == 0:
            detected = "unknown"
            confidence = 0.0
        elif (
            scores["mg"] >= 1
            and scores["fr"] >= 1
            and scores["mg"] + scores["fr"] >= 3
        ):
            detected = "mixed"
            confidence = 0.7
        else:
            detected = best_language
            confidence = round(
                best_score / max(1, best_score + second_score), 2
            )

        return {
            "detected_language": detected,
            "response_language": preferred_language or (
                best_language if detected == "mixed" else detected
            ),
            "confidence": confidence,
            "scores": scores,
        }


language_engine = LanguageEngine()
