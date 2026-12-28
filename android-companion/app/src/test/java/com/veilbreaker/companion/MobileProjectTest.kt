package com.veilbreaker.companion

import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import java.util.UUID

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35])
class MobileProjectTest {
    private val now = "2026-12-28T09:00:00Z"
    private val later = "2026-12-28T10:00:00Z"
    private val hash = "a".repeat(64)
    private fun bad(block: () -> Unit) { assertThrows(IllegalArgumentException::class.java) { block() } }

    @Test fun createIsValid() {
        val project = MobileProject.create("  Site A  ", now)
        assertEquals(MobileProject.FORMAT, project.getString("format"))
        assertEquals(1, project.getInt("schema_version"))
        assertEquals(project.getString("project_id"), UUID.fromString(project.getString("project_id")).toString())
        assertEquals("Site A", project.getString("name"))
        assertEquals(0, project.getJSONArray("items").length())
        assertEquals(now, project.getString("created_utc")); assertEquals(now, project.getString("updated_utc"))
        assertTrue(project.isNull("site_name")); assertTrue(project.isNull("location")); assertEquals("", project.getString("notes"))
        MobileProject.validate(project)
    }

    @Test fun rejectsBadName() {
        bad { MobileProject.create("   ", now) }
        bad { MobileProject.create("x".repeat(81), now) }
        bad { MobileProject.create("a\u0007b", now) }
    }

    @Test fun notesAllowNewlinesOnly() {
        val project = MobileProject.create("Site", now)
        assertEquals("line 1\nline 2", MobileProject.edit(project, "Site", null, "line 1\nline 2", null, later).getString("notes"))
        bad { MobileProject.edit(project, "Site", null, "tab\there", null, later) }
        bad { MobileProject.edit(project, "Site", null, "x".repeat(2001), null, later) }
        bad { MobileProject.edit(project, "Site", "", "", null, later) }
        assertEquals("Main St", MobileProject.edit(project, "Site", " Main St ", "", null, later).getString("site_name"))
    }

    @Test fun withItemAddsOnceAndBumpsUpdated() {
        val id = UUID.randomUUID().toString()
        val project = MobileProject.withItem(MobileProject.create("Site", now), "survey", id, hash, later)
        val item = project.getJSONArray("items").getJSONObject(0)
        assertEquals(listOf("survey", id, hash, later), listOf(item.getString("kind"), item.getString("id"), item.getString("sha256_when_added"), item.getString("added_utc")))
        assertEquals(later, project.getString("updated_utc"))
        val error = assertThrows(IllegalArgumentException::class.java) { MobileProject.withItem(project, "survey", id, hash, later) }
        assertEquals("This survey is already in this project.", error.message)
        bad { MobileProject.withItem(project, "photo", id, hash, later) }
        bad { MobileProject.withItem(project, "walk", id, "ABC", later) }
    }

    @Test fun itemLimitIs200() {
        var project = MobileProject.create("Site", now)
        repeat(MobileProject.MAX_ITEMS) { project = MobileProject.withItem(project, "walk", UUID.randomUUID().toString(), hash, later) }
        bad { MobileProject.withItem(project, "walk", UUID.randomUUID().toString(), hash, later) }
    }

    @Test fun withoutItemRemovesReferenceOnly() {
        val id = UUID.randomUUID().toString()
        val project = MobileProject.withItem(MobileProject.create("Site", now), "walk", id, hash, now)
        val removed = MobileProject.withoutItem(project, "walk", id, later)
        assertEquals(0, removed.getJSONArray("items").length()); assertEquals(later, removed.getString("updated_utc"))
        bad { MobileProject.withoutItem(removed, "walk", id, later) }
    }

    private fun capture(location: JSONObject?) = JSONObject().put("capture_id", "cap-1").put("created_utc", now)
        .put("observations", JSONArray()
            .put(JSONObject().put("elapsed_realtime_ms", 100).put("location", JSONObject().put("status", "available")
                .put("latitude_deg", 1.0).put("longitude_deg", 2.0).put("horizontal_accuracy_m", 5.0)))
            .put(JSONObject().put("elapsed_realtime_ms", 200).apply { if (location != null) put("location", location) }))

    @Test fun captureLocationCarriesSource() {
        val newest = JSONObject().put("status", "available").put("latitude_deg", 51.5).put("longitude_deg", -0.12)
            .put("horizontal_accuracy_m", 8.0).put("fix_utc", "2026-12-28T08:59:58Z").put("mock", true)
        val location = MobileProject.captureLocation(capture(newest))!!
        assertEquals(51.5, location.getDouble("latitude"), 0.0); assertEquals(-0.12, location.getDouble("longitude"), 0.0)
        assertEquals("capture", location.getString("source")); assertEquals("cap-1", location.getString("capture_id"))
        assertEquals("2026-12-28T08:59:58Z", location.getString("fix_utc")); assertEquals(true, location.getBoolean("mock"))
        // The newest observation has no fix, so the older one's fix is used; unknown mock state stays unknown.
        val older = MobileProject.captureLocation(capture(null))!!
        assertEquals(1.0, older.getDouble("latitude"), 0.0); assertTrue(older.isNull("mock")); assertTrue(older.isNull("fix_utc"))
        assertNull(MobileProject.captureLocation(JSONObject().put("capture_id", "cap-2").put("observations", JSONArray())))
        MobileProject.validate(MobileProject.edit(MobileProject.create("Site", now), "Site", null, "", location, later))
    }

    @Test fun operatorLocationRejectsOutOfRange() {
        val location = MobileProject.operatorLocation(45.0, -93.25, now)
        assertEquals("operator", location.getString("source")); assertEquals(now, location.getString("entered_utc"))
        bad { MobileProject.operatorLocation(91.0, 0.0, now) }
        bad { MobileProject.operatorLocation(0.0, 180.5, now) }
        bad { MobileProject.operatorLocation(Double.NaN, 0.0, now) }
    }

    @Test fun recordFieldsAreExactlyTheFormatsAndStrings() {
        val project = MobileProject.withItem(MobileProject.create("Site", now), "survey", java.util.UUID.randomUUID().toString(), "a".repeat(64), later)
        MobileProject.validate(JSONObject(project.toString()))
        bad { MobileProject.validate(JSONObject(project.toString()).apply { remove("site_name") }) }
        bad { MobileProject.validate(JSONObject(project.toString()).apply { remove("location") }) }
        bad { MobileProject.validate(JSONObject(project.toString()).put("colour", "red")) }
        bad { MobileProject.validate(JSONObject(project.toString()).put("name", 123)) }
        bad { MobileProject.validate(JSONObject(project.toString()).put("site_name", 5)) }
        bad { MobileProject.validate(JSONObject(project.toString()).put("project_id", JSONObject.NULL)) }
        bad { MobileProject.validate(JSONObject(project.toString()).apply { getJSONArray("items").getJSONObject(0).put("sha256_when_added", 7) }) }
        bad { MobileProject.validate(JSONObject(project.toString()).apply { getJSONArray("items").getJSONObject(0).put("kind", 1) }) }
    }

    @Test fun rejectsUnknownSchema() {
        bad { MobileProject.validate(MobileProject.create("Site", now).put("schema_version", 2)) }
        bad { MobileProject.validate(MobileProject.create("Site", now).put("format", "other")) }
        bad { MobileProject.validate(MobileProject.create("Site", now).put("updated_utc", "yesterday")) }
        bad { MobileProject.validate(MobileProject.create("Site", now).put("project_id", "not-a-uuid")) }
    }

    @Test fun sha256IsLowercaseHex() =
        assertEquals("ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad", MobileProject.sha256("abc".toByteArray()))
}
