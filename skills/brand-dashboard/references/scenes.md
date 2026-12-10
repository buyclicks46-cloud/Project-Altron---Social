# Scenes

Chosen in step 4 from the business type. `build_dashboard.py` matches the keywords in `assets/scenes/scenes.json` against the channel audit's `business_category`, the brand file's `brand.category` and the brand name together (the audit's category can be broad, e.g. "Local Services B2C", while the brand file names the trade).

| Scene | Serves | Notes |
|---|---|---|
| `travel-agency` | travel, tour, visa, holiday, ticketing | office: four production desks, approval counter, job-cap tower, content-plan wall board, brand-library shelf, reviews sofa, plane for publishing, globe for results |
| `generic-office` (fallback) | everything else | same room and ids, globe replaced by a results screen. Say plainly that a bespoke scene is a separate build |

A bespoke scene for a new business type (clinic, restaurant, school, gym) is new decor and props on the same object ids; see `scene-spec.md`. Do not pretend a scene exists for a type that has none. `--scene <id>` forces one.

The mapping of objects to data is the same in every scene: the objects stand for the client's workflow (plan, production, approvals, caps, publishing, results, reviews), and the scene is the skin. When a client has operational data of its own (visa files, bookings, tables), that is a different data contract and needs its own object map; do not reuse these ids for numbers they do not mean.
