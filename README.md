# Integration 10 — Dockerize the Four-Service Stack

Compose the Lab's FastAPI backend and Next.js frontend with
**containerized Neo4j and Weaviate** into a one-command Dockerized
stack delivered as a 3-Team-Member team.

> Read the full Integration guide on the cohort site:
> <https://LevelUp-Applied-AI.github.io/aispire-14005-pages/modules/module-10/a0cae6a2>
>
> Team-facing spec:
> <https://LevelUp-Applied-AI.github.io/aispire-14005-pages/modules/module-10/4ba363ed>

## Team Roles

See [TEAM.md](TEAM.md) for role assignments and the per-role file
checklist. See [CONTRIBUTING.md](CONTRIBUTING.md) for the internal-PR
review convention and the contract-change protocol.

## Starter Layout

```
api/                      Pre-implemented FastAPI backend (do not modify
                          unless extending; the Backend lead extends here)
web/                      Pre-implemented Next.js frontend
docker-compose.yml        Skeleton — Infra-Integration lead authors
scripts/
  seed_neo4j.sh           Stub — Infra-Integration lead authors
  seed_weaviate.sh        Stub — Infra-Integration lead authors
  healthcheck_stack.sh    Stub — Infra-Integration lead authors
.env.example              Placeholder credentials
TEAM.md                   Team roster — team fills in
CONTRIBUTING.md           Branch convention + internal-PR protocol
```

## Bring up the stack (runbook)

### Prerequisites
- Docker Desktop running (WSL2 backend on Windows).
- Git installed.

### Steps

1. **Clone the team fork** (skip if already cloned):
```bash
   git clone https://github.com/<team-fork-owner>/m10-i10-team-N.git
   cd m10-i10-team-N
```

2. **Create your local `.env` from the template, then fill in the password:**
```bash
   cp .env.example .env
```
   Edit `.env` and set a real value for `NEO4J_PASSWORD` (and update the
   matching half of `NEO4J_AUTH=neo4j/<same password>`). Never commit `.env`
   — it is `.gitignore`'d.

3. **Bring up the stack:**
```bash
   docker compose up -d --build
```
   First build pulls large Python ML dependencies (torch, transformers,
   sentence-transformers, spaCy) — expect 15–30+ min on a cold Docker
   cache depending on connection speed. Subsequent builds are cached and
   much faster.

4. **Wait for all four services to report healthy:**
```bash
   docker compose ps
```
   Re-run until `api`, `web`, `neo4j`, and `weaviate` all show
   `(healthy)`. The `api` service loads spaCy + flan-t5-base on first
   boot and can take several minutes — its healthcheck `start_period`
   is set generously to accommodate this.

5. **Seed the graph and vector store:**
```bash
   bash scripts/seed_neo4j.sh
   bash scripts/seed_weaviate.sh
```
   Both scripts are idempotent — safe to re-run without duplicating
   data. Run them from the repo root (where `docker-compose.yml` lives).

6. **Run the demo curl:**
```bash
   curl -s -X POST http://localhost:8000/rag/answer \
     -H 'Content-Type: application/json' \
     -d '{"question": "How do I prep ginger for stir-fry?"}'
```
   Expect HTTP 200 with a non-empty `citations` array and a `confidence`
   greater than 0.

   > **Windows / Git Bash note:** if any command involving a path
   > starting with `/` gets mis-translated to a Windows path (e.g.
   > `/app/...` → `C:/Program Files/Git/app/...`), prefix the command
   > with `MSYS_NO_PATHCONV=1`.

7. **Open the web UI:**
   Navigate to <http://localhost:3000/rag> in a browser, submit the
   seeded question **"Find Sichuan recipes that use ginger"**, and
   confirm a cited answer renders with at least one `[N]`-style
   citation marker.

8. **Tear down:**
```bash
   docker compose down -v
```
   This removes containers, the network, and named volumes
   (`neo4j_data`, `weaviate_data`) for a clean slate. Re-running step 3
   onward from empty volumes should reproduce the same healthy stack.

## Submission

Team submission (one per team): the team submitter pastes the team
fork's main-branch URL into TalentLMS → Module 10 → Integration Task.

Per-Team-Member participation confirmation (one per Team Member): each
Team Member separately submits a TalentLMS checkbox confirming
participation, naming their assigned role, and naming the files they
authored.

---

## License

This repository is provided for educational use only. See
[LICENSE](LICENSE) for terms. You may clone and modify this repository
for personal learning and practice, and reference code you wrote here
in your professional portfolio. Redistribution outside this course is
not permitted.
