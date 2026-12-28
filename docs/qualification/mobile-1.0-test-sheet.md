# Veilbreaker Mobile 1.0 phone test sheet

Run this on a real phone with the signed Mobile 1.0.0 release APK and Desktop 1.1.0. Copy the sheet for each phone and build. Record the phone model, Android version, carrier and SIM, the APK's SHA-256 and signing certificate, and the date at the top of the copy.

Mark each row Pass or Fail, and write what was seen in Notes, especially for a Fail. Unit tests and CI runs do not replace this sheet: they run without a phone's radios, GPS, battery or TalkBack. A Pass records what was observed on this phone only.

| Item | Value |
| --- | --- |
| Phone and Android version | |
| Carrier and SIM | |
| APK SHA-256 | |
| Signing certificate SHA-256 | |
| Desktop build | |
| Tester and date | |

## Install and restore

| Step | Expected | Pass/Fail | Notes |
| --- | --- | --- | --- |
| On the old development build, Projects → Export everything; save the bundle | The bundle is saved; the result names anything left out | | |
| Copy the bundle off the phone | A copy exists off the phone | | |
| Uninstall the development build; install 1.0.0 | Installs; the header shows MOBILE · 1.0.0 | | |
| Try to install a development or debug APK over 1.0.0 | Android refuses: the signatures differ | | |
| Projects → Restore from bundle…, choose the bundle | Restored counts match what was exported; nothing reported as kept or left out unexpectedly | | |
| Home and Analyze › Cellular after restore | The restored latest capture shows without restarting the app | | |
| Restore the same bundle again | Everything is reported as already present; nothing is duplicated | | |

## Home

| Step | Expected | Pass/Fail | Notes |
| --- | --- | --- | --- |
| Open Home with no capture | Cards say what is missing and how to get it; nothing is invented | | |
| Open Home after a capture | Cards show the capture's time and values, each labelled measured or unknown | | |
| Tap each card | Opens the matching Analyze module or page | | |

## Analyze

| Step | Expected | Pass/Fail | Notes |
| --- | --- | --- | --- |
| Cellular: grant permissions and choose a SIM | Capture becomes available; the readiness text says why when it is not | | |
| Cellular: Capture | A capture is saved with serving cell, signal values and, when allowed, location age and accuracy | | |
| Cellular: Show saved capture, details and raw JSON | Open and close without losing the capture | | |
| Cellular: Browse captured cells | Lists the captured cells; legacy cells are shown as reference only | | |
| Wi-Fi: open with Wi-Fi on and off | Shows the connection when Android reports it; says so when it does not; starts no scan | | |
| Network: run a test | Results and failures are shown with their limits | | |
| Equipment: connect Desktop over USB, then stop | Session starts only after on-phone pairing and stops cleanly; capture is blocked while it runs | | |

## Survey and a short walk

| Step | Expected | Pass/Fail | Notes |
| --- | --- | --- | --- |
| Start a survey and add three points | Each point has its capture, location age and note | | |
| Export the survey report | The report opens and its values match the points | | |
| Record a short walk (5 minutes outdoors) | Samples accumulate; stopping saves the walk | | |
| Turn the screen off and on during the walk | The walk keeps recording or says clearly that it stopped | | |

## Tools

| Step | Expected | Pass/Fail | Notes |
| --- | --- | --- | --- |
| Search for a calculator and run it | Result, inputs and limitations are shown | | |
| Copy a worksheet | The copied text has inputs, results and limitations | | |
| Favourite a tool, restart the app | The favourite is kept | | |
| Open a reference linked from a measurement | The reference opens at the matching entry | | |

## Projects

| Step | Expected | Pass/Fail | Notes |
| --- | --- | --- | --- |
| New project with name, site, notes and a typed location | Saved; the location is labelled as typed by the operator | | |
| Add a capture, a survey and a walk to the project | Each appears in the project | | |
| Export project; save with the file picker | Saved; the result names anything left out | | |
| Export everything | Saved; the result names anything left out | | |
| Rotate the phone while the file picker is open during an export | The export completes into the chosen file | | |
| Cancel the file picker | Says the export was cancelled; nothing is written | | |
| Restore from bundle…, then cancel the picker | Says the restore was cancelled; nothing changes | | |

## Desktop import into 1.1.0

| Step | Expected | Pass/Fail | Notes |
| --- | --- | --- | --- |
| Copy a project bundle to the PC; Surveys → Mobile projects… → Import project bundle… | Imports; counts match the phone's export | | |
| Import the same bundle again | Nothing new is added | | |
| Use a capture as diagnostic input | The Android diagnostic-input workflow opens with the capture; survey timing is kept for a 1.0.0 capture | | |
| Open a survey; attach a walk to a Desktop survey | Opens and attaches; walk timing and positions are marked unverified | | |

## Large text

| Step | Expected | Pass/Fail | Notes |
| --- | --- | --- | --- |
| Android font size at about 1.3×: visit every page and the project editor | No text is cut off; every control is reachable and at least finger-sized | | |
| Android font size at the largest setting (about 2.0×): repeat | As above; pages scroll instead of clipping | | |

## TalkBack

| Step | Expected | Pass/Fail | Notes |
| --- | --- | --- | --- |
| Turn on TalkBack; move through the bottom navigation | Each destination is announced by name | | |
| Capture on Analyze › Cellular with TalkBack | Every control is announced with a name; the result is read out | | |
| Create a project and export it with TalkBack | The editor fields, location choices and buttons are announced by name | | |

## Colour

Check that colour is never the only signal. Each item must also carry text or a shape.

| Step | Expected | Pass/Fail | Notes |
| --- | --- | --- | --- |
| Map: live and saved positions | Told apart by shape (circle and square), not only colour | | |
| Cellular gauges and the live dashboard | Each value is printed as a number with its unit | | |
| Wi-Fi channel chart | Networks and channels are labelled in text | | |
| GNSS sky plot | Satellites and constellations are labelled in text | | |
| Turn on a colour-correction or greyscale mode | Every page above remains readable | | |

## Large export

| Step | Expected | Pass/Fail | Notes |
| --- | --- | --- | --- |
| With many captures, surveys and a long walk stored, Export everything | Completes without the app closing; record the bundle size and time taken | | |
| Restore that bundle on a phone with no data | Completes; counts match | | |

## Battery and real telemetry

| Step | Expected | Pass/Fail | Notes |
| --- | --- | --- | --- |
| Record battery level, then a 30-minute walk outdoors | Record the battery used; the phone does not overheat | | |
| Compare captured serving-cell values with the phone's own field-test screen | Values agree, or the difference is recorded | | |
| Compare captured location with a known point | Distance recorded against the reported accuracy | | |
| Capture with no SIM, airplane mode, and location off in turn | Each says what is missing; nothing is invented | | |
