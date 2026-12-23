package com.iapro.app

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL

// 🌐 Résultat de la vérification du backend
data class ApiResult(
    val success: Boolean,
    val message: String
)

// 💬 Résultat d'une conversation avec le backend
data class ChatApiResult(
    val success: Boolean,
    val reply: String,
    val receivedMessage: String,
    val errorMessage: String? = null
)

// 🚀 Client réseau IA Pro
object ApiClient {

    private const val BASE_URL = "https://ia-pro-backend.onrender.com"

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

            if (responseCode == 200 &&
                response.contains("\"status\":\"ok\"")
            ) {
                ApiResult(true, "Backend IA Pro opérationnel")
            } else {
                ApiResult(false, "Réponse inattendue : HTTP $responseCode")
            }

        } catch (e: Exception) {
            ApiResult(
                false,
                "Connexion impossible : ${e.message ?: "erreur inconnue"}"
            )
        } finally {
            connection?.disconnect()
        }
    }

    // 💬 Envoyer un message au backend FastAPI
    suspend fun sendMessage(message: String): ChatApiResult =
        withContext(Dispatchers.IO) {

            if (message.isBlank()) {
                return@withContext ChatApiResult(
                    success = false,
                    reply = "",
                    receivedMessage = "",
                    errorMessage = "Le message ne peut pas être vide."
                )
            }

            var connection: HttpURLConnection? = null

            try {
                connection = (URL("$BASE_URL/chat")
                    .openConnection() as HttpURLConnection).apply {
                    requestMethod = "POST"
                    connectTimeout = 10000
                    readTimeout = 30000
                    doOutput = true
                    setRequestProperty(
                        "Content-Type",
                        "application/json; charset=UTF-8"
                    )
                    setRequestProperty("Accept", "application/json")
                }

                val requestBody = JSONObject().apply {
                    put("message", message.trim())
                }

                connection.outputStream.use { output ->
                    output.write(
                        requestBody.toString().toByteArray(Charsets.UTF_8)
                    )
                }

                val responseCode = connection.responseCode

                val responseText = if (responseCode in 200..299) {
                    connection.inputStream.bufferedReader().use {
                        it.readText()
                    }
                } else {
                    connection.errorStream?.bufferedReader()?.use {
                        it.readText()
                    }.orEmpty()
                }

                if (responseCode in 200..299) {
                    val json = JSONObject(responseText)

                    ChatApiResult(
                        success = json.optBoolean("success", false),
                        reply = json.optString("reply", ""),
                        receivedMessage = json.optString(
                            "received_message",
                            ""
                        )
                    )
                } else {
                    ChatApiResult(
                        success = false,
                        reply = "",
                        receivedMessage = "",
                        errorMessage = "Erreur HTTP $responseCode : $responseText"
                    )
                }

            } catch (e: Exception) {
                ChatApiResult(
                    success = false,
                    reply = "",
                    receivedMessage = "",
                    errorMessage = "Erreur réseau : ${
                        e.message ?: "erreur inconnue"
                    }"
                )
            } finally {
                connection?.disconnect()
            }
        }
}
