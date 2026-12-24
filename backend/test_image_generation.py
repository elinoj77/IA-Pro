import base64
import httpx
import subprocess
from pathlib import Path
from datetime import datetime

API_URL = "http://127.0.0.1:8000/generate-image"

DEFAULT_PROMPT = (
    "Une photographie photoréaliste d'un magnifique paysage de Madagascar "
    "au coucher du soleil, avec des baobabs majestueux, une allée de terre "
    "rouge, un ciel orange et doré, une lumière naturelle cinématographique, "
    "des détails extrêmement précis, une qualité photographique professionnelle, "
    "une composition harmonieuse, format paysage."
)

def main():
    print("=" * 55)
    print("       IA PRO - TEST DE GÉNÉRATION D'IMAGES")
    print("=" * 55)

    prompt = input("\nDescription de l'image (Entrée = prompt de test) : ").strip()
    if not prompt:
        prompt = DEFAULT_PROMPT

    print("\nEnvoi de la demande à IA Pro...")
    print("La génération peut prendre un peu de temps.")

    try:
        response = httpx.post(
            API_URL,
            json={"prompt": prompt},
            timeout=240
        )

        print(f"\nStatut HTTP : {response.status_code}")

        if response.status_code != 200:
            try:
                print("Erreur :", response.json().get("detail", response.text))
            except ValueError:
                print("Erreur :", response.text)
            return

        data = response.json()

        if data.get("success") is not True:
            print("La génération n'a pas abouti.")
            return

        image_base64 = data.get("image_base64")
        if not isinstance(image_base64, str) or not image_base64:
            print("Erreur : aucune image reçue.")
            return

        image_bytes = base64.b64decode(image_base64, validate=True)

        if image_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
            extension, mime = ".png", "image/png"
        elif image_bytes.startswith(b"\xff\xd8\xff"):
            extension, mime = ".jpg", "image/jpeg"
        elif image_bytes[:4] == b"RIFF" and image_bytes[8:12] == b"WEBP":
            extension, mime = ".webp", "image/webp"
        else:
            print("Format d'image non reconnu.")
            print("Signature :", image_bytes[:16].hex())
            return

        folder = Path.home() / "storage" / "pictures" / "IA-Pro"
        folder.mkdir(parents=True, exist_ok=True)

        filename = "ia_pro_image_" + datetime.now().strftime("%Y%m%d_%H%M%S") + extension
        image_path = folder / filename
        image_path.write_bytes(image_bytes)

        print("\n" + "=" * 55)
        print("GÉNÉRATION RÉUSSIE !")
        print("=" * 55)
        print("Fichier :", image_path)
        print("Format  :", mime)
        print("Taille  :", f"{len(image_bytes) / 1024:.1f} Ko")
        print("\nOuverture de l'image sur Android...")

        try:
            subprocess.run(["termux-open", str(image_path)], check=True)
        except (FileNotFoundError, subprocess.CalledProcessError):
            print("Image enregistrée. Ouvre-la depuis ta galerie.")

    except httpx.TimeoutException:
        print("\nDélai dépassé : le serveur ou le fournisseur met trop de temps.")
    except httpx.RequestError as error:
        print("\nImpossible de contacter IA Pro :", error)
    except (ValueError, KeyError) as error:
        print("\nRéponse invalide :", error)


if __name__ == "__main__":
    main()
