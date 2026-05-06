# Review — Smart City Structural Health Monitoring Platform (Xynix_Project)

> **Note:** Folder was renamed from `Xinyx_Project` → `Xynix_Project` on 2026-04-13
> to match the actual competition name (Xynix Innovation Competition).

**Reviewed:** 2026-04-13
**Scope:** code quality + README/recruiter presentation + resume-fit framing

---

## TL;DR

This is the stronger of your two CV pieces in **scope and ambition**. It's a real
streaming-data pipeline (MQTT → Kafka Connect → Kafka → stream processor →
TimescaleDB → FastAPI + Grafana) wrapped around a unique, hard-to-fake personal
narrative — the ESP32 hardware you actually built for the Xynix Innovation
Competition representing UP Diliman. That hardware-to-cloud story is your single
best resume hook across all your projects. Don't bury it.

**Best fit for:** Data Engineer, Streaming/Platform Engineer, IoT Engineer, or
Backend Engineer roles. Also strong for any Filipino-market role where the
"Pasig River + UP Diliman" framing lands.

---

## Strengths

### The narrative (★★★★★ — this is your moat)
- **Real hardware backstory.** Most portfolio streaming projects are pure
  simulation. Yours starts with: "I built an ESP32 device that does FFT on knock
  tests and runs an edge ML model — this platform is the cloud layer for it."
  That's a memorable story 90% of candidates can't tell.
- The Xynix Innovation Competition + UP Diliman context is a recruiter magnet
  for both technical credibility and personal differentiation.
- The "Pasig River" geographic anchor makes it concrete and locally relevant.

### Architecture (★★★★★)
- Genuine streaming pipeline, not a thin batch wrapper:
  Mosquitto → Kafka Connect → Kafka → Python consumer → TimescaleDB.
- **Correct** technology choices for IoT: MQTT for the edge, Kafka for durability,
  TimescaleDB for time-series storage with continuous aggregates.
- Architecture doc (`docs/architecture.md`) explicitly justifies each choice
  ("Why MQTT + Kafka, not just Kafka?"). This is exactly what interviewers want.
- Service decomposition is sensible — sensor_simulator, stream_processor,
  alert service, and API are separate concerns with their own Dockerfiles.

### Code quality (★★★★☆)
- `stream_processor/processors.py` (342 lines): **proper logging** via
  `logging.getLogger(__name__)`, type hints, threshold constants pulled to module
  level (`DEGRADATION_SPIKE_THRESHOLD = 10.0`). Clean.
- `api/main.py` uses **modern FastAPI patterns**: async lifespan context manager
  for DB pool init/teardown, CORS middleware, 4 routers under `/api/v1`,
  proper `/health` endpoint, OpenAPI docs at `/docs` and `/redoc`.
- Async DB pool (`asyncpg`) — not the sync `psycopg2` shortcut most portfolios use.
- pydantic-settings for config — current best practice.

### Sensor simulator (★★★★★)
The simulator is more sophisticated than most "real" sensors I've seen in demos:
- 50 sensors across 3 zones with realistic degradation patterns.
- Weather-correlated readings (rain effects).
- Battery model with solar charging.
- ~2% anomaly injection + sensor failure simulation.
- Accelerated demo mode (`SIMULATION_ACCELERATED=true`).

This isn't filler — it's the kind of thing that makes the demo *actually
demonstrate something* in 5 minutes.

### Testing (★★★★☆)
- pytest with `pytest-asyncio`, `pytest-mock`, `hypothesis` (property-based!).
- Tests cover simulator, processor, API, and alert service — all four layers.
- Coverage tooling (`pytest-cov`) is in deps, suggesting you actually ran it.

### Documentation (★★★★★)
- README has Mermaid architecture diagram, tech stack table with explicit "Why"
  column, full API endpoint list, JSON schema example, classification levels
  table, demo walkthrough, and accelerated mode instructions.
- `docs/architecture.md` includes a production-scaling section with a Kubernetes
  diagram and security architecture. Most portfolios have nothing like this.

---

## Weaknesses & risks

### 🔴 Security & secrets

1. **`config/mosquitto/password.txt` is committed.** Even if it's a dev password,
   this is a bad signal — recruiters running `git log` will see it. Move to
   `.env.example` documentation only, generate at runtime via the existing
   `scripts/generate-mosquitto-password.sh`.

2. **CORS allows all origins** (`allow_origins=["*"]`). The code comment
   acknowledges "In production, specify allowed origins" — good. But add this
   caveat to the README's "Security Considerations" so it's visible to a
   reviewer skimming.

### 🟡 Repo hygiene

3. **`__pycache__/` and `.pytest_cache/` are committed** in multiple subdirectories.
   Same fix as the AE project: gitignore + untrack.

4. **Embedded `.git/`** — like AE, this is its own git repo. Decide whether to
   keep them as separate repos or consolidate.

### 🟡 Stream processor depth

5. **No state persistence for rolling windows.** `processors.py` keeps per-sensor
   state in memory (`defaultdict`). If the consumer restarts, the 24h window is
   lost. For a portfolio project this is fine — but mention it explicitly in the
   README's "limitations" or "future work" so it doesn't look like an oversight
   you missed.

6. **No `dataclasses` / Pydantic on the processor models** — the file imports
   from `.models` so they may be there, but if not, this is an easy upgrade
   that makes the code feel more typed.

### 🟡 README polish

7. The README is excellent but **doesn't show a screenshot of the Grafana
   dashboard**. Same advice as for AE: one screenshot at the top transforms
   perception. The Grafana geomap with sensors along the Pasig River would be
   *especially* striking.

8. The "Background" section is your strongest paragraph — consider promoting
   parts of it into the project's one-line description on GitHub. Currently
   the GitHub blurb is probably "A complete streaming data platform..." when
   it could lead with "Cloud platform for an ESP32 structural-health monitor I
   built for the Xynix Innovation Competition."

9. "Skills Demonstrated" mentions "exactly-once processing" but kafka-python
   doesn't natively give exactly-once. Be careful with this claim — Flink would,
   plain kafka-python is at-least-once. Either soften the language or add a
   transactional producer pattern.

### 🟡 Naming inconsistency

10. The folder is `Xinyx_Project` but everything inside says **Xynix** (Xynix
    Innovation Competition, xynix-shm-platform). One of these is a typo.
    *Xynix* appears more often and matches the competition name — consider
    renaming the folder to `Xynix_Project` for consistency. (Worth confirming
    with you before doing it.)

---

## Resume-fit framing

### Strong bullet candidates
> Built a real-time IoT streaming platform (MQTT → Kafka → kafka-python →
> TimescaleDB → FastAPI/Grafana) as the cloud layer for an ESP32-based structural
> health sensor I designed for the Xynix Innovation Competition (UP Diliman).
> Simulates 50 sensors across the Pasig River with realistic degradation,
> weather correlation, and anomaly injection.

> Designed a multi-rule streaming anomaly detection pipeline in Python with
> per-sensor rolling-window state, surfacing alerts via Kafka topic, REST API,
> Grafana dashboards, and webhook (Slack) notifications.

> Implemented a TimescaleDB schema with hypertables, continuous aggregates
> (1h/1d/zone), and dimension tables for an end-to-end time-series analytics
> use case.

> Built a FastAPI service with async lifespan management, asyncpg connection
> pooling, modular routers, OpenAPI docs, and a `/health` endpoint backed by
> live database checks.

### Interview talking points
- **MQTT vs. Kafka — when do you need both?** Your architecture doc has the
  answer. Memorize it.
- **Why TimescaleDB over InfluxDB?** Same — your doc nails it.
- **What does the rolling-window state look like in memory?** Walk through the
  `defaultdict` pattern in `processors.py`. Be ready to discuss the failure mode
  if the consumer crashes.
- **How would you scale to 1000 sensors?** The architecture doc literally has
  this section. Read it before any interview.
- **Edge ML on ESP32 — what model? What size? How did you fit it?** The hardware
  story is your differentiator; have the technical specifics ready.

---

## Quick wins (in priority order)

1. **Take a screenshot of the Grafana geomap** with sensors along the Pasig River.
   Embed at the top of the README. This is the single highest-ROI change.
2. **Remove `password.txt`** from the repo, document the regen script in the
   README instead.
3. **Add `__pycache__/` etc. to `.gitignore`** and untrack.
4. **Add a "Limitations" section** to the README acknowledging in-memory state
   and at-least-once semantics — turns a weakness into a sophistication signal.
5. **Resolve Xinyx vs. Xynix naming** (folder vs. internal docs).
6. **Promote the hardware backstory** to the GitHub repo description.

---

## Score (subjective, 1–5)

| Dimension | Score | Note |
|---|---|---|
| Architecture | 5 | Real streaming, not a fake one |
| Code quality | 4 | Modern FastAPI + proper logging — only secrets and hygiene drag it |
| Testing | 4 | Good breadth, hypothesis is a nice touch |
| Documentation | 5 | Architecture doc + Mermaid + tech-choice rationale = top tier |
| Resume framing | 5 | The hardware story is unmatched in your portfolio |
| **Overall** | **4.6** | Your single strongest portfolio piece. Lead with this one. |

---

## Comparison to AE_internship (one-liner)

> **AE_internship** shows you can model and test data thoughtfully (analytics
> engineer track). **Xinyx_Project** shows you can architect and build a
> distributed system end-to-end, with a real hardware story behind it
> (data/platform engineer track). Lead with Xinyx; use AE as the supporting
> "I also know dbt and SPC" piece.
