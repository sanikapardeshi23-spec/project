# AI Agent Platform

Monorepo with three services:

| Directory | Stack |
|-----------|-------|
| `backend/` | FastAPI, Pydantic v2, Supabase |
| `frontend/` | Next.js 14, TypeScript, Tailwind, shadcn/ui |
| `agent/` | LangChain, LangGraph, Langfuse, LiteLLM |

## Project layout

```
ai-agent-platform/
├── .cursor/rules/   # Cursor AI rules per service
├── backend/
├── frontend/
└── agent/
```

## Getting started

### Backend

```bash
cd backend
uvicorn main:app --reload
pytest tests/
```

### Frontend

```bash
cd frontend
npm run dev
```

Set `NEXT_PUBLIC_API_URL` to point at the backend.

### Agent

Configure Langfuse and LiteLLM env vars, then run the agent entrypoint from `agent/`.
