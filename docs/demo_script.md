# ParkSmart AI — Hackathon Demonstration Script (Nagpur)

1. **Problem Framing:** Open Nagpur's **Sitabuldi Main Road** on the map (`21.1449, 79.0846`) and highlight the `[DEMO] Sitabuldi Main Road No-Parking Stretch` (`PROHIBITED`, red marker). Explain how drivers cruise congested main roads unaware of nearby side-lane bays.
2. **Side-Lane Discovery:** Click **Sitabuldi** (or search **Dharampeth** / **Sadar**). Show nearby side-lane markers:
   - Green: Verified available parking (`[DEMO] Sitabuldi Tekdi Side-Lane Bay`)
   - Grey: Unverified location (`[DEMO] Laxmi Bhavan Adjacent Lane`)
   - Amber: Stale observation (`[DEMO] Dharampeth Old Market Lane`)
   - Red: Full or prohibited locations
3. **Intelligent Recommendation:** Highlight the top AI recommendation banner showing the `0.30D + 0.30A + 0.25C + 0.15L` score, available bays, confidence %, and verified legal badge.
4. **Navigation:** Click **Navigate** to fetch the OpenStreetMap OSRM route geometry, distance, and estimated travel time (plus Google Maps / OSM external handoff).
5. **Live Availability Report:** Click **Report availability** on a bay, submit a new count, and show the updated space count, confidence score, and `"Updated Just now"` timestamp.
6. **Admin Verification & Analytics:** Sign in on `/admin`, inspect the **Utilization Analytics** tab (clearly distinguishing `DEMO / SIMULATED` records from real field-verified entries), approve/reject a report in **Availability Reports**, and verify/update a parking bay.
