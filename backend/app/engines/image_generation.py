import base64
import io
import warnings

import httpx
from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.config import settings


MAX_IMAGE_BYTES = 15 * 1024 * 1024
MAX_IMAGE_PIXELS = 20_000_000


class CloudflareImageGenerationEngine:
    """Moteur de génération d'images avec Cloudflare Workers AI."""

    name = "cloudflare_image"

    def __init__(self):
        self.account_id = settings.CLOUDFLARE_ACCOUNT_ID
        self.api_token = settings.CLOUDFLARE_API_TOKEN
        self.model = settings.CLOUDFLARE_IMAGE_MODEL
        self.timeout = settings.CLOUDFLARE_TIMEOUT

    @staticmethod
    def _normalize_image(image_base64: str) -> str:
        """Convertit une image reçue en JPEG standard encodé en Base64."""

        try:
            image_bytes = base64.b64decode(
                image_base64,
                validate=True,
            )
        except (ValueError, TypeError) as exc:
            raise RuntimeError(
                "L'image reçue est invalide."
            ) from exc

        if not image_bytes:
            raise RuntimeError("L'image générée est vide.")

        if len(image_bytes) > MAX_IMAGE_BYTES:
            raise RuntimeError(
                "L'image reçue dépasse la taille maximale autorisée."
            )

        try:
            with warnings.catch_warnings():
                warnings.simplefilter(
                    "error",
                    Image.DecompressionBombWarning,
                )

                with Image.open(io.BytesIO(image_bytes)) as source:
                    if source.format not in ("JPEG", "PNG", "WEBP"):
                        raise RuntimeError(
                            "Le format de l'image reçue n'est pas accepté."
                        )

                    if (
                        source.width <= 0
                        or source.height <= 0
                        or source.width * source.height > MAX_IMAGE_PIXELS
                    ):
                        raise RuntimeError(
                            "Les dimensions de l'image sont trop importantes."
                        )

                    source.load()
                    image = ImageOps.exif_transpose(source)
                    image = image.convert("RGB")

                    output = io.BytesIO()
                    image.save(
                        output,
                        format="JPEG",
                        quality=92,
                        optimize=True,
                        progressive=False,
                        subsampling=0,
                    )

                    jpeg_bytes = output.getvalue()

            if not jpeg_bytes:
                raise RuntimeError(
                    "La conversion JPEG a produit une image vide."
                )

            return base64.b64encode(jpeg_bytes).decode("ascii")

        except RuntimeError:
            raise
        except (
            UnidentifiedImageError,
            OSError,
            ValueError,
            Image.DecompressionBombError,
            Image.DecompressionBombWarning,
        ) as exc:
            raise RuntimeError(
                "Impossible de lire ou convertir l'image générée."
            ) from exc

    async def generate_image(self, prompt: str) -> str:
        """Génère une image et retourne un JPEG standard en Base64."""

        prompt = prompt.strip()

        if not prompt:
            raise ValueError("La description de l'image est vide.")

        if len(prompt) > 2048:
            raise ValueError(
                "La description ne doit pas dépasser 2048 caractères."
            )

        if not self.account_id or not self.api_token:
            raise RuntimeError(
                "La configuration Cloudflare est incomplète."
            )

        url = (
            "https://api.cloudflare.com/client/v4/accounts/"
            f"{self.account_id}/ai/run/{self.model}"
        )

        headers = {
            "Authorization": f"Bearer {self.api_token}",
            "Content-Type": "application/json",
        }

        try:
            async with httpx.AsyncClient(
                timeout=self.timeout
            ) as client:
                response = await client.post(
                    url,
                    headers=headers,
                    json={"prompt": prompt},
                )

            if response.status_code == 401:
                raise RuntimeError(
                    "Authentification Cloudflare refusée. "
                    "Vérifie le jeton API."
                )

            if response.status_code == 403:
                raise RuntimeError(
                    "Accès Cloudflare refusé. "
                    "Vérifie les permissions du jeton."
                )

            if response.status_code == 429:
                raise RuntimeError(
                    "Limite de requêtes Cloudflare atteinte. "
                    "Réessaie plus tard."
                )

            if response.status_code == 400:
                raise RuntimeError(
                    "Cloudflare a refusé la demande. "
                    "Vérifie la description de l'image."
                )

            response.raise_for_status()

            try:
                data = response.json()
            except ValueError as exc:
                raise RuntimeError(
                    "Réponse JSON Cloudflare invalide."
                ) from exc

            if not data.get("success"):
                errors = data.get("errors", [])
                message = (
                    errors[0].get("message", "Erreur inconnue.")
                    if errors and isinstance(errors[0], dict)
                    else "Erreur inconnue."
                )
                raise RuntimeError(
                    f"Échec de génération Cloudflare : {message}"
                )

            result = data.get("result") or {}
            image_base64 = result.get("image")

            if not isinstance(image_base64, str) or not image_base64:
                raise RuntimeError(
                    "Cloudflare n'a retourné aucune image."
                )

            return self._normalize_image(image_base64)

        except httpx.TimeoutException as exc:
            raise RuntimeError(
                "Délai dépassé lors de la génération de l'image."
            ) from exc

        except httpx.HTTPStatusError as exc:
            raise RuntimeError(
                f"Erreur HTTP Cloudflare : {exc.response.status_code}."
            ) from exc

        except httpx.RequestError as exc:
            raise RuntimeError(
                "Impossible de contacter Cloudflare. "
                "Vérifie ta connexion Internet."
            ) from exc


image_generation_engine = CloudflareImageGenerationEngine()
