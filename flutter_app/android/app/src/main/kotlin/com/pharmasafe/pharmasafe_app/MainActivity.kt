package com.pharmasafe.pharmasafe_app

import android.app.Activity
import android.content.Intent
import android.graphics.Color
import android.graphics.Paint
import android.graphics.pdf.PdfDocument
import android.net.Uri
import android.text.StaticLayout
import android.text.TextPaint
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel

class MainActivity : FlutterActivity() {
    private val exportRequest = 8022
    private var pending: Pair<MethodChannel.Result, String>? = null

    override fun configureFlutterEngine(engine: FlutterEngine) {
        super.configureFlutterEngine(engine)
        MethodChannel(engine.dartExecutor.binaryMessenger, "pharmasafe/report").setMethodCallHandler { call, result ->
            val body = call.arguments as? String
            when {
                call.method != "pdf" -> result.notImplemented()
                pending != null || body.isNullOrBlank() || body.length > 32000 -> result.success(false)
                else -> {
                    pending = result to body
                    try {
                        startActivityForResult(Intent(Intent.ACTION_CREATE_DOCUMENT).apply {
                            type = "application/pdf"
                            addCategory(Intent.CATEGORY_OPENABLE)
                            putExtra(Intent.EXTRA_TITLE, "PharmaSafe-report.pdf")
                        }, exportRequest)
                    } catch (_: Exception) {
                        pending = null
                        result.success(false)
                    }
                }
            }
        }
    }

    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        if (requestCode != exportRequest) {
            super.onActivityResult(requestCode, resultCode, data)
            return
        }
        val (result, body) = pending ?: return
        pending = null
        val uri = data?.data
        if (resultCode != Activity.RESULT_OK || uri == null) {
            result.success(null)
            return
        }
        Thread {
            val saved = runCatching { writeReport(uri, body) }.isSuccess
            runOnUiThread { result.success(saved) }
        }.start()
    }

    private fun writeReport(uri: Uri, body: String) {
        require(uri.scheme == "content")
        val paint = TextPaint(Paint.ANTI_ALIAS_FLAG).apply { textSize = 13f }
        val layout = StaticLayout.Builder.obtain(body, 0, body.length, paint, 511)
            .setLineSpacing(4f, 1f).build()
        val pdf = PdfDocument()
        try {
            var first = 0
            var number = 1
            while (first < layout.lineCount) {
                val page = pdf.startPage(PdfDocument.PageInfo.Builder(595, 842, number).create())
                try {
                    val canvas = page.canvas
                    paint.color = Color.rgb(10, 92, 85)
                    canvas.drawText("PharmaSafe   /   Personal assessment     $number", 42f, 42f, paint)
                    paint.color = Color.BLACK
                    val top = layout.getLineTop(first)
                    var end = first + 1
                    while (end < layout.lineCount && layout.getLineBottom(end) - top <= 722) end++
                    canvas.translate(42f, 68f)
                    canvas.clipRect(0, 0, 511, layout.getLineBottom(end - 1) - top)
                    canvas.translate(0f, -top.toFloat())
                    layout.draw(canvas)
                    first = end
                    number++
                } finally {
                    pdf.finishPage(page)
                }
            }
            requireNotNull(contentResolver.openOutputStream(uri, "wt")).use { pdf.writeTo(it) }
        } finally {
            pdf.close()
        }
    }
}
