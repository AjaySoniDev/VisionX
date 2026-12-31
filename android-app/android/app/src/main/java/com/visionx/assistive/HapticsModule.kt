package com.visionx.assistive

import android.content.Context
import android.os.Build
import android.os.VibrationEffect
import android.os.Vibrator
import android.os.VibratorManager
import com.facebook.react.bridge.ReactApplicationContext
import com.facebook.react.bridge.ReactContextBaseJavaModule
import com.facebook.react.bridge.ReactMethod
import com.facebook.react.bridge.ReadableArray

/**
 * Native amplitude-graded haptic engine for VisionX.
 * Uses Android VibrationEffect waveforms (timings + per-step amplitudes 0..255)
 * so blind users can feel distinct light / medium / firm / hard tactile cues
 * even without bone-conduction earphones.
 */
class HapticsModule(private val reactContext: ReactApplicationContext) :
  ReactContextBaseJavaModule(reactContext) {

  override fun getName(): String = "VisionXHaptics"

  private fun getVibrator(): Vibrator? {
    return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
      val vm = reactContext.getSystemService(Context.VIBRATOR_MANAGER_SERVICE) as? VibratorManager
      vm?.defaultVibrator
    } else {
      @Suppress("DEPRECATION")
      reactContext.getSystemService(Context.VIBRATOR_SERVICE) as? Vibrator
    }
  }

  @ReactMethod
  fun playWaveform(timingsArr: ReadableArray, amplitudesArr: ReadableArray) {
    val vib = getVibrator() ?: return
    if (!vib.hasVibrator()) return
    val n = minOf(timingsArr.size(), amplitudesArr.size())
    if (n <= 0) return

    val timings = LongArray(n) { i -> timingsArr.getDouble(i).toLong().coerceAtLeast(0L) }
    val amps = IntArray(n) { i -> amplitudesArr.getInt(i).coerceIn(0, 255) }

    try {
      if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
        val effect = if (vib.hasAmplitudeControl()) {
          VibrationEffect.createWaveform(timings, amps, -1)
        } else {
          // Graceful fallback on basic ERM motors
          VibrationEffect.createWaveform(timings, -1)
        }
        vib.vibrate(effect)
      } else {
        @Suppress("DEPRECATION")
        vib.vibrate(timings, -1)
      }
    } catch (_: Exception) {
      // ignore if system blocks vibration (e.g., DND / saver)
    }
  }

  @ReactMethod
  fun playOneShot(durationMs: Double, amplitude: Int) {
    val vib = getVibrator() ?: return
    if (!vib.hasVibrator()) return
    val ms = durationMs.toLong().coerceAtLeast(1L)
    val amp = amplitude.coerceIn(1, 255)
    try {
      if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
        val effect = if (vib.hasAmplitudeControl()) {
          VibrationEffect.createOneShot(ms, amp)
        } else {
          VibrationEffect.createOneShot(ms, VibrationEffect.DEFAULT_AMPLITUDE)
        }
        vib.vibrate(effect)
      } else {
        @Suppress("DEPRECATION")
        vib.vibrate(ms)
      }
    } catch (_: Exception) {
      // ignore
    }
  }

  @ReactMethod
  fun cancel() {
    try {
      getVibrator()?.cancel()
    } catch (_: Exception) {
      // ignore
    }
  }
}
