package com.iapro.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp

class MainActivity : ComponentActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        setContent {
            val colors = darkColorScheme(
                primary = Color(0xFF2563EB),
                background = Color(0xFF080A0F),
                surface = Color(0xFF11151D),
                onBackground = Color.White,
                onSurface = Color.White
            )

            MaterialTheme(colorScheme = colors) {
                Surface(
                    modifier = Modifier.fillMaxSize(),
                    color = colors.background
                ) {
                    Column(
                        modifier = Modifier
                            .fillMaxSize()
                            .padding(24.dp),
                        verticalArrangement = Arrangement.Center
                    ) {
                        Text(
                            text = "IA Pro",
                            style = MaterialTheme.typography.headlineLarge,
                            color = Color.White
                        )

                        Spacer(modifier = Modifier.height(12.dp))

                        Text(
                            text = "Your Professional AI Developer",
                            style = MaterialTheme.typography.bodyLarge,
                            color = Color(0xFFA1A1AA)
                        )

                        Spacer(modifier = Modifier.height(24.dp))

                        Text(
                            text = "Version 1.0.26",
                            color = Color(0xFF2563EB)
                        )
                    }
                }
            }
        }
    }
}
