
import base64

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, field_validator

from app.engines.manager import engine_manager


app = FastAPI(
    title="IA Pro API",
    description="Backend officiel de l'application IA Pro.",
    version="1.0.26",
)


# ============================================================
# MODÈLES DE DONNÉES : CONVERSATION
# ============================================================

class ChatRequest(BaseModel):
    message: str = Field(
        min_length=1,
        max_length=10000,
        description="Message envoyé par l'utilisateur",
    )

    @field_validator("message")
    @classmethod
    def validate_message(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("Le message ne peut pas être vide.")

        return value


class ChatResponse(BaseModel):
    success: bool
    reply: str
    received_message: str


# ============================================================
# MODÈLES DE DONNÉES : VISION
# ============================================================

class VisionRequest(BaseModel):
    image_base64: str = Field(
        min_length=1,
        max_length=27962028,
        description="Image encodée en Base64",
    )

    mime_type: str = Field(
        description="Type MIME de l'image",
    )

    prompt: str = Field(
        min_length=1,
        max_length=10000,
        description="Question concernant l'image",
    )

    @field_validator("image_base64")
    @classmethod
    def validate_image_base64(cls, value: str) -> str:
        value = value.strip()

        if not value or value.startswith("data:"):
            raise ValueError(
                "Envoyez uniquement le contenu Base64 de l'image."
            )

        try:
            image_data = base64.b64decode(
                value,
                validate=True,
            )
        except Exception as exc:
            raise ValueError(
                "Le contenu Base64 de l'image est invalide."
            ) from exc

        if not image_data:
            raise ValueError("L'image fournie est vide.")

        if len(image_data) > 20 * 1024 * 1024:
            raise ValueError("L'image dépasse la limite de 20 Mo.")

        return value

    @field_validator("mime_type")
    @classmethod
    def validate_mime_type(cls, value: str) -> str:
        allowed_types = {
            "image/jpeg",
            "image/png",
            "image/webp",
        }

        value = value.strip().lower()

        if value not in allowed_types:
            raise ValueError(
                "Format non pris en charge. "
                "Utilise JPEG, PNG ou WebP."
            )

        return value

    @field_validator("prompt")
    @classmethod
    def validate_prompt(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError(
                "La question sur l'image est obligatoire."
            )

        return value


class VisionResponse(BaseModel):
    success: bool
    analysis: str
    mime_type: str


# ============================================================
# MODÈLES DE DONNÉES : GÉNÉRATION D'IMAGES
# ============================================================

class ImageGenerationRequest(BaseModel):
    prompt: str = Field(
        min_length=1,
        max_length=2048,
        description="Description de l'image à générer",
    )

    @field_validator("prompt")
    @classmethod
    def validate_prompt(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError(
                "La description de l'image est obligatoire."
            )

        return value


class ImageGenerationResponse(BaseModel):
    success: bool
    image_base64: str
    mime_type: str
    model: str


# ============================================================
# ROUTES : SYSTÈME
# ============================================================

@app.get("/")
async def root():
    return {
        "name": "IA Pro",
        "version": "1.0.26",
        "message": "Bienvenue sur IA Pro API",
        "status": "operational",
    }


@app.get("/health", tags=["System"])
async def health():
    return {
        "status": "ok",
        "service": "ia-pro-backend",
        "version": "1.0.26",
    }


@app.get("/engines", tags=["Engines"])
async def list_engines():
    return {
        "success": True,
        "engines": engine_manager.list_engines(),
    }


# ============================================================
# ROUTE : CONVERSATION
# ============================================================

@app.post(
    "/chat",
    response_model=ChatResponse,
    tags=["Chat"],
)
async def chat(request: ChatRequest):
    try:
        reply = await engine_manager.generate(request.message)

    except RuntimeError as exc:
        raise HTTPException(
            status_code=503,
            detail=str(exc),
        ) from exc

    return ChatResponse(
        success=True,
        reply=reply,
        received_message=request.message,
    )


# ============================================================
# ROUTE : ANALYSE D'IMAGES
# ============================================================

@app.post(
    "/vision",
    response_model=VisionResponse,
    tags=["Vision"],
)
async def analyze_image(request: VisionRequest):
    try:
        analysis = await engine_manager.analyze_image(
            image_base64=request.image_base64,
            mime_type=request.mime_type,
            prompt=request.prompt,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except RuntimeError as exc:
        raise HTTPException(
            status_code=503,
            detail=str(exc),
        ) from exc

    return VisionResponse(
        success=True,
        analysis=analysis,
        mime_type=request.mime_type,
    )


# ============================================================
# ROUTE : GÉNÉRATION D'IMAGES
# ============================================================

@app.post(
    "/generate-image",
    response_model=ImageGenerationResponse,
    tags=["Image Generation"],
)
async def generate_image(request: ImageGenerationRequest):
    try:
        image_base64 = await engine_manager.generate_image(
            request.prompt
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except RuntimeError as exc:
        raise HTTPException(
            status_code=503,
            detail=str(exc),
        ) from exc

    return ImageGenerationResponse(
        success=True,
        image_base64=image_base64,
        mime_type="image/jpeg",
        model="@cf/black-forest-labs/flux-1-schnell",
    )
