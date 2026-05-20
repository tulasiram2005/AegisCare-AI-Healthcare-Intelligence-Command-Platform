# Healthcare Intelligence Platform
## Virtue Foundation × Databricks × Accenture Hackathon

An enterprise-grade, AI-powered healthcare intelligence operating system for detecting medical deserts,
parsing unstructured facility data, and enabling NGO operational planning across Ghana.

---

## Architecture

```
Next.js 15 Frontend (TypeScript · React Query · Tailwind)
     │  REST/JSON
FastAPI Backend (Python 3.11 · async · Pydantic v2)
     │
     ├── LangGraph Agent Pipeline (5 agents · stateful · MLflow-traced)
     │   ├── 1. DocumentParserAgent   → extracts specialties, equipment, procedures, staffing
     │   ├── 2. ValidationAgent       → detects ICU-without-O₂, impossible claims, contradictions
     │   ├── 3. CapabilityReasonerAgent → downgrades unsupported claims, infers true care level
     │   ├── 4. DesertDetectorAgent   → computes 0-10 desert index, specialty gap analysis
     │   └── 5. NGOPlannerAgent       → ranked evidence-backed deployment recommendations
     │
     ├── FAISS Vector Store + sentence-transformers (384-dim, cosine similarity)
     │   └── Hybrid retrieval · metadata filtering · reranking · provenance tracking
     │
     ├── PostgreSQL (facilities · idp_results · desert_scores · anomalies · document_chunks)
     ├── Redis (Celery broker · response caching)
     └── MLflow (experiment tracking · per-step audit trails · agent input/output artifacts)
```

---

## Quick Start

```bash
# 1. Clone and configure
git clone <repo>
cd healthcare-intelligence-platform
cp .env.example .env
# → Edit .env: add your ANTHROPIC_API_KEY

# 2. Start all services
docker compose up -d

# 3. Run database migrations
docker compose exec backend alembic upgrade head

# 4. Ingest demo Ghana dataset
docker compose exec backend python scripts/ingest_dataset.py --demo

# 5. Access the platform
#   Frontend:  http://localhost:3000
#   API docs:  http://localhost:8000/docs
#   MLflow:    http://localhost:5000
```

---

## Key API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/idp/parse` | Run full IDP agent pipeline on raw facility text |
| POST | `/api/v1/idp/query` | Natural language NGO planning query |
| GET | `/api/v1/facilities` | List/search facilities |
| GET | `/api/v1/analytics/metrics/overview` | Dashboard metrics |
| GET | `/api/v1/analytics/regions` | Regional healthcare summaries |
| GET | `/api/v1/analytics/deserts` | Desert index rankings |
| GET | `/api/v1/analytics/anomalies` | Live anomaly feed |
| GET | `/api/v1/analytics/geospatial/facilities` | Map-ready facility coordinates |

---

## Running Tests

```bash
cd apps/backend
pip install -r requirements-dev.txt
pytest tests/unit/ -v
```

---

## Project Structure

```
healthcare-intelligence-platform/
├── apps/
│   ├── backend/
│   │   ├── app/
│   │   │   ├── agents/          # 5 LangGraph agents + orchestrator + state
│   │   │   ├── api/routes/      # FastAPI routes: facilities, idp, analytics, health
│   │   │   ├── core/            # config, logging, celery
│   │   │   ├── db/              # SQLAlchemy models, migrations (Alembic)
│   │   │   ├── schemas/         # Pydantic v2 request/response contracts
│   │   │   ├── services/rag/    # embedder, chunker, FAISS vector store
│   │   │   └── tasks/           # Celery background tasks
│   │   ├── scripts/             # Dataset ingestion script
│   │   └── tests/               # unit + integration tests
│   └── frontend/
│       └── src/
│           ├── api/             # Typed axios API client
│           ├── app/             # Next.js App Router pages
│           └── components/      # AgentTrace, IDPPanel, NGOCopilot, UI primitives
├── infrastructure/
│   └── docker/postgres/         # DB init SQL
└── docker-compose.yml
```

---

## Evaluation Criteria Alignment

| Criterion | Implementation |
|-----------|---------------|
| **Technical Accuracy (35%)** | LangGraph pipeline with 5 specialized agents; infrastructure dependency validation rules; contradiction detection; confidence scoring; anomaly flagging |
| **IDP Innovation (30%)** | Schema-driven extraction via Claude claude-sonnet-4-20250514; medical ontology matching; multi-pass validation; capability downgrade reasoning; semantic chunking by medical domain type |
| **Social Impact (25%)** | 4-dimension desert index (emergency/specialty/infrastructure/geography); regional gap analysis; NGO deployment recommendations grounded in real facility data |
| **User Experience (10%)** | Clean dark-mode dashboard; IDPPanel with live pipeline steps; NGOCopilot natural language interface; AgentTrace explainability with step-level citations |

---

## Hackathon Differentiators

1. **Real reasoning, not lookup** — The pipeline genuinely infers that an ICU claim is unsupported by tracing the dependency chain: no anesthesiologist → no O₂ infrastructure → unreliable power → ICU downgraded to observation ward.

2. **Row-level citations** — Every agent step logs which facility text chunks (with FAISS similarity scores) drove its conclusions. MLflow captures the full audit trail.

3. **Stateful multi-agent graph** — LangGraph ensures agents share accumulated context (not just final outputs), so the NGO Planner sees the validated + reasoned capability assessment, not raw text.

4. **Production architecture** — Async FastAPI, async SQLAlchemy, proper connection pooling, Celery for background ingestion, FAISS persistence, Alembic migrations — this is deployable, not demo code.
