package com.johnnybarroso.slackevidence
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
class CaptureReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent?) { SlackCaptureService.instance?.captureActiveSlack() }
}
