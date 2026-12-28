package com.veilbreaker.companion

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Test

class ToolFavouritesTest {
    @Test fun favouritesIgnoreUnknownAndDuplicateIds() {
        assertEquals(listOf("fspl", "eirp"), ToolFavourites.parse("fspl,,nope,eirp,fspl, ", setOf("fspl", "eirp")))
        assertEquals(emptyList<String>(), ToolFavourites.parse(null, setOf("fspl")))
        assertEquals(emptyList<String>(), ToolFavourites.parse("\u0000garbage", setOf("fspl")))
    }

    @Test fun toggleAddsToFrontRemovesAndCaps() {
        val added = ToolFavourites.toggle(listOf("eirp"), "fspl")
        assertEquals(listOf("fspl", "eirp"), added)
        assertEquals(listOf("eirp"), ToolFavourites.toggle(added, "fspl"))
        val full = (1..ToolFavourites.MAX).map { "t$it" }
        val capped = ToolFavourites.toggle(full, "new")
        assertEquals(ToolFavourites.MAX, capped.size)
        assertEquals("new", capped.first())
        assertFalse("t${ToolFavourites.MAX}" in capped)
        assertEquals(capped, ToolFavourites.parse(ToolFavourites.serialize(capped), capped.toSet()))
    }
}
