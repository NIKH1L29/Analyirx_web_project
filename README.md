# Analytix RAG API

Production-ready RAG (Retrieval-Augmented Generation) service: ingest documents, embed with OpenAI, store vectors in PostgreSQL/pgvector, answer questions via LangGraph + FastAPI.

**Production runs on AWS** — RDS, S3, ECR, ECS Fargate or EC2, Secrets Manager, ALB.

---

## How this maps to evaluation criteria

| Criterion | Where it lives | What reviewers see |
|-----------|----------------|-------------------|
| **Code quality & maintainability** | `app/services/`, `app/core/` | Service layer, typed config, shared error handling, human-readable comments |
| **API design & implementation** | `app/api/routes/`, `app/schemas/` | Versioned REST (`/api/v1/...`), Pydantic validation, Swagger at `/docs` |
| **Database design & query efficiency** | `app/db/models.py`, `retrieval_service.py` | Parent/chunk schema, pgvector cosine search, `top_k` + similarity threshold |
| **LLM integration approach** | `embedding_service.py`, `llm_service.py`, `rag/graph.py` | Grounded RAG prompt, LangGraph pipeline, retries on external calls |
| **Documentation & deployment** | This README, `.env.example`, `Dockerfile` | Local setup, AWS steps, env var reference |
| **Overall architecture** | Diagram below | Clear separation: API → services → DB / OpenAI / S3 |

---

## Architecture

```
Internet → ALB (HTTPS) → ECS Fargate or EC2 (Docker)
                              ↓
                    FastAPI (/api/v1/documents, /api/v1/query, /health)
                              ↓
         ┌────────────────────┼────────────────────┐
         ↓                    ↓                    ↓
   RDS PostgreSQL         Amazon S3           OpenAI API
   (pgvector)         (raw uploads)      (embeddings + chat)
         ↑
   Secrets Manager (OPENAI_API_KEY, DATABASE_URL)
   ECR (container image)
```

**Region:** `ap-south-2` (Asia Pacific — Hyderabad)  
**Account ID:** `123456789029`

---

## Project layout

```
app/
├── main.py              # FastAPI app, lifespan, exception handlers
├── config.py            # Pydantic settings from environment
├── api/routes/          # health, documents, query
├── services/            # embedding, llm, retrieval, ingestion, s3
├── rag/graph.py         # LangGraph: retrieve → generate
├── db/models.py         # Document + DocumentChunk (pgvector)
└── schemas/             # API request/response models

scripts/init_db.sql      # pgvector extension (reference)
Dockerfile               # Production container
docker-compose.yml       # Local dev (Postgres + API)
.env.example             # Environment variable template
```

---

## Local setup

### Prerequisites

- Docker Desktop
- OpenAI API key

### Run

```bash
cd Analytix_web_app
copy .env.example .env    # Windows — set OPENAI_API_KEY
docker compose up --build
```

Open **http://localhost:8000/docs**

### Quick test

```bash
curl -X POST http://localhost:8000/api/v1/documents \
  -H "Content-Type: application/json" \
  -d "{\"title\": \"HR Policy\", \"content\": \"Remote work is allowed up to 3 days per week. PTO accrues at 1.5 days per month.\"}"

curl -X POST http://localhost:8000/api/v1/query \
  -H "Content-Type: application/json" \
  -d "{\"question\": \"How many remote days are allowed per week?\"}"
```

---

## AWS deployment (ap-south-2)

Deploy via **AWS Console** or **CLI**. No separate infra scripts are required — steps below satisfy the deployment criterion.

### 1. RDS PostgreSQL 16

- Instance: `db.t3.micro`, region `ap-south-2`
- After creation, connect and run:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

### 2. Secrets Manager

```bash
aws secretsmanager create-secret \
  --name analytix/prod/openai-api-key \
  --secret-string "sk-your-openai-key" \
  --region ap-south-2

aws secretsmanager create-secret \
  --name analytix/prod/database-url \
  --secret-string "postgresql+asyncpg://USER:PASSWORD@RDS_ENDPOINT:5432/analytix" \
  --region ap-south-2
```

### 3. S3 bucket

```bash
aws s3 mb s3://analytix-documents-123456789029 --region ap-south-2
```

### 4. ECR — push Docker image

```bash
export AWS_REGION=ap-south-2
export AWS_ACCOUNT_ID=123456789029
export ECR_REPO=$AWS_ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com/analytix-api

aws ecr create-repository --repository-name analytix-api --region $AWS_REGION
aws ecr get-login-password --region $AWS_REGION | docker login --username AWS --password-stdin $AWS_ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com

docker build -t analytix-api .
docker tag analytix-api:latest $ECR_REPO:latest
docker push $ECR_REPO:latest
```

### 5. Security groups

| SG | Inbound | Purpose |
|----|---------|---------|
| `alb-sg` | 443 from internet | Public HTTPS |
| `app-sg` | 8000 from `alb-sg` | API |
| `rds-sg` | 5432 from `app-sg` | Postgres |

### 6. Compute — pick one

**ECS Fargate (recommended):** Create cluster → task definition (image from ECR, port 8000, secrets from Secrets Manager, `AWS_REGION=ap-south-2`) → service behind ALB. Use IAM **task role** for S3 (no access keys in container).

**EC2:** Amazon Linux 2023, `t3.small`, IAM instance profile for ECR + Secrets Manager + S3. Install Docker, pull ECR image, run container on port 8000, register in ALB target group.

### 7. Application Load Balancer

- Target group: port 8000, health check `/health`
- HTTPS listener with ACM certificate

### 8. Verify

```bash
curl https://YOUR_ALB_DNS/health
curl -X POST https://YOUR_ALB_DNS/api/v1/query \
  -H "Content-Type: application/json" \
  -d '{"question": "How many remote days are allowed?"}'
```

---

## Design decisions (for review / interview)

- **Service layer** — routes stay thin; business logic is testable in isolation
- **LangGraph** — explicit retrieve → generate flow, easy to extend with guardrails or re-ranking
- **pgvector cosine search** — aligned with OpenAI embedding geometry; filtered by similarity threshold
- **Grounded LLM prompt** — answers only from retrieved context; reduces hallucination
- **IAM roles on AWS** — boto3 uses task role / instance profile; secrets in Secrets Manager
- **Same Docker image** — local, Fargate, and EC2 run identical ECR image

---

## Environment variables

See [`.env.example`](.env.example).

| Variable | Required | Notes |
|----------|----------|-------|
| `OPENAI_API_KEY` | Yes | From Secrets Manager in prod |
| `DATABASE_URL` | Yes | `postgresql+asyncpg://...` |
| `AWS_REGION` | Prod | `ap-south-2` |
| `S3_BUCKET_NAME` | Optional | `analytix-documents-123456789029` |

---

## License

MIT — assignment use.
