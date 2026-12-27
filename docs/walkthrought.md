# Irminsul walkthrough

Use a local replica set or Atlas, start Irminsul, and seed the fictional scenario before following the demo. Use `SEED_DEMO_PASSWORD` for the named accounts. [Local setup and sample credentials](../README.md#try-it-locally)

## Follow a harvest

1. Open `http://127.0.0.1:8000/`. Try the language selector, then sign in as `farmer3@demo.irminsul.test`.
2. Open **My batches** and select the delivered rice batch. Review the integrity status and the timeline. Use the QR card to open the public page in a private browser window.
3. On the public landing page, select **Verify a batch** and paste the same verification link or token. Compare the public timeline with the farmer view. The public view exposes the crop, district, harvest month and event timeline.
4. Sign in as `distributor2@demo.irminsul.test`. Open **Market** to browse listings, then **My deals** to see the seeded counter-offer.
5. Sign in as `operator@demo.irminsul.test`. In **Bookings**, review the booking queue. In **FreshTrack**, open Bardhaman Chamber 1 and inspect the temperature alert and its evidence. Acknowledging the alert changes its state.
6. Sign in as `admin@demo.irminsul.test`. Open **Reports** to review aggregate activity, CSV exports and chain anchors. Open **Emergencies** to see the simulated Ganga belt drill and its relocation options.

For the farmer tools, open **Weather** for a farm forecast and rule-based advisories, or **Mandi Prices** to compare the dated snapshot after entering a transport rate. **Screening** requires the optional ONNX model. [User guide](user-guide.md) · [AI setup](ai.md)

## Screenshots

The [screenshot gallery](screenshots/README.md) shows the public pages and the seeded workflows. The desktop landing page, mobile landing page and public verification form were captured from the consolidated frontend.
