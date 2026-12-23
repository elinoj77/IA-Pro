package com.iapro.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.launch

private val Background = Color(0xFF080A0F)
private val Panel = Color(0xFF11151D)
private val CardColor = Color(0xFF171B24)
private val Blue = Color(0xFF2563EB)
private val Muted = Color(0xFFA1A1AA)

private data class ChatMessage(
    val text: String,
    val isUser: Boolean
)

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        setContent {
            val colors = darkColorScheme(
                primary = Blue,
                background = Background,
                surface = Panel,
                onBackground = Color.White,
                onSurface = Color.White
            )

            MaterialTheme(colorScheme = colors) {
                ChatScreen()
            }
        }
    }
}

@Composable
private fun ChatScreen() {
    var input by remember { mutableStateOf("") }
    var isSending by remember { mutableStateOf(false) }
    val messages = remember { mutableStateListOf<ChatMessage>() }
    val listState = rememberLazyListState()
    val scope = rememberCoroutineScope()

    // 🌐 État réel de connexion au backend
    var backendStatus by remember { mutableStateOf("⏳ Vérification...") }
    var backendConnected by remember { mutableStateOf<Boolean?>(null) }

    LaunchedEffect(Unit) {
        val result = ApiClient.checkHealth()
        backendConnected = result.success
        backendStatus = if (result.success) {
            "🟢 Backend connecté"
        } else {
            "🔴 Backend déconnecté"
        }
    }

    fun sendMessage() {
        val message = input.trim()

        if (message.isBlank() || isSending) return

        messages.add(ChatMessage(message, true))
        input = ""
        isSending = true

        scope.launch {
            try {
                listState.animateScrollToItem(messages.lastIndex)

                val result = ApiClient.sendMessage(message)

                if (result.success) {
                    messages.add(
                        ChatMessage(result.reply, false)
                    )
                } else {
                    messages.add(
                        ChatMessage(
                            result.errorMessage
                                ?: "Erreur lors de la communication avec le backend.",
                            false
                        )
                    )
                }

            } catch (e: Exception) {
                messages.add(
                    ChatMessage(
                        "Erreur : ${e.message ?: "communication impossible"}",
                        false
                    )
                )
            } finally {
                isSending = false

                if (messages.isNotEmpty()) {
                    listState.animateScrollToItem(messages.lastIndex)
                }
            }
        }
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(Background)
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 16.dp, vertical = 12.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
        Column(modifier = Modifier.weight(1f)) {
                Text(
                    "IA Pro",
                    fontSize = 21.sp,
                    fontWeight = FontWeight.Bold,
                    color = Color.White
                )
                Text(
                    "Your Professional AI Developer",
                    fontSize = 10.sp,
                    color = Muted
                )

                Text(
                    backendStatus,
                    fontSize = 10.sp,
                    color = when (backendConnected) {
                        true -> Color(0xFF22C55E)
                        false -> Color(0xFFEF4444)
                        null -> Muted
                    }
                )
            }

            TextButton(
                onClick = {
                    messages.clear()
                    input = ""
                }
            ) {
                Text("Nouveau", color = Color(0xFF60A5FA))
            }
        }

        HorizontalDivider(color = Color(0xFF29303B))

        // Zone de conversation
        if (messages.isEmpty()) {
            WelcomeScreen(
                onSuggestion = { input = it },
                modifier = Modifier.weight(1f)
            )
        } else {
            LazyColumn(
                modifier = Modifier
                    .weight(1f)
                    .fillMaxWidth(),
                state = listState,
                contentPadding = PaddingValues(16.dp),
                verticalArrangement = Arrangement.spacedBy(16.dp)
            ) {
                items(messages) { message ->
                    MessageBubble(message)
                }
            }
        }

        // Zone de saisie
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .background(Panel)
                .padding(12.dp)
        ) {
            Row(
                verticalAlignment = Alignment.Bottom,
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                OutlinedTextField(
                    value = input,
                    onValueChange = { input = it },
                    modifier = Modifier.weight(1f),
                    placeholder = {
                        Text(
                            "Écrire un message...",
                            color = Muted
                        )
                    },
                    shape = RoundedCornerShape(18.dp),
                    maxLines = 4,
                    keyboardOptions = KeyboardOptions(
                        imeAction = ImeAction.Send
                    ),
                    keyboardActions = KeyboardActions(
                        onSend = { sendMessage() }
                    ),
                    colors = OutlinedTextFieldDefaults.colors(
                        focusedBorderColor = Blue,
                        unfocusedBorderColor = Color(0xFF29303B),
                        focusedTextColor = Color.White,
                        unfocusedTextColor = Color.White,
                        cursorColor = Blue,
                        focusedContainerColor = CardColor,
                        unfocusedContainerColor = CardColor
                    )
                )

                Button(
                    onClick = { sendMessage() },
                    modifier = Modifier.size(54.dp),
                    contentPadding = PaddingValues(0.dp),
                    shape = RoundedCornerShape(17.dp),
                    colors = ButtonDefaults.buttonColors(
                        containerColor = Blue
                    ),
                    enabled = input.isNotBlank()
                ) {
                    Text("↑", fontSize = 27.sp)
                }
            }

            Spacer(Modifier.height(8.dp))

            Text(
                "IA Pro peut produire des réponses incorrectes. Vérifiez les informations importantes.",
                fontSize = 10.sp,
                color = Muted
            )
        }
    }
}

@Composable
private fun WelcomeScreen(
    onSuggestion: (String) -> Unit,
    modifier: Modifier = Modifier
) {
    Column(
        modifier = modifier
            .fillMaxWidth()
            .padding(horizontal = 20.dp),
        verticalArrangement = Arrangement.Center,
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        Box(
            modifier = Modifier
                .size(68.dp)
                .background(Blue.copy(alpha = 0.16f), CircleShape),
            contentAlignment = Alignment.Center
        ) {
            Text("✦", color = Color(0xFF60A5FA), fontSize = 38.sp)
        }

        Spacer(Modifier.height(20.dp))

        Text(
            "Comment puis-je vous aider ?",
            fontSize = 22.sp,
            fontWeight = FontWeight.Bold,
            color = Color.White
        )

        Spacer(Modifier.height(8.dp))

        Text(
            "Votre assistant professionnel pour apprendre, " +
            "rechercher et programmer.",
            fontSize = 13.sp,
            color = Muted,
            lineHeight = 20.sp
        )

        Spacer(Modifier.height(28.dp))

        val suggestions = listOf(
            "Écris un programme Python",
            "Explique-moi la physique",
            "Aide-moi à faire une recherche",
            "Comment fonctionne l'intelligence artificielle ?"
        )

        suggestions.forEach { suggestion ->
            Surface(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(vertical = 4.dp)
                    .clickable { onSuggestion(suggestion) },
                color = CardColor,
                shape = RoundedCornerShape(13.dp),
                border = androidx.compose.foundation.BorderStroke(
                    1.dp,
                    Color(0xFF29303B)
                )
            ) {
                Text(
                    suggestion,
                    modifier = Modifier.padding(15.dp),
                    color = Color.White,
                    fontSize = 13.sp
                )
            }
        }
    }
}

@Composable
private fun MessageBubble(message: ChatMessage) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = if (message.isUser)
            Arrangement.End else Arrangement.Start
    ) {
        Surface(
            modifier = Modifier.widthIn(max = 310.dp),
            color = if (message.isUser) Blue else CardColor,
            shape = RoundedCornerShape(16.dp)
        ) {
            Text(
                text = message.text,
                modifier = Modifier.padding(14.dp),
                color = Color.White,
                fontSize = 14.sp,
                lineHeight = 21.sp
            )
        }
    }
}
