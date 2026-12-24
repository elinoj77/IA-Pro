
import base64
import json
import subprocess
import urllib.request
import urllib.error
from pathlib import Path

API_URL = "http://127.0.0.1:8000/vision"
IMAGE_PATH = Path(__file__).parent / "data" / "selected_image"
MAX_IMAGE_SIZE = 14 * 1024 * 1024


def choisir_image():
    print("\n===== IA PRO : SÉLECTION D'IMAGE =====")
    print("Ouverture du sélecteur Android...\n")

    resultat = subprocess.run(
        ["termux-storage-get", str(IMAGE_PATH)],
        check=False
    )

    if resultat.returncode != 0:
        raise RuntimeError("La sélection de l'image a échoué.")

    if not IMAGE_PATH.exists() or IMAGE_PATH.stat().st_size == 0:
        raise RuntimeError("Aucune image valide n'a été sélectionnée.")

    print("Image récupérée avec succès !")
    print(f"Taille : {IMAGE_PATH.stat().st_size / 1024:.1f} Ko")

    return IMAGE_PATH


def detecter_mime(image):
    if image.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"

    if image.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"

    if (
        image.startswith(b"RIFF")
        and image[8:12] == b"WEBP"
    ):
        return "image/webp"

    raise ValueError("Format non pris en charge. Utilise JPEG, PNG ou WebP.")


def analyser_image(chemin):
    image = chemin.read_bytes()

    if len(image) > MAX_IMAGE_SIZE:
        raise ValueError(
            "Image trop volumineuse. Limite du test : 14 Mo."
        )

    mime_type = detecter_mime(image)
    image_base64 = base64.b64encode(image).decode("ascii")

    print(f"\nFormat détecté : {mime_type}")

    prompt = input(
        "\nQue veux-tu demander à IA Pro sur cette image ?\n> "
    ).strip()

    if not prompt:
        prompt = "Décris précisément cette image."

    donnees = {
        "image_base64": image_base64,
        "mime_type": mime_type,
        "prompt": prompt
    }

    corps = json.dumps(donnees).encode("utf-8")

    requete = urllib.request.Request(
        API_URL,
        data=corps,
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    print("\nAnalyse de l'image par IA Pro en cours...\n")

    with urllib.request.urlopen(requete, timeout=120) as reponse:
        resultat = json.loads(reponse.read().decode("utf-8"))

    if not resultat.get("success"):
        raise RuntimeError("L'analyse n'a pas abouti.")

    print("=" * 45)
    print("          RÉSULTAT DE IA PRO")
    print("=" * 45)
    print(resultat["analysis"])
    print("=" * 45)


if __name__ == "__main__":
    try:
        chemin = choisir_image()
        analyser_image(chemin)

    except urllib.error.HTTPError as erreur:
        print(f"\nErreur HTTP : {erreur.code}")
        print(erreur.read().decode("utf-8", errors="replace"))

    except urllib.error.URLError as erreur:
        print("\nImpossible de contacter le serveur IA Pro.")
        print("Vérifie que le serveur fonctionne dans la première session.")
        print(erreur)

    except Exception as erreur:
        print(f"\nErreur : {erreur}")
