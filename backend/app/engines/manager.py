
from app.engines.base import BaseEngine, BaseVisionEngine
from app.engines.conversation import GroqConversationEngine
from app.engines.vision import GroqVisionEngine
from app.engines.image_generation import CloudflareImageGenerationEngine


class EngineManager:
    """Enregistre et coordonne les moteurs IA Pro."""

    def __init__(self):
        self.engines: dict[str, BaseEngine] = {}
        self.vision_engines: dict[str, BaseVisionEngine] = {}
        self.image_engines: dict[str, CloudflareImageGenerationEngine] = {}

        # Enregistrement des moteurs conversationnels.
        self.register(GroqConversationEngine())

        # Enregistrement du moteur de vision.
        self.register_vision(GroqVisionEngine())

        # Enregistrement du moteur de génération d'images.
        self.register_image(CloudflareImageGenerationEngine())

    def register(self, engine: BaseEngine) -> None:
        """Enregistre un moteur conversationnel."""
        self.engines[engine.name] = engine

    def register_vision(self, engine: BaseVisionEngine) -> None:
        """Enregistre un moteur de vision."""
        self.vision_engines[engine.name] = engine

    def register_image(
        self,
        engine: CloudflareImageGenerationEngine,
    ) -> None:
        """Enregistre un moteur de génération d'images."""
        self.image_engines[engine.name] = engine

    def get_engine(self, name: str) -> BaseEngine:
        """Récupère un moteur conversationnel."""
        if name not in self.engines:
            raise ValueError(f"Moteur inconnu : {name}")

        return self.engines[name]

    def get_vision_engine(self, name: str) -> BaseVisionEngine:
        """Récupère un moteur de vision."""
        if name not in self.vision_engines:
            raise ValueError(f"Moteur inconnu : {name}")

        return self.vision_engines[name]

    def get_image_engine(
        self,
        name: str = "cloudflare_image",
    ) -> CloudflareImageGenerationEngine:
        """Récupère un moteur de génération d'images."""
        if name not in self.image_engines:
            raise ValueError(f"Moteur inconnu : {name}")

        return self.image_engines[name]

    async def generate(self, message: str, history=None) -> str:
        """Génère une réponse en tenant compte de l'historique fourni."""
        engine = self.get_engine("conversation")
        return await engine.generate(message, history=history)

    async def analyze_image(
        self,
        image_base64: str,
        mime_type: str,
        prompt: str,
    ) -> str:
        """Analyse une image avec le moteur de vision."""
        engine = self.get_vision_engine("vision")

        return await engine.analyze_image(
            image_base64=image_base64,
            mime_type=mime_type,
            prompt=prompt,
        )

    async def generate_image(self, prompt: str) -> str:
        """Génère une image à partir d'une description."""
        engine = self.get_image_engine("cloudflare_image")
        return await engine.generate_image(prompt)

    def list_engines(self) -> list[str]:
        """Retourne tous les moteurs enregistrés."""
        return (
            list(self.engines.keys())
            + list(self.vision_engines.keys())
            + list(self.image_engines.keys())
        )


engine_manager = EngineManager()
