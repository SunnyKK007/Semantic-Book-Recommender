---
title: Semantic Book Recommender API
emoji: "📚"
colorFrom: purple
colorTo: blue
sdk: docker
pinned: false
app_port: 7860
---

# Semantic Book Recommender — Backend API

FastAPI backend powering the Semantic Book Recommender.

**Endpoints:**
- `GET /` — Health check
- `GET /recommend?query=...&category=...&limit=30` — Books ranked by cosine similarity to the query, with 7 emotion scores and a `match_score`
- `GET /categories` — List of supported categories

Built with FastAPI, HuggingFace Transformers, LangChain, and ChromaDB.
