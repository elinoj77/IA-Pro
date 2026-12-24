
from abc import ABC, abstractmethod


class BaseEngine(ABC):
    """Interface commune des moteurs textuels IA Pro."""

    name: str = "base"

    @abstractmethod
    async def generate(self, message: str) -> str:
        """Génère une réponse à partir d'un message."""
        raise NotImplementedError


class BaseVisionEngine(ABC):
    """Interface commune des moteurs de vision IA Pro."""

    name: str = "vision"

    @abstractmethod
    async def analyze_image(
        self,
        image_base64: str,
        mime_type: str,
        prompt: str,
    ) -> str:
        """Analyse une image et répond à une question."""
        raise NotImplementedError
