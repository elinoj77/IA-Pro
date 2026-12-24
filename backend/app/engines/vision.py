
import base64
import binascii

import httpx

from app.core.config import settings
from app.engines.base import BaseVisionEngine


class GroqVisionEngine(BaseVisionEngine):
    """Moteur de vision distant utilisant l'API Groq."""

    name = "vision"

    API_URL = "https://api.groq.com/openai/v1/chat/completions"

    SUPPORTED_MIME_TYPES = {
        "image/jpeg",
        "image/png",
        "image/webp",
    }

    MAX_IMAGE_SIZE = 20 * 1024 * 1024

    SYSTEM_PROMPT = """
Tu es IA Pro, un assistant intelligent et multilingue
capable de comprendre et d'analyser des images.

Langues principales :
- Malagasy (malgache)
- Français
- English

Règles :
1. Analyse attentivement le contenu de l'image.
2. Réponds dans la langue utilisée par l'utilisateur.
3. Décris uniquement les éléments réellement visibles.
4. Ne fabrique jamais de texte, de détails ou d'informations.
5. Si un texte est illisible, signale-le clairement.
6. Pour les documents, distingue le texte lisible
   des parties incertaines.
7. Signale toute incertitude.
8. Respecte la vie privée et la confidentialité.
"""

    async def analyze_image(
        self,
        image_base64: str,
        mime_type: str,
        prompt: str,
    ) -> str:

        api_key = settings.GROQ_API_KEY

        if not api_key:
            raise RuntimeError(
                "La clé API Groq n'est pas configurée sur le serveur."
            )

        if mime_type not in self.SUPPORTED_MIME_TYPES:
            raise ValueError(
                "Format non pris en charge. "
                "Utilise JPEG, PNG ou WebP."
            )

        if not isinstance(image_base64, str) or not image_base64.strip():
            raise ValueError("L'image fournie est vide ou invalide.")

        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("La question sur l'image est obligatoire.")

        if len(prompt) > 10000:
            raise ValueError("La question dépasse la limite autorisée.")

        encoded = image_base64.strip()

        if encoded.startswith("data:"):
            raise ValueError(
                "Fournis uniquement le contenu Base64, sans préfixe data URL."
            )

        max_encoded_size = 4 * ((self.MAX_IMAGE_SIZE + 2) // 3)

        if len(encoded) > max_encoded_size:
            raise ValueError("L'image dépasse la limite de 20 Mo.")

        try:
            image_bytes = base64.b64decode(
                encoded,
                validate=True,
            )
        except (binascii.Error, ValueError) as exc:
            raise ValueError(
                "Le contenu Base64 de l'image est invalide."
            ) from exc

        if not image_bytes:
            raise ValueError("L'image fournie est vide.")

        if len(image_bytes) > self.MAX_IMAGE_SIZE:
            raise ValueError("L'image dépasse la limite de 20 Mo.")

        payload = {
            "model": settings.GROQ_VISION_MODEL,
            "messages": [
                {
                    "role": "system",
                    "content": self.SYSTEM_PROMPT,
                },
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": prompt.strip(),
                        },
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": (
                                    f"data:{mime_type};base64,{encoded}"
                                )
                            },
                        },
                    ],
                },
            ],
            "temperature": 0.3,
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
                    "Le modèle de vision a renvoyé une réponse vide."
                )

            return reply.strip()

        except httpx.TimeoutException as exc:
            raise RuntimeError(
                "L'analyse de l'image a dépassé le délai autorisé."
            ) from exc

        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code

            if status == 401:
                detail = "Clé API Groq invalide ou non autorisée."
            elif status == 429:
                detail = "Limite de requêtes Groq atteinte."
            elif status == 413:
                detail = "L'image envoyée est trop volumineuse."
            elif status == 503:
                detail = "Le service Groq est temporairement indisponible."
            else:
                detail = f"Erreur du service Groq (HTTP {status})."

            raise RuntimeError(detail) from exc

        except httpx.RequestError as exc:
            raise RuntimeError(
                "Impossible de joindre Groq. Vérifie la connexion Internet."
            ) from exc

        except (KeyError, IndexError, TypeError, binascii.Error) as exc:
            raise RuntimeError(
                "Réponse du moteur de vision invalide ou inattendue."
            ) from exc
