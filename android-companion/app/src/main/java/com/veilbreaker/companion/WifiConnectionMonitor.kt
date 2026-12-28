package com.veilbreaker.companion

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import android.net.NetworkRequest
import android.net.wifi.WifiInfo
import android.net.wifi.WifiManager
import android.os.Build
import android.os.Handler
import android.os.Looper
import java.text.DateFormat
import java.util.Date

/**
 * Follows the phone's current Wi-Fi connection while its owner is on screen. The owner calls
 * start() when it becomes visible and stop() when it is hidden. Nothing is recorded or sent.
 */
class WifiConnectionMonitor(private val context: Context, private val onChange: (LiveWifiSummary.Details, String) -> Unit) {
    private val handler = Handler(Looper.getMainLooper())
    private val wifiInfo = mutableMapOf<Network, WifiInfo>()
    private var callback: ConnectivityManager.NetworkCallback? = null
    private var permissionAtRegistration = false
    private var epochCounter = 0
    private var redrawPending = false
    private val redraw = Runnable { redrawPending = false; update() }
    private val poll = object : Runnable {
        override fun run() {
            if (callback == null) return
            update()
            handler.postDelayed(this, 3000)
        }
    }

    /** Re-reads the connection now while the monitor runs, for example after a permission decision. */
    fun refresh() { if (callback != null) update() }

    /** Phone location permission enables Wi-Fi identity access but does not record GPS coordinates. */
    fun start() {
        val permission = context.checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED
        if (callback != null && permissionAtRegistration == permission) { update(); return }
        if (callback != null) stop()
        update()
        val manager = context.getSystemService(ConnectivityManager::class.java) ?: return
        val epoch = ++epochCounter
        val registered = if (Build.VERSION.SDK_INT >= 31) callbackWithLocation(epoch) else plainCallback(epoch)
        try {
            manager.registerNetworkCallback(NetworkRequest.Builder().addTransportType(NetworkCapabilities.TRANSPORT_WIFI).build(), registered)
            callback = registered; permissionAtRegistration = permission
            handler.removeCallbacks(poll); handler.post(poll)
        } catch (_: RuntimeException) { callback = null }
    }

    private fun plainCallback(epoch: Int) = object : ConnectivityManager.NetworkCallback() {
        override fun onCapabilitiesChanged(network: Network, capabilities: NetworkCapabilities) = onWifiCapabilities(network, capabilities, epoch)
        override fun onLost(network: Network) = onWifiLost(network, epoch)
    }
    private fun callbackWithLocation(epoch: Int) = object : ConnectivityManager.NetworkCallback(ConnectivityManager.NetworkCallback.FLAG_INCLUDE_LOCATION_INFO) {
        override fun onCapabilitiesChanged(network: Network, capabilities: NetworkCapabilities) = onWifiCapabilities(network, capabilities, epoch)
        override fun onLost(network: Network) = onWifiLost(network, epoch)
    }
    private fun onWifiCapabilities(network: Network, capabilities: NetworkCapabilities, epoch: Int) {
        val info = capabilities.transportInfo as? WifiInfo
        handler.post {
            if (epochCounter == epoch && callback != null) {
                if (info == null) wifiInfo.remove(network) else wifiInfo[network] = info
                scheduleRedraw()
            }
        }
    }
    private fun onWifiLost(network: Network, epoch: Int) {
        handler.post { if (epochCounter == epoch && callback != null) { wifiInfo.remove(network); scheduleRedraw() } }
    }
    private fun scheduleRedraw() {
        if (!redrawPending) { redrawPending = true; handler.postDelayed(redraw, 300) }
    }
    fun stop() {
        epochCounter++; handler.removeCallbacks(redraw); handler.removeCallbacks(poll); redrawPending = false; wifiInfo.clear()
        val existing = callback; callback = null
        if (existing != null) try { context.getSystemService(ConnectivityManager::class.java)?.unregisterNetworkCallback(existing) }
            catch (_: RuntimeException) { }
        onChange(LiveWifiSummary.details(false, false, false, false, null, null, null, null).copy(status = "Wi-Fi monitor inactive"), "")
    }

    @Suppress("DEPRECATION")
    private fun update() {
        var wifiCheckedText = ""
        var wifiDetails: LiveWifiSummary.Details
        val wifi = context.applicationContext.getSystemService(WifiManager::class.java)
        val manager = context.getSystemService(ConnectivityManager::class.java)
        if (wifi == null || manager == null) {
            wifiDetails = LiveWifiSummary.details(false, false, false, false, null, null, null, null).copy(status = "Android Wi-Fi information unavailable")
        } else {
            try {
                val networks = manager.allNetworks.filter { manager.getNetworkCapabilities(it)?.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) == true }
                val active = manager.activeNetwork
                val network = networks.firstOrNull { it == active } ?: networks.firstOrNull()
                // Never borrow legacy connectionInfo for a different selected network.
                val info = network?.let {
                    val fresh = manager.getNetworkCapabilities(it)?.transportInfo as? WifiInfo
                    val callback = wifiInfo[it]
                    if (fresh != null && (WifiSnapshotFormat.ssid(fresh.ssid) != null || callback == null)) fresh else callback
                }
                val permission = context.checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED
                wifiDetails = LiveWifiSummary.details(wifi.isWifiEnabled, network != null, network != null && network == active,
                    permission, info?.ssid, info?.rssi, info?.frequency, info?.linkSpeed)
                wifiCheckedText = "Checked " + DateFormat.getTimeInstance(DateFormat.MEDIUM).format(Date())
            } catch (_: RuntimeException) { wifiDetails = LiveWifiSummary.details(false, false, false, false, null, null, null, null).copy(status = "Android did not expose Wi-Fi connection information") }
        }
        onChange(wifiDetails, wifiCheckedText)
    }
}
