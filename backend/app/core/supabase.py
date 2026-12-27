import httpx

from app.core.config import settings


class SupabaseError(RuntimeError):
    """Erreur contrôlée lors d'une opération Supabase."""

    def __init__(self, message: str, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code


class SupabaseREST:
    """Client REST Supabase utilisant la session de l'utilisateur."""

    ALLOWED_TABLES = {"conversations", "messages"}
    TIMEOUT = 15.0

    def _headers(self, access_token: str, prefer: str | None = None):
        if not settings.SUPABASE_URL or not settings.SUPABASE_PUBLISHABLE_KEY:
            raise SupabaseError("La configuration Supabase est incomplète.")

        if not isinstance(access_token, str) or not access_token.strip():
            raise SupabaseError("Session utilisateur invalide.")

        headers = {
            "apikey": settings.SUPABASE_PUBLISHABLE_KEY,
            "Authorization": f"Bearer {access_token.strip()}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

        if prefer:
            headers["Prefer"] = prefer

        return headers

    async def request(
        self,
        method: str,
        table: str,
        access_token: str,
        *,
        params: dict | None = None,
        data: dict | list | None = None,
        prefer: str | None = None,
    ):
        if table not in self.ALLOWED_TABLES:
            raise SupabaseError("Table Supabase non autorisée.")

        method = method.upper()
        if method not in {"GET", "POST", "PATCH"}:
            raise SupabaseError("Opération Supabase non autorisée.")

        headers = self._headers(access_token, prefer)
        url = f"{settings.SUPABASE_URL}/rest/v1/{table}"

        try:
            async with httpx.AsyncClient(timeout=self.TIMEOUT) as client:
                response = await client.request(
                    method,
                    url,
                    headers=headers,
                    params=params,
                    json=data,
                )

        except httpx.TimeoutException as exc:
            raise SupabaseError(
                "Le service Supabase ne répond pas."
            ) from exc

        except httpx.RequestError as exc:
            raise SupabaseError(
                "Impossible de contacter Supabase."
            ) from exc

        if response.status_code >= 400:
            if response.status_code in (401, 403):
                message = "Accès Supabase refusé."
            elif response.status_code == 404:
                message = "Ressource Supabase introuvable."
            else:
                message = "Une erreur est survenue lors de l'opération Supabase."

            raise SupabaseError(message, response.status_code)

        if response.status_code == 204 or not response.content:
            return []

        try:
            result = response.json()
        except ValueError as exc:
            raise SupabaseError(
                "Réponse Supabase invalide."
            ) from exc

        if not isinstance(result, (list, dict)):
            raise SupabaseError("Format de réponse Supabase inattendu.")

        return result

    async def select(
        self,
        table: str,
        access_token: str,
        params: dict,
    ):
        return await self.request(
            "GET",
            table,
            access_token,
            params=params,
        )

    async def insert(
        self,
        table: str,
        access_token: str,
        data: dict | list,
    ):
        return await self.request(
            "POST",
            table,
            access_token,
            data=data,
            prefer="return=representation",
        )

    async def update(
        self,
        table: str,
        access_token: str,
        params: dict,
        data: dict,
    ):
        return await self.request(
            "PATCH",
            table,
            access_token,
            params=params,
            data=data,
            prefer="return=representation",
        )


    ALLOWED_FUNCTIONS = {"reserve_ai_request"}

    async def call_rpc(
        self,
        function: str,
        access_token: str,
        *,
        operation: str,
    ) -> dict:
        if function not in self.ALLOWED_FUNCTIONS:
            raise SupabaseError("Fonction RPC Supabase non autorisée.")

        if operation not in {"vision", "image_generation"}:
            raise SupabaseError("Opération IA non autorisée.")

        headers = self._headers(access_token)
        url = f"{settings.SUPABASE_URL}/rest/v1/rpc/{function}"

        try:
            async with httpx.AsyncClient(timeout=self.TIMEOUT) as client:
                response = await client.request(
                    "POST",
                    url,
                    headers=headers,
                    json={"p_operation": operation},
                )

        except httpx.TimeoutException as exc:
            raise SupabaseError(
                "Le service Supabase ne répond pas."
            ) from exc

        except httpx.RequestError as exc:
            raise SupabaseError(
                "Impossible de contacter Supabase."
            ) from exc

        if response.status_code >= 400:
            if response.status_code in (401, 403):
                message = "Accès Supabase refusé."
            elif response.status_code == 404:
                message = "Fonction RPC Supabase introuvable."
            else:
                message = "Erreur lors de la réservation de la requête IA."

            raise SupabaseError(message, response.status_code)

        try:
            result = response.json()
        except ValueError as exc:
            raise SupabaseError(
                "Réponse RPC Supabase invalide."
            ) from exc

        if isinstance(result, list):
            if len(result) != 1 or not isinstance(result[0], dict):
                raise SupabaseError("Format de réponse RPC inattendu.")
            result = result[0]

        if not isinstance(result, dict):
            raise SupabaseError("Format de réponse RPC inattendu.")

        allowed = result.get("allowed")
        retry_after = result.get("retry_after_seconds")

        if not isinstance(allowed, bool):
            raise SupabaseError("Décision RPC Supabase invalide.")

        if (
            isinstance(retry_after, bool)
            or not isinstance(retry_after, (int, float))
            or retry_after < 0
        ):
            raise SupabaseError("Délai RPC Supabase invalide.")

        return {
            **result,
            "allowed": allowed,
            "retry_after_seconds": int(retry_after),
        }


supabase = SupabaseREST()
