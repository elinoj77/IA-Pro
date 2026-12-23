from fastapi import FastAPI
from pydantic import BaseModel, Field, field_validator

app = FastAPI(
    title="IA Pro API",
    description="Backend officiel de l'application IA Pro.",
    version="1.0.26",
)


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


@app.post("/chat", response_model=ChatResponse, tags=["Chat"])
async def chat(request: ChatRequest):
    return ChatResponse(
        success=True,
        reply=(
            "Ton message a bien été reçu par le backend IA Pro. "
            "Le moteur d'intelligence artificielle sera connecté "
            "dans une prochaine étape."
        ),
        received_message=request.message,
    )
