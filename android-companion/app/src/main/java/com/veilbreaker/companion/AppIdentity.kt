package com.veilbreaker.companion

/** Product name, owner and licensing shown in the app. The owner and terms match Veilbreaker Desktop. */
object AppIdentity {
    const val PRODUCT = "Veilbreaker Mobile"
    const val COPYRIGHT = "Copyright © 2026 Jesse C. Floyd. All rights reserved."

    fun headerSubtitle(version: String): String = "MOBILE  ·  $version"

    fun aboutText(version: String): String = listOf(
        "$PRODUCT $version",
        COPYRIGHT,
        "This is proprietary software for the owner's personal use. Copying, redistribution or modification needs the copyright holder's written permission.",
        "Read-only field companion: it records what the phone reports and never transmits on, interferes with or changes any radio network. " +
            "It makes network requests only when you start them: pairing with Veilbreaker Desktop on your local network, an OpenCellID lookup, or the online street map.",
        "Third-party notices",
        "Kotlin standard library · JetBrains s.r.o. and Kotlin contributors · Apache License 2.0 · apache.org/licenses/LICENSE-2.0",
        "Street map tiles · © OpenStreetMap contributors · data under the Open Database License (ODbL) · openstreetmap.org/copyright",
        "OpenCellID lookups · community cell-position estimates · CC BY-SA 4.0 · opencellid.org · creativecommons.org/licenses/by-sa/4.0/",
        "Band and channel ranges · derived from the Android Open Source Project (AccessNetworkUtils) · Apache License 2.0 · shared with Veilbreaker Desktop"
    ).joinToString("\n\n")
}
