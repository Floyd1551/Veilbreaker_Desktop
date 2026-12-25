# Owner hardware and plans

Internal planning note. It is not shipped with the application. Updated 2026-12-25.

The in-app Hardware catalog and `docs/hardware-roadmap.md` describe device families in neutral terms. This note records the owner's own equipment, which sets the order of the hardware queue.

- **Spectrum receiver:** a HackRF One. HackRF field checks come first (1.0 field acceptance worksheet).
- **Planned:** a USRP B210 for a private cellular deployment. While it serves that network it cannot sweep, and readiness says so. Qualify it against the HackRF when it arrives.
- **Cellular routers on hand:**
  - Cradlepoint W1850.
  - A Sierra Wireless AirLink reported as "AV50". No AirLink AV50 is published, so the nearest models are the RV50, RV50X and RV55. Confirm the model on its label.
  - A third router, brand and model still to identify.
- **Router work:** read-only status through local pages or SNMP, with credentials entered for each session and never stored. Design it once the models are confirmed.
