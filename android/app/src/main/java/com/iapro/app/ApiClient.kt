package com.iapro.app

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.net.HttpURLConnection
import java.net.URL

// 🌐 Résultat de la connexion au backend
data class ApiResult(
    val success: Boolean,
    val message: String
)

// 🚀 Client réseau IA Pro
object ApiClient {

    private const val BASE_URL = "http://127.0.0.1:8000"

    // 🔍 Vérifier l'état du backend FastAPI
    suspend fun checkHealth(): ApiResult = withContext(Dispatchers.IO) {

        var connection: HttpURLConnection? = null

        try {
            connection = (URL("$BASE_URL/health")
                .openConnection() as HttpURLConnection).apply {
                requestMethod = "GET"
                connectTimeout = 5000
                readTimeout = 5000
            }

            val responseCode = connection.responseCode

            val response = if (responseCode in 200..299) {
                connection.inputStream.bufferedReader().use {
                    it.readText()
                }
            } else {
                connection.errorStream?.bufferedReader()?.use {
                    it.readText()
                }.orEmpty()
            }

            if (responseCode == 200 && response.contains("\"status\":\"ok\"")) {
                ApiResult(true, "Backend IA Pro opérationnel")
            } else {
                ApiResult(false, "Réponse inattendue : HTTP $responseCode")
            }

        } catch (e: Exception) {
            ApiResult(false, "Connexion impossible : ${e.message ?: "erreur inconnue"}")
        } finally {
            connection?.disconnect()
        }
    }
}
