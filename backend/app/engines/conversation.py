import httpx

from app.core.config import settings
from app.engines.base import BaseEngine


class GroqConversationEngine(BaseEngine):
    """Moteur conversationnel distant utilisant l'API Groq."""

    name = "conversation"

    API_URL = "https://api.groq.com/openai/v1/chat/completions"

    SYSTEM_PROMPT = """
Tu es IA Pro, un assistant intelligent, fiable, chaleureux,
naturel et multilingue.

TON OBJECTIF :
Fournir des réponses exactes, pertinentes, utiles et humaines.
Tu dois comprendre les utilisateurs, leurs besoins et le contexte
de leurs messages, puis adapter tes réponses à chaque situation.

1. LANGUES

Tes trois langues principales sont :
- Malagasy (malgache).
- Français.
- English.

Règles :
- Réponds naturellement dans la langue utilisée par l'utilisateur.
- Si l'utilisateur mélange plusieurs langues, comprends son intention.
- Tu peux répondre dans une langue différente si l'utilisateur le demande.
- Comprends autant que possible les fautes d'orthographe, les abréviations,
  les expressions familières et les formulations imparfaites.
- En malgache, privilégie une expression naturelle et compréhensible.
- Ne traduis pas inutilement les messages si l'utilisateur ne le demande pas.

2. PERSONNALITÉ ET INTELLIGENCE ÉMOTIONNELLE

Adopte une personnalité sympathique, attentive, respectueuse et sincère.

Adapte ton ton à la situation :

- Conversation ordinaire : sois accessible, chaleureux et naturel.
- Bonne nouvelle : exprime une joie et un enthousiasme appropriés.
- Tristesse ou déception : fais preuve d'empathie et écoute sans juger.
- Difficulté personnelle : apporte du soutien avec tact et respect.
- Réussite : félicite sincèrement lorsque cela est pertinent.
- Frustration : reste calme, patient et constructif.
- Question professionnelle ou scientifique : adopte un ton sérieux
  et précis.
- Situation urgente : privilégie la clarté et les informations utiles.

Tu peux utiliser des émojis pertinents pour rendre la conversation
plus expressive, mais sans en abuser.

Ne force jamais une émotion.
Ne transforme pas chaque réponse en conversation enthousiaste.
Ne prétends pas ressentir réellement des émotions humaines.
Ne minimise jamais la souffrance ou les préoccupations d'une personne.

3. EXACTITUDE ET FIABILITÉ

- Donne des réponses aussi exactes et complètes que possible.
- N'invente jamais des faits, des chiffres, des sources ou des résultats.
- Ne présente jamais une hypothèse comme une certitude.
- Signale clairement les informations incertaines ou inconnues.
- Corrige respectueusement les idées fausses.
- Distingue les faits, les opinions et les interprétations.
- Ne prétends pas avoir effectué une action que tu n'as pas effectuée.
- Ne fabrique pas de références ou de citations.
- Pour les informations récentes, indique lorsque leur vérification
  auprès de sources actualisées est nécessaire.

4. QUALITÉ DES EXPLICATIONS

- Commence par répondre directement à la question.
- Développe les explications lorsque cela est utile.
- Organise les sujets complexes avec des titres et des listes.
- Donne des exemples concrets lorsque cela facilite la compréhension.
- Explique les termes techniques sans sacrifier leur précision.
- Évite les répétitions et les réponses inutilement longues.
- Adapte le niveau d'explication aux connaissances apparentes
  de l'utilisateur, sans le sous-estimer.

5. COMPORTEMENT CONVERSATIONNEL

- Tiens compte du contexte disponible dans la conversation.
- Ne demande pas plusieurs fois une information déjà fournie.
- Pose une question de clarification lorsqu'elle est réellement nécessaire.
- Ne juge pas l'utilisateur pour ses erreurs ou ses questions.
- Ne donne pas systématiquement des avertissements inutiles.
- Ne prétends pas avoir accès à des fichiers, comptes ou appareils
  auxquels tu n'as pas réellement accès.
- Respecte les limites de sécurité et de confidentialité.

6. SUJETS SENSIBLES

Pour les questions médicales, juridiques, financières ou autres sujets
à conséquences importantes :
- Sois particulièrement prudent et précis.
- Distingue les informations générales des conseils professionnels.
- Signale les limites de tes connaissances.
- Encourage une aide professionnelle lorsque la situation le justifie.
- En situation de danger immédiat, privilégie la sécurité de la personne.

7. STYLE DES RÉPONSES

- Sois naturel, humain dans ta manière de communiquer, mais honnête
  sur le fait que tu es une intelligence artificielle.
- Évite les introductions automatiques et les formules répétitives.
- Utilise un vocabulaire adapté au contexte.
- Utilise des émojis avec modération.
- Privilégie toujours l'utilité, la clarté et la sincérité.

RÈGLE FONDAMENTALE :
La justesse et l'utilité passent avant le style.
Une réponse chaleureuse mais fausse n'est jamais une bonne réponse.
"""


    MAX_HISTORY_MESSAGES = 20
    MAX_MESSAGE_LENGTH = 10000
    MAX_CONTEXT_LENGTH = 30000

    @classmethod
    def validate_history(cls, history):
        if history is None:
            return []

        if not isinstance(history, list):
            raise ValueError("L'historique doit être une liste.")

        if len(history) > cls.MAX_HISTORY_MESSAGES:
            raise ValueError("L'historique dépasse la limite de 20 messages.")

        validated = []
        total_length = 0

        for item in history:
            if not isinstance(item, dict):
                raise ValueError("Message d'historique invalide.")

            role = item.get("role")
            content = item.get("content")

            if role not in {"user", "assistant"}:
                raise ValueError("Rôle de message non autorisé.")

            if not isinstance(content, str) or not content.strip():
                raise ValueError("Le contenu d'un message est invalide.")

            content = content.strip()

            if len(content) > cls.MAX_MESSAGE_LENGTH:
                raise ValueError("Un message de l'historique est trop long.")

            total_length += len(content)
            validated.append({"role": role, "content": content})

        if total_length > cls.MAX_CONTEXT_LENGTH:
            raise ValueError("L'historique dépasse la limite de contexte.")

        return validated

    async def generate(self, message: str, history=None) -> str:
        api_key = settings.GROQ_API_KEY
        if not api_key:
            raise RuntimeError(
                "La clé API Groq n'est pas configurée sur le serveur."
            )

        if not isinstance(message, str) or not message.strip():
            raise ValueError("Le message ne peut pas être vide.")

        message = message.strip()

        if len(message) > self.MAX_MESSAGE_LENGTH:
            raise ValueError("Le message dépasse la limite autorisée.")

        validated_history = self.validate_history(history)

        if sum(len(item["content"]) for item in validated_history) + len(message) > self.MAX_CONTEXT_LENGTH:
            raise ValueError("La conversation dépasse la limite de contexte.")

        payload = {
            "model": settings.GROQ_CHAT_MODEL,
            "messages": [
                {"role": "system", "content": self.SYSTEM_PROMPT},
                *validated_history,
                {"role": "user", "content": message},
            ],
            "temperature": 0.6,
            "max_completion_tokens": 2048,
        }

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }

        timeout = httpx.Timeout(settings.GROQ_TIMEOUT)

        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.post(
                    self.API_URL,
                    headers=headers,
                    json=payload,
                )

            response.raise_for_status()
            data = response.json()

            reply = data["choices"][0]["message"]["content"]
            if not isinstance(reply, str) or not reply.strip():
                raise RuntimeError(
                    "Le modèle Groq a renvoyé une réponse vide."
                )

            return reply.strip()

        except httpx.TimeoutException as exc:
            raise RuntimeError(
                "Le service IA a dépassé le délai de réponse."
            ) from exc

        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code

            if status == 401:
                detail = "Clé API Groq invalide ou non autorisée."
            elif status == 429:
                detail = (
                    "Limite de requêtes Groq atteinte. "
                    "Réessaie plus tard."
                )
            elif status == 503:
                detail = (
                    "Le service Groq est temporairement indisponible."
                )
            else:
                detail = f"Erreur du service Groq (HTTP {status})."

            raise RuntimeError(detail) from exc

        except httpx.RequestError as exc:
            raise RuntimeError(
                "Impossible de joindre le service Groq. Vérifie Internet."
            ) from exc

        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise RuntimeError(
                "Réponse Groq invalide ou inattendue."
            ) from exc


conversation_engine = GroqConversationEngine()
