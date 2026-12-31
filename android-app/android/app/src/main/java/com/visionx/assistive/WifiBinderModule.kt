package com.visionx.assistive

import android.content.Context
import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import android.net.NetworkRequest
import android.os.Handler
import android.os.Looper
import android.util.Log
import com.facebook.react.bridge.Promise
import com.facebook.react.bridge.ReactApplicationContext
import com.facebook.react.bridge.ReactContextBaseJavaModule
import com.facebook.react.bridge.ReactMethod

class WifiBinderModule(private val reactContext: ReactApplicationContext) :
  ReactContextBaseJavaModule(reactContext) {

  private var activeCallback: ConnectivityManager.NetworkCallback? = null

  override fun getName(): String = "WifiBinder"

  @ReactMethod
  fun bindToWifi(promise: Promise) {
    try {
      val cm = reactContext.getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager

      // 1. Fast path: bind to an already-connected TRANSPORT_WIFI network.
      for (network in cm.allNetworks) {
        val caps = cm.getNetworkCapabilities(network)
        if (caps != null && caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)) {
          val ok = cm.bindProcessToNetwork(network)
          Log.i("WifiBinder", "Bound process to existing Wi-Fi network: $network ok=$ok")
          promise.resolve(ok)
          return
        }
      }

      // 2. Fallback: request TRANSPORT_WIFI without requiring internet access.
      val request = NetworkRequest.Builder()
        .addTransportType(NetworkCapabilities.TRANSPORT_WIFI)
        .removeCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)
        .build()

      var settled = false
      val handler = Handler(Looper.getMainLooper())
      val callback = object : ConnectivityManager.NetworkCallback() {
        override fun onAvailable(network: Network) {
          if (settled) return
          settled = true
          val ok = cm.bindProcessToNetwork(network)
          Log.i("WifiBinder", "Bound process via requestNetwork to Wi-Fi: $network ok=$ok")
          promise.resolve(ok)
        }

        override fun onUnavailable() {
          if (settled) return
          settled = true
          Log.w("WifiBinder", "Wi-Fi network unavailable")
          promise.resolve(false)
        }
      }
      activeCallback?.let {
        try { cm.unregisterNetworkCallback(it) } catch (_: Exception) {}
      }
      activeCallback = callback
      cm.requestNetwork(request, callback)

      handler.postDelayed({
        if (!settled) {
          settled = true
          Log.w("WifiBinder", "Timed out waiting for Wi-Fi network")
          promise.resolve(false)
        }
      }, 3000L)
    } catch (e: Exception) {
      Log.e("WifiBinder", "bindToWifi failed", e)
      promise.resolve(false)
    }
  }

  @ReactMethod
  fun unbind(promise: Promise) {
    try {
      val cm = reactContext.getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
      cm.bindProcessToNetwork(null)
      activeCallback?.let {
        try { cm.unregisterNetworkCallback(it) } catch (_: Exception) {}
        activeCallback = null
      }
      Log.i("WifiBinder", "Unbound process from Wi-Fi")
      promise.resolve(true)
    } catch (e: Exception) {
      promise.resolve(false)
    }
  }
}
