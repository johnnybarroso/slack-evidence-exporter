package com.johnnybarroso.slackevidence

import android.app.Activity
import android.content.Intent
import android.os.Bundle
import android.provider.Settings
import android.view.Gravity
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView

class MainActivity : Activity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(32, 36, 32, 24) }
        fun addText(text: String, size: Float = 16f) {
            box.addView(TextView(this).apply { this.text = text; textSize = size; setPadding(0, 0, 0, 18) })
        }
        fun addButton(text: String, action: () -> Unit) {
            box.addView(Button(this).apply { this.text = text; setOnClickListener { action() } })
        }
        addText("Slack Evidence Exporter — Android", 22f)
        addText("Capture text accessible in the Slack app and save a timestamped evidence record. This is a best-effort capture, not a complete channel export.")
        addButton("1. Enable capture accessibility service") { startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS)) }
        addButton("2. Open Slack") {
            val launch = packageManager.getLaunchIntentForPackage("com.Slack")
            if (launch != null) startActivity(launch) else addText("Slack app not found (package com.Slack). Install Slack and try again.")
        }
        addButton("3. Capture instructions") {
            addText("In Slack, navigate to the channel/conversation. Pull down Android notifications and tap 'Capture Slack now'.")
        }
        addText("Privacy: capture is initiated manually. Files are stored locally in app Documents. Review and preserve original records before sharing.")
        addText("Limitations: virtualized/off-screen messages, images, files, reactions, threads and metadata may not be exposed by Android accessibility.")
        box.gravity = Gravity.TOP
        setContentView(box)
    }
}
