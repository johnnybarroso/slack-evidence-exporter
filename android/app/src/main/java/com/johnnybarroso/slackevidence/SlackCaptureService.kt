package com.johnnybarroso.slackevidence

import android.accessibilityservice.AccessibilityService
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.os.Build
import android.os.Environment
import android.content.Intent
import android.view.accessibility.AccessibilityEvent
import android.view.accessibility.AccessibilityNodeInfo
import java.io.File
import java.security.MessageDigest
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

class SlackCaptureService : AccessibilityService() {
    override fun onServiceConnected() { instance = this; showCaptureNotification() }
    override fun onAccessibilityEvent(event: AccessibilityEvent?) { }
    override fun onInterrupt() { }

    private fun showCaptureNotification() {
        val manager = getSystemService(NotificationManager::class.java)
        val channel = "slack_evidence_capture"
        if (Build.VERSION.SDK_INT >= 26) manager.createNotificationChannel(NotificationChannel(channel, "Evidence capture", NotificationManager.IMPORTANCE_LOW))
        val pending = PendingIntent.getBroadcast(this, 9, Intent(this, CaptureReceiver::class.java), PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
        val notification = Notification.Builder(this, channel)
            .setSmallIcon(android.R.drawable.ic_menu_camera)
            .setContentTitle("Slack Evidence Exporter")
            .setContentText("Open Slack, then tap Capture Slack now to save visible accessible content.")
            .addAction(Notification.Action.Builder(null, "Capture Slack now", pending).build())
            .setOngoing(true).build()
        manager.notify(9, notification)
    }

    fun captureActiveSlack() {
        val root = rootInActiveWindow
        val pkg = root?.packageName?.toString().orEmpty()
        if (root == null || !pkg.contains("slack", true)) {
            writeStatus("Capture failed: Slack was not active. Open Slack and trigger capture from the notification.")
            return
        }
        val stamp = SimpleDateFormat("yyyyMMdd-HHmmss", Locale.US).format(Date())
        val dir = File(getExternalFilesDir(Environment.DIRECTORY_DOCUMENTS), "SlackEvidence/$stamp").apply { mkdirs() }
        val text = StringBuilder("Slack Evidence Exporter Android capture\nTimestamp: ").append(Date()).append("\nPackage: ").append(pkg).append("\n")
        text.append("WARNING: accessible active-window text only; virtualized/off-screen content may be omitted.\n\n")
        walk(root, text, 0)
        val file = File(dir, "accessible-text.txt")
        file.writeText(text.toString(), Charsets.UTF_8)
        val hash = MessageDigest.getInstance("SHA-256").digest(file.readBytes()).joinToString("") { "%02x".format(it) }
        File(dir, "SHA256.txt").writeText("$hash  accessible-text.txt\n", Charsets.UTF_8)
        writeStatus("Capture saved in app Documents/SlackEvidence/$stamp\nSHA-256 recorded.")
    }
    private fun walk(node: AccessibilityNodeInfo, out: StringBuilder, depth: Int) {
        if (depth > 35) return
        val value = node.text?.toString()?.trim().orEmpty()
        val desc = node.contentDescription?.toString()?.trim().orEmpty()
        if (value.isNotBlank()) out.append("  ".repeat(depth.coerceAtMost(8))).append(value).append('\n')
        if (desc.isNotBlank() && desc != value) out.append("  ".repeat(depth.coerceAtMost(8))).append("[description] ").append(desc).append('\n')
        for (i in 0 until node.childCount) node.getChild(i)?.let { walk(it, out, depth + 1) }
    }
    private fun writeStatus(message: String) {
        val dir = File(getExternalFilesDir(Environment.DIRECTORY_DOCUMENTS), "SlackEvidence").apply { mkdirs() }
        File(dir, "last-status.txt").writeText(message, Charsets.UTF_8)
    }
    companion object { var instance: SlackCaptureService? = null }
}
