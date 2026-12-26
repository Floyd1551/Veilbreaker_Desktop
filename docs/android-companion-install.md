# Veilbreaker Mobile and live USB input

Veilbreaker Mobile combines the existing companion connection with standalone field tools. Desktop supports foreground USB cellular and optional phone-location sessions as inputs to a diagnostic or survey point. Only public Android LTE/NR data is available, not the entire decoded modem feed. This is a development build; individual devices and radio combinations still require qualification.

## Setup
1. Install a current Desktop build and the Veilbreaker Mobile debug APK on Android 10 or newer. The app retains the companion application ID; a debug APK signed with a different key may require uninstalling the existing app first, which removes its private data. Export captures before uninstalling.
2. Install current official [Android platform-tools](https://developer.android.com/tools/releases/platform-tools) on the computer. Desktop accepts the full path to `adb.exe` on Windows or `adb` on Linux. Platform-tools and phone USB drivers are not bundled.
3. Enable USB debugging in the phone's developer options, connect with a data-capable USB cable, and personally approve the computer's debugging authorization prompt on the phone.
4. Open Veilbreaker Mobile, grant the required permissions, enable Android location services, refresh SIMs, and choose the desired SIM. Recording phone location is optional and must be selected explicitly; granting location permission alone does not record coordinates.
5. Tap **Connect to Veilbreaker**. Keep the app visible. The session stops when the app leaves the foreground.
6. In Desktop **Investigate**, open **Configure next run** and choose **Live Android USB…**, enter the ADB executable path, refresh devices, explicitly select the authorized USB phone, and choose a duration of 5–300 seconds. Select **Connect and use as input**. Confirm that the six-digit code matches on Desktop and the phone, then approve on the phone. Nothing needs to be typed.
7. Select other diagnostic collectors as needed and press **Run diagnostic**. The phone collector requests updates at least five seconds apart. The run saves the complete phone session, per-cell ranges/changes and sample-age information with the other evidence.

Connect again for each new live test or survey point. A strong temporary credential is exchanged automatically after phone approval; it is not saved in settings or retry credentials. Confirmation expires after 60 seconds. The endpoint binds only to phone localhost and is reached through a temporary ADB forward; it does not listen on Wi-Fi. Turn off USB debugging when no longer needed.

## Standalone Wi-Fi inspection

The Wi-Fi view reads currently connected-network information and cached nearby
scan results when Android exposes them. Sample ages are shown when available;
an observation is not necessarily a fresh scan. This view does not transmit
Wi-Fi observations to Desktop or add them to the cellular JSON export.

## Cellular and GPS visuals

The cellular dashboard shows the most recent saved capture, with measured values,
receipt times and modem sample ages. Signal ranges are display scales rather
than service-quality guarantees. A trend requires multiple distinct modem-receipt
timestamps associated with the same identified cell; those timestamps do not
guarantee fresh physical measurements. Lines between points are for readability
and are not continuous measurements.

Open **GPS & map** after stopping the Desktop session or pending capture.
Start live GPS explicitly, or inspect locations from the last saved phone capture.
Choose the online OpenStreetMap street basemap explicitly to view a map over the
network. Requests disclose the approximate viewed area to the tile provider.
The online basemap is not an offline map pack. Without a basemap or image the
display is a coordinate plot. For an offline image background, choose a local
north-up Plate Carrée/equirectangular
JPEG or PNG and supply its full WGS84 bounds and source. The app does not verify
the image or bounds; imported images in other projections, including Web Mercator, are unsupported.
Images with rotated or mirrored EXIF orientation are rejected.
Images and live display-only fixes are not added to evidence or retained by this
screen, and GPS stops when the screen leaves the foreground.

## Cellular field report
Open the **Cellular** tab after a diagnostic. Each registered cell has carrier/SIM labels, reported band and cell identifiers, plus signal tables showing latest, minimum, median, maximum and change. Multi-sample captures include separate signal trends per cell. Missing values remain labeled Not exposed; cell identifiers do not establish a physical tower location. The report is also saved as `cellular_report.html` and embedded in the main HTML report.

## Results and stopping
Desktop keeps phone RF separate from the computer's throughput and modem measurements. It cannot assume those paths are the same connection. Cached readings remain identified by their modem sample age; a new request does not guarantee a fresh modem sample. Missing registered LTE/NR cells are explicitly reported.

Cancel requests cooperative shutdown and retains completed phone observations. Disconnects and timeouts produce partial evidence when data was already received. Closing Desktop waits for worker cleanup, with a bounded forced-stop fallback. The companion also enforces its own duration limit. The phone retains the last completed observations for manual JSON export.

## Saved-file fallback
Capture a snapshot, export JSON using Android's document picker and copy it to the computer. Choose **Attach Android input…**, select a registered LTE/NR cell, then **Run diagnostic**. The attachment remains visibly labeled saved until cleared. This method does not need USB debugging and still works without ADB.

## Troubleshooting
- No devices: check current platform-tools, data cable, USB driver, debugging and authorization. Offline/unauthorized devices cannot be selected. On Windows ADB versions without transport metadata, connect only one USB phone; the USB-only selector refuses ambiguous devices. Wi-Fi ADB and emulators are excluded.
- Rejected or expired pairing: stop and connect again on the phone, then configure a fresh live input in Desktop. Keep Companion visible.
- No cell data: confirm precise-location permission, Android location services and an active SIM. OEM/carrier APIs may omit fields or return cached/empty results.
- Development APK update rejected: CI debug keys may differ between builds. Export any capture first; uninstalling the old companion removes its local data. Stable production signing is not implemented.

## Validation status
Automated Desktop tests and Android CI cover the protocol, session boundaries, capture contract, evidence and UI paths. Permissions, Wi-Fi visibility and radio behavior vary by device and need an on-device check for this build. Phone GPS is optional; raw modem capture and background collection are not included.
