package com.example.app

import android.content.ContentValues
import android.graphics.Bitmap
import android.graphics.Color
import android.graphics.pdf.PdfRenderer
import android.media.AudioAttributes
import android.os.Build
import android.os.Environment
import android.os.Handler
import android.os.Looper
import android.os.ParcelFileDescriptor
import android.provider.MediaStore
import android.speech.tts.TextToSpeech
import android.view.WindowManager
import java.util.Locale
import com.google.android.gms.tasks.Tasks
import com.google.mlkit.vision.common.InputImage
import com.google.mlkit.vision.text.TextRecognition
import com.google.mlkit.vision.text.latin.TextRecognizerOptions
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel
import java.io.File

class MainActivity : FlutterActivity() {
    private var tts: TextToSpeech? = null
    private var ttsReady: Boolean = false
    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)

        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, "com.example.app/screen")
            .setMethodCallHandler { call, result ->
                when (call.method) {
                    "setKeepScreenOn" -> {
                        val enabled = call.argument<Boolean>("enabled") ?: false
                        if (enabled) {
                            window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
                        } else {
                            window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
                        }
                        result.success(null)
                    }
                    "speakText" -> {
                        val text = call.argument<String>("text")?.trim().orEmpty()
                        val lang = call.argument<String>("language") ?: "en-IN"
                        if (text.isEmpty()) {
                            result.success(false)
                            return@setMethodCallHandler
                        }
                        speakText(text, lang) { ok ->
                            runOnUiThread { result.success(ok) }
                        }
                    }
                    "stopSpeaking" -> {
                        try { tts?.stop() } catch (_: Exception) {}
                        result.success(null)
                    }
                    else -> result.notImplemented()
                }
            }

        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, "com.example.app/downloads")
            .setMethodCallHandler { call, result ->
                if (call.method == "extractPdfText" || call.method == "extractImageText") {
                    val isPdf = call.method == "extractPdfText"
                    val filePath = call.argument<String>("filePath")
                    if (filePath.isNullOrBlank()) {
                        result.error("INVALID_ARGUMENT", "A document file path is required.", null)
                        return@setMethodCallHandler
                    }

                    Thread({
                        try {
                            val extractedText = if (isPdf) {
                                extractPdfText(filePath)
                            } else {
                                extractImageText(filePath)
                            }
                            Handler(Looper.getMainLooper()).post {
                                result.success(extractedText)
                            }
                        } catch (error: Exception) {
                            Handler(Looper.getMainLooper()).post {
                                result.error("PDF_OCR_FAILED", error.message, null)
                            }
                        }
                    }, "soil-card-ocr").start()
                    return@setMethodCallHandler
                }

                if (call.method != "savePdfToDownloads") {
                    result.notImplemented()
                    return@setMethodCallHandler
                }

                val fileName = call.argument<String>("fileName")
                val bytes = call.argument<ByteArray>("bytes")
                if (fileName.isNullOrBlank() || bytes == null) {
                    result.error("INVALID_ARGUMENT", "A filename and PDF data are required.", null)
                    return@setMethodCallHandler
                }

                if (Build.VERSION.SDK_INT < Build.VERSION_CODES.Q) {
                    result.error("UNSUPPORTED_VERSION", "Public Downloads requires Android 10 or newer.", null)
                    return@setMethodCallHandler
                }

                try {
                    val values = ContentValues().apply {
                        put(MediaStore.Downloads.DISPLAY_NAME, fileName)
                        put(MediaStore.Downloads.MIME_TYPE, "application/pdf")
                        put(MediaStore.Downloads.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS)
                        put(MediaStore.Downloads.IS_PENDING, 1)
                    }
                    val uri = contentResolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values)
                        ?: throw IllegalStateException("Could not create the download file.")

                    try {
                        contentResolver.openOutputStream(uri)?.use { it.write(bytes) }
                            ?: throw IllegalStateException("Could not open the download file.")
                        values.clear()
                        values.put(MediaStore.Downloads.IS_PENDING, 0)
                        contentResolver.update(uri, values, null, null)
                        result.success(uri.toString())
                    } catch (error: Exception) {
                        contentResolver.delete(uri, null, null)
                        throw error
                    }
                } catch (error: Exception) {
                    result.error("SAVE_FAILED", error.message, null)
                }
            }
    }

    private fun extractPdfText(filePath: String): String {
        val file = File(filePath)
        if (!file.exists() || !file.isFile) {
            throw IllegalArgumentException("The selected PDF is no longer available. Please select it again.")
        }

        val output = StringBuilder()
        val recognizer = TextRecognition.getClient(TextRecognizerOptions.DEFAULT_OPTIONS)
        try {
            ParcelFileDescriptor.open(file, ParcelFileDescriptor.MODE_READ_ONLY).use { descriptor ->
                PdfRenderer(descriptor).use { renderer ->
                    for (pageIndex in 0 until renderer.pageCount) {
                        renderer.openPage(pageIndex).use { page ->
                            val scale = minOf(3f, 3000f / maxOf(page.width, page.height))
                                .coerceAtLeast(1f)
                            val bitmap = Bitmap.createBitmap(
                                (page.width * scale).toInt(),
                                (page.height * scale).toInt(),
                                Bitmap.Config.ARGB_8888,
                            )
                            try {
                                bitmap.eraseColor(Color.WHITE)
                                page.render(bitmap, null, null, PdfRenderer.Page.RENDER_MODE_FOR_DISPLAY)
                                val text = Tasks.await(
                                    recognizer.process(InputImage.fromBitmap(bitmap, 0)),
                                ).text
                                if (text.isNotBlank()) {
                                    output.append(text).append('\n')
                                }
                            } finally {
                                bitmap.recycle()
                            }
                        }
                    }
                }
            }
        } finally {
            recognizer.close()
        }
        return output.toString()
    }

    private fun extractImageText(filePath: String): String {
        val file = File(filePath)
        if (!file.exists() || !file.isFile) {
            throw IllegalArgumentException("The selected image is no longer available. Please select it again.")
        }

        val recognizer = TextRecognition.getClient(TextRecognizerOptions.DEFAULT_OPTIONS)
        return try {
            Tasks.await(
                recognizer.process(InputImage.fromFilePath(this, android.net.Uri.fromFile(file))),
            ).text
        } finally {
            recognizer.close()
        }
    }

    private fun ensureTts(onReady: (TextToSpeech) -> Unit, onError: (String) -> Unit) {
        val existing = tts
        if (existing != null && ttsReady) {
            onReady(existing)
            return
        }
        android.util.Log.d("AgriVyaanTTS", "[TTS] Initialization started")
        try {
            tts = TextToSpeech(this) { status ->
                if (status == TextToSpeech.SUCCESS) {
                    ttsReady = true
                    val engine = tts
                    if (engine != null) {
                        engine.setAudioAttributes(
                            AudioAttributes.Builder()
                                .setUsage(AudioAttributes.USAGE_MEDIA)
                                .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
                                .build()
                        )
                        android.util.Log.d("AgriVyaanTTS", "[TTS] Engine initialized")
                        onReady(engine)
                    } else {
                        onError("TTS unavailable")
                    }
                } else {
                    ttsReady = false
                    android.util.Log.e("AgriVyaanTTS", "[TTS] Init failed status=$status")
                    onError("TTS init failed")
                }
            }
        } catch (e: Exception) {
            ttsReady = false
            android.util.Log.e("AgriVyaanTTS", "[TTS] Init exception", e)
            onError(e.message ?: "TTS init failed")
        }
    }

    private fun speakText(text: String, languageTag: String, onStarted: (Boolean) -> Unit) {
        ensureTts(onReady = { engine ->
            try {
                val locale = when (languageTag.lowercase()) {
                    "hi", "hi-in" -> Locale("hi", "IN")
                    "mr", "mr-in" -> Locale("mr", "IN")
                    "gu", "gu-in" -> Locale("gu", "IN")
                    "pa", "pa-in" -> Locale("pa", "IN")
                    "ta", "ta-in" -> Locale("ta", "IN")
                    "te", "te-in" -> Locale("te", "IN")
                    "kn", "kn-in" -> Locale("kn", "IN")
                    "bn", "bn-in" -> Locale("bn", "IN")
                    "ml", "ml-in" -> Locale("ml", "IN")
                    else -> Locale("en", "IN")
                }
                var langRes = engine.setLanguage(locale)
                if (langRes == TextToSpeech.LANG_MISSING_DATA || langRes == TextToSpeech.LANG_NOT_SUPPORTED) {
                    android.util.Log.w("AgriVyaanTTS", "[TTS] Language $locale not supported ($langRes), falling back to en-IN")
                    langRes = engine.setLanguage(Locale("en", "IN"))
                    if (langRes == TextToSpeech.LANG_MISSING_DATA || langRes == TextToSpeech.LANG_NOT_SUPPORTED) {
                        engine.setLanguage(Locale.getDefault())
                    }
                }
                android.util.Log.d("AgriVyaanTTS", "[TTS] Language selected: ${engine.voice?.locale ?: locale}")
                engine.setSpeechRate(1.08f)
                engine.setPitch(1.0f)
                val utteranceId = "agri_${System.currentTimeMillis()}"
                engine.setOnUtteranceProgressListener(object : android.speech.tts.UtteranceProgressListener() {
                    override fun onStart(id: String?) {
                        android.util.Log.d("AgriVyaanTTS", "[TTS] Speech started ($id)")
                    }
                    override fun onDone(id: String?) {
                        android.util.Log.d("AgriVyaanTTS", "[TTS] Speech completed ($id)")
                    }
                    @Deprecated("Deprecated in Java")
                    override fun onError(id: String?) {
                        android.util.Log.e("AgriVyaanTTS", "[TTS] Playback error ($id)")
                    }
                    override fun onError(id: String?, errorCode: Int) {
                        android.util.Log.e("AgriVyaanTTS", "[TTS] Playback error ($id) code=$errorCode")
                    }
                })
                val params = android.os.Bundle().apply {
                    putFloat(TextToSpeech.Engine.KEY_PARAM_VOLUME, 1.0f)
                }
                val result = engine.speak(text, TextToSpeech.QUEUE_FLUSH, params, utteranceId)
                if (result == TextToSpeech.ERROR) {
                    android.util.Log.e("AgriVyaanTTS", "[TTS] engine.speak returned ERROR")
                    onStarted(false)
                } else {
                    onStarted(true)
                }
            } catch (e: Exception) {
                android.util.Log.e("AgriVyaanTTS", "[TTS] speakText exception", e)
                onStarted(false)
            }
        }, onError = { err ->
            android.util.Log.e("AgriVyaanTTS", "[TTS] ensureTts error: $err")
            onStarted(false)
        })
    }
}
