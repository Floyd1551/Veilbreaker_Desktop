package com.veilbreaker.companion

/** Where the readiness message is shown: Home points to Analyze › Cellular; Analyze points at its own controls above. */
internal enum class ReadinessPlace { HOME, ANALYZE }

internal data class ReadinessInputs(val desktopActive: Boolean, val capturing: Boolean,
    val cellular: Boolean, val location: Boolean, val permitted: Boolean, val simChosen: Boolean)

/** Shown beside each "Review latest saved capture" button while there is nothing to review. */
internal const val NO_CAPTURE_TO_REVIEW = "No saved capture yet. Capture cellular evidence first."

/** Whether a phone capture can start, and what to tell the user when it cannot. */
internal object CaptureReadiness {
    fun canCapture(inputs: ReadinessInputs): Boolean = with(inputs) {
        !desktopActive && !capturing && (cellular || location) && permitted && (!cellular || simChosen)
    }

    fun message(inputs: ReadinessInputs, place: ReadinessPlace): String = with(inputs) {
        val here = place == ReadinessPlace.ANALYZE
        when {
            desktopActive -> "Desktop session active."
            capturing -> "Capture in progress."
            !cellular && !location -> if (here) "Choose cellular measurements or phone location above." else "Choose cellular or GPS in Analyze › Cellular."
            !permitted -> if (here) "Tap Permissions and refresh SIMs above to grant phone permissions." else "Grant phone permissions in Analyze › Cellular."
            cellular && !simChosen -> if (here) "Choose a SIM above before capturing cellular data." else "Choose a SIM in Analyze › Cellular before capturing cellular data."
            else -> "Inputs ready for capture."
        }
    }
}
