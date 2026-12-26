package com.veilbreaker.companion

/**
 * PLMN codes reserved for test and private networks, as in Desktop's plmn.py.
 *
 * A cell whose MCC/MNC falls here belongs to a test or private deployment (for example a private
 * LTE/5G network on CBRS), so public cell databases are not expected to list it.
 * Sources: ITU-T E.212 (MCC 001 test networks; MCC 999 internal use) and the CBRS Alliance shared HNI 315-010.
 */
object PrivateNetworks {
    private fun digits(value: String?): Int? = value?.trim()?.takeIf { it.isNotEmpty() && it.length <= 3 && it.all(Char::isDigit) }?.toInt()

    /** A label for a test or private PLMN, else null. MNC "10" and "010" are the same network. */
    fun label(mcc: String?, mnc: String?): String? = when (digits(mcc)) {
        1 -> "test network (MCC 001)"
        999 -> "private network (MCC 999, ITU-T E.212 internal use)"
        315 -> if (digits(mnc) == 10) "CBRS shared HNI 315-010 (private network)" else null
        else -> null
    }
}
