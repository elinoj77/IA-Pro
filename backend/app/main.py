from fastapi import FastAPI

app = FastAPI(
    title="IA Pro API",
    description="Backend officiel de l'application IA Pro.",
    version="1.0.26",
)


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
