package com.veilbreaker.companion

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config
import java.io.File

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35])
class MobileProjectStoreTest {
    private val context = RuntimeEnvironment.getApplication()
    private val store = MobileProjectStore(context)

    @Test fun saveLoadRoundTrip() {
        val project = MobileProject.create("Site A", "2026-12-28T09:00:00Z")
        store.save(project)
        val id = project.getString("project_id")
        assertTrue(store.exists(id))
        assertEquals(project.toString(), store.load(id).toString())
    }

    @Test fun listNewestFirstCountsUnreadable() {
        val older = MobileProject.create("Older", "2026-12-27T09:00:00Z")
        val newer = MobileProject.create("Newer", "2026-12-28T09:00:00Z")
        store.save(older); store.save(newer)
        File(context.filesDir, "mobile-projects/00000000-0000-4000-8000-000000000000.json").writeText("{broken")
        val listing = store.list()
        assertEquals(listOf("Newer", "Older"), listing.projects.map { it.getString("name") })
        assertEquals(1, listing.unavailable)
    }

    @Test fun hundredRecordLimit() {
        repeat(100) { store.save(MobileProject.create("P$it", "2026-12-28T09:00:00Z")) }
        val error = assertThrows(IllegalArgumentException::class.java) { store.save(MobileProject.create("One more", "2026-12-28T09:00:00Z")) }
        assertEquals("The phone holds up to 100 projects. Delete one before creating another.", error.message)
    }

    @Test fun deleteRemovesRecordOnly() {
        val project = MobileProject.create("Site A", "2026-12-28T09:00:00Z"); store.save(project)
        store.delete(project.getString("project_id"))
        assertFalse(store.exists(project.getString("project_id")))
        assertEquals(0, store.list().projects.size)
    }
}
