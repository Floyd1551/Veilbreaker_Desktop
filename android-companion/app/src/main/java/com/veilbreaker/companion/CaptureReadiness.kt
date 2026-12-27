package com.veilbreaker.companion

/** Where the readiness message is shown; Input settings points at its own controls instead of at itself. */
internal enum class ReadinessPlace { OVERVIEW, INPUT_SETTINGS }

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
        val here = place == ReadinessPlace.INPUT_SETTINGS
        when {
            desktopActive -> "Desktop session active."
            capturing -> "Capture in progress."
            !cellular && !location -> if (here) "Choose cellular measurements or phone location above." else "Choose cellular or GPS in Input settings."
            !permitted -> if (here) "Tap Permissions and refresh SIMs above to grant phone permissions." else "Grant the required phone permissions in Input settings."
            cellular && !simChosen -> if (here) "Choose a SIM above before capturing cellular data." else "Choose a SIM in Input settings before capturing cellular data."
            else -> "Inputs ready for capture."
        }
    }
}
