
import base64

from fastapi import FastAPI, HTTPException, Depends
from uuid import UUID
from datetime import datetime, timezone
from app.core.supabase import supabase, SupabaseError
from app.core.auth import get_current_user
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
    conversation_id: UUID | None = None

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
    conversation_id: UUID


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


async def enforce_ai_rate_limit(
    current_user: dict,
    operation: str,
) -> None:
    """Réserve une requête IA dans Supabase avant son exécution."""

    access_token = current_user.get("access_token")

    if not isinstance(access_token, str) or not access_token.strip():
        raise HTTPException(
            status_code=401,
            detail="Session utilisateur invalide.",
        )

    try:
        reservation = await supabase.call_rpc(
            "reserve_ai_request",
            access_token,
            operation=operation,
        )
    except SupabaseError as exc:
        raise HTTPException(
            status_code=503,
            detail="Protection temporairement indisponible. Réessaie.",
        ) from exc

    if not reservation["allowed"]:
        retry_after = max(1, reservation["retry_after_seconds"])
        raise HTTPException(
            status_code=429,
            detail="Limite temporaire atteinte. Réessaie dans quelques instants.",
            headers={"Retry-After": str(retry_after)},
        )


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
# ROUTES : HISTORIQUE DES CONVERSATIONS
# ============================================================

@app.get("/conversations", tags=["Chat"])
async def list_conversations(
    limit: int = 20,
    offset: int = 0,
    current_user: dict = Depends(get_current_user),
):
    if not 1 <= limit <= 100 or offset < 0:
        raise HTTPException(
            status_code=422,
            detail="Paramètres de pagination invalides.",
        )

    user_id = current_user["id"]
    access_token = current_user.get("access_token")

    if not access_token:
        raise HTTPException(status_code=401, detail="Session invalide.")

    try:
        conversations = await supabase.select(
            "conversations",
            access_token,
            {
                "select": "id,title,created_at,updated_at",
                "user_id": f"eq.{user_id}",
                "order": "updated_at.desc",
                "limit": str(limit),
                "offset": str(offset),
            },
        )

        if not isinstance(conversations, list):
            raise SupabaseError("Format de conversations invalide.")

        return {
            "success": True,
            "conversations": conversations,
            "limit": limit,
            "offset": offset,
        }

    except SupabaseError as exc:
        raise HTTPException(
            status_code=503,
            detail="Impossible de récupérer les conversations.",
        ) from exc


@app.get(
    "/conversations/{conversation_id}/messages",
    tags=["Chat"],
)
async def get_conversation_messages(
    conversation_id: UUID,
    limit: int = 50,
    offset: int = 0,
    current_user: dict = Depends(get_current_user),
):
    if not 1 <= limit <= 100 or offset < 0:
        raise HTTPException(
            status_code=422,
            detail="Paramètres de pagination invalides.",
        )

    user_id = current_user["id"]
    access_token = current_user.get("access_token")

    if not access_token:
        raise HTTPException(status_code=401, detail="Session invalide.")

    try:
        conversation = await supabase.select(
            "conversations",
            access_token,
            {
                "select": "id",
                "id": f"eq.{conversation_id}",
                "user_id": f"eq.{user_id}",
                "limit": "1",
            },
        )

        if not isinstance(conversation, list) or not conversation:
            raise HTTPException(
                status_code=404,
                detail="Conversation introuvable.",
            )

        messages = await supabase.select(
            "messages",
            access_token,
            {
                "select": "id,conversation_id,role,content,created_at",
                "conversation_id": f"eq.{conversation_id}",
                "user_id": f"eq.{user_id}",
                "order": "created_at.asc,id.asc",
                "limit": str(limit),
                "offset": str(offset),
            },
        )

        if not isinstance(messages, list):
            raise SupabaseError("Format de messages invalide.")

        return {
            "success": True,
            "conversation_id": str(conversation_id),
            "messages": messages,
            "limit": limit,
            "offset": offset,
        }

    except HTTPException:
        raise

    except SupabaseError as exc:
        raise HTTPException(
            status_code=503,
            detail="Impossible de récupérer les messages.",
        ) from exc

# ============================================================
# ROUTE : CONVERSATION
# ============================================================

@app.post(
    "/chat",
    response_model=ChatResponse,
    tags=["Chat"],
)
async def chat(
    request: ChatRequest,
    current_user: dict = Depends(get_current_user),
):
    user_id = current_user["id"]
    access_token = current_user.get("access_token")

    if not access_token:
        raise HTTPException(
            status_code=401,
            detail="Session utilisateur invalide.",
        )

    now = datetime.now(timezone.utc).isoformat()

    # Créer une conversation ou vérifier qu'elle appartient à l'utilisateur.
    try:
        if request.conversation_id is None:
            created = await supabase.insert(
                "conversations",
                access_token,
                {
                    "user_id": user_id,
                    "title": request.message[:120],
                    "updated_at": now,
                },
            )

            if not isinstance(created, list) or not created:
                raise SupabaseError(
                    "La création de la conversation a échoué."
                )

            conversation_id = UUID(str(created[0]["id"]))

        else:
            conversation_id = request.conversation_id

            existing = await supabase.select(
                "conversations",
                access_token,
                {
                    "select": "id",
                    "id": f"eq.{conversation_id}",
                    "user_id": f"eq.{user_id}",
                    "limit": "1",
                },
            )

            if not isinstance(existing, list) or not existing:
                raise HTTPException(
                    status_code=404,
                    detail="Conversation introuvable.",
                )

        # Charger les 20 derniers messages, du plus ancien au plus récent.
        stored_history = await supabase.select(
            "messages",
            access_token,
            {
                "select": "role,content",
                "conversation_id": f"eq.{conversation_id}",
                "user_id": f"eq.{user_id}",
                "order": "created_at.desc",
                "limit": "20",
            },
        )

        if not isinstance(stored_history, list):
            raise SupabaseError("Historique Supabase invalide.")

        history = [
            {"role": item["role"], "content": item["content"]}
            for item in reversed(stored_history)
        ]

        # Enregistrer le message utilisateur avant d'appeler Groq.
        await supabase.insert(
            "messages",
            access_token,
            {
                "conversation_id": str(conversation_id),
                "user_id": user_id,
                "role": "user",
                "content": request.message,
            },
        )

        await supabase.update(
            "conversations",
            access_token,
            {"id": f"eq.{conversation_id}"},
            {"updated_at": now},
        )

    except HTTPException:
        raise

    except (SupabaseError, KeyError, ValueError) as exc:
        raise HTTPException(
            status_code=503,
            detail="Impossible de préparer la conversation. Réessaie.",
        ) from exc

    # Générer la réponse avec le contexte précédent.
    try:
        reply = await engine_manager.generate(
            request.message,
            history=history,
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

    # Enregistrer la réponse de l'assistant.
    try:
        await supabase.insert(
            "messages",
            access_token,
            {
                "conversation_id": str(conversation_id),
                "user_id": user_id,
                "role": "assistant",
                "content": reply,
            },
        )

        await supabase.update(
            "conversations",
            access_token,
            {"id": f"eq.{conversation_id}"},
            {"updated_at": datetime.now(timezone.utc).isoformat()},
        )

    except SupabaseError as exc:
        raise HTTPException(
            status_code=503,
            detail="La réponse IA n'a pas pu être sauvegardée.",
        ) from exc

    return ChatResponse(
        success=True,
        reply=reply,
        received_message=request.message,
        conversation_id=conversation_id,
    )


# ============================================================
# ROUTE : ANALYSE D'IMAGES
# ============================================================

@app.post(
    "/vision",
    response_model=VisionResponse,
    tags=["Vision"],
)
async def analyze_image(request: VisionRequest, current_user: dict = Depends(get_current_user)):
    await enforce_ai_rate_limit(current_user, "vision")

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
async def generate_image(request: ImageGenerationRequest, current_user: dict = Depends(get_current_user)):
    await enforce_ai_rate_limit(current_user, "image_generation")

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
