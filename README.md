# **BookSense** 

## Overview
Traditional book recommendation systems rely heavily on rigid metadata: titles, authors, and strict genre categorizations. However, readers often search for books based on abstract concepts, specific atmospheric moods, or emotional trajectories (e.g., "A dystopian sci-fi with a melancholic, rainy atmosphere and deep existential dread"). 

**BookSense** was built to bridge this gap. It is a full-stack, AI-powered semantic search engine that leverages Natural Language Processing (NLP) to retrieve literature based on the *emotional* and *atmospheric* context of a user's query rather than simple keyword matching.

## Live Demo
[Try it Live → https://semantic-book-recommender-five.vercel.app/](https://semantic-book-recommender-five.vercel.app/)

## Key Features
- **Vibe-Based Search:** Search for books using natural language ("a cozy rainy mystery").
- **7-Vector Emotion Profiling:** Books are analyzed across 7 specific emotional axes.
- **Dynamic Corpus Expansion:** Live synchronization with the Google Books API.
- **Similarity Ranking:** Every result is ranked by cosine similarity between the query and the book, and the card shows it as a match percentage.
- **Fast Vector Search:** Saved books are matched by meaning through a local ChromaDB vector store.
- **Minimalist Aesthetic:** High-contrast, monochrome UI with glassmorphic elements.

## Core Methodology & Architecture

```mermaid
graph TD
    %% User Interaction
    U[User] -->|Natural Language Query| F(React Frontend)
    F -->|REST /recommend| B(FastAPI Backend)

    %% Backend Processing
    subgraph AI Engine [NLP Pipeline & Vector Space]
        B -->|Fetch Live Data| G[Google Books API]
        G -->|Raw Synopses| DP[Data Processor]
        
        DP -->|Text| M1[MiniLM-L3-v2 Model]
        M1 -->|384D Vector| V[(ChromaDB)]
        
        DP -->|Text| M2[DistilRoBERTa Emotion Model]
        M2 -->|7-Emotion Profile| V
    end

    %% Retrieval & Response
    B -->|Vector Search| V
    V -->|Saved Matches| B
    B -->|Rank all books by cosine similarity| B
    B -->|JSON Response| F
    F -->|Displays Bento Cards| U
    
    classDef primary fill:#f8fafc,stroke:#334155,stroke-width:2px,color:#0f172a;
    classDef secondary fill:#f1f5f9,stroke:#64748b,stroke-width:1px,color:#334155;
    classDef database fill:#e2e8f0,stroke:#475569,stroke-width:2px,color:#0f172a;
    
    class U,F primary;
    class B,DP,M1,M2 secondary;
    class V,G database;
```

The system is built on a modern, decoupled architecture featuring a Python/FastAPI backend for heavy NLP inference and a React/Tailwind frontend for a sleek, minimalistic user experience.

### 1. The NLP Pipeline (Backend)
- **Vector Embeddings (384-Dim):** User queries and book descriptions are passed through the `sentence-transformers/paraphrase-MiniLM-L3-v2` transformer model. This maps natural language into a dense 384-dimensional latent space where cosine similarity can be used to find contextually related texts.
- **7-Vector Affective Deconstruction:** To further refine matches, the system utilizes the `j-hartmann/emotion-english-distilroberta-base` model to analyze book synopses across a 7-emotion spectrum: *Joy, Sadness, Anger, Fear, Surprise, Disgust, and Neutral*. Each synopsis is split into sentences, every sentence is classified, and the book keeps the highest score for each emotion.
- **Dynamic Corpus Expansion:** The backend integrates directly with the Google Books API. On every query it fetches up to 30 live books, scores their emotions, and saves good new books to ChromaDB in a background thread. A book is saved only if its description has at least 30 words, its title and author are known, one non-neutral emotion scores above 0.2, and its ISBN is not already stored. The store is capped at 15,000 books; when full, the oldest saved books are removed first.
- **Similarity Ranking:** The query and every book (live and saved) are embedded into the same 384-dimensional space and ranked by cosine similarity. A book whose title exactly matches the query is placed first, and books by an author named in the query come next (for searches like "Agatha Christie"). Results are limited to the top 30 by default. If Google Books is unreachable, results come from ChromaDB only.
- **Vector Database:** Processed books, their embeddings and their 7 emotion scores are persistently stored in a local **ChromaDB** instance, so later searches can match them without calling Google Books again.

### 2. The User Interface (Frontend)
- **Minimalist Aesthetic:** The frontend is built with React and Tailwind CSS, adhering to a strict, high-contrast monochrome (slate/black/white) design system. It intentionally avoids cliché UI elements (like "AI sparkles" or bright gradients) in favor of a premium, editorial look.
- **Interactive Modals:** Powered by Framer Motion, book details open in responsive, glassmorphic modals that visualize the 7-emotion spectrum of the selected book.
- **Tone Sorting:** Choosing a tone re-sorts the current results in the browser by the matching emotion score, without a new request to the backend.

## Project Structure

### `/backend`
- `app/schemas.py`: The `Book` response model, including the 7 emotion scores and `match_score`.
- `app/main.py` & `app/api.py`: The FastAPI application entry points. Defines the REST API endpoints: `GET /recommend?query=...&category=...` (returns ranked books with emotion scores and a `match_score`) and `GET /categories`.
- `data/data_fetcher.py`: Handles asynchronous HTTP requests to the Google Books API to dynamically scrape book metadata, covers, and descriptions.
- `data/data_processor.py`: The core NLP engine. Initializes the HuggingFace pipelines for both semantic embeddings (MiniLM) and emotional classification (DistilRoBERTa). 
- `data/pipeline.py`: The orchestration script that ties fetching, NLP processing, and ChromaDB insertion together.
- `.env`: Stores environment variables (`GOOGLE_BOOKS_API_KEY`, and `ALLOWED_ORIGIN` for CORS).

### `/frontend`
- `src/App.jsx` & `src/main.jsx`: The root React components that manage the global search state and layout structure.
- `src/components/Hero.jsx`: The landing section containing the primary natural language search input.
- `src/components/FilterBar.jsx`: Lets users pick a genre (sent to the backend to narrow the search) and a tone such as Happy or Suspenseful. Tone re-sorts the results in the browser by the matching emotion score (for example, Suspenseful sorts by fear).
- `src/components/ResultsGrid.jsx`: Maps over the semantic search results and renders them dynamically.
- `src/components/BookCard.jsx`: The individual UI component for a book, displaying its cover, title, author, match percentage (cosine similarity to the query) and top two emotions.
- `src/components/BookModal.jsx`: A detailed pop-up view that renders the full synopsis and the 7-emotion bar chart analysis.
- `src/components/HowItWorks.jsx`: An infographic section explaining the architecture of the Neural Sentiment Engine to the end user.
- `src/index.css`: The global stylesheet containing the foundational Tailwind directives and custom CSS classes for the glassmorphic modals and hover effects.

## Setup & Installation

### Prerequisites
- Python 3.9+
- Node.js 18+
- npm or yarn

### 1. Backend Setup
Navigate to the backend directory and install the Python dependencies:
```bash
cd backend
python -m venv venv
source venv/bin/activate  # On Windows use `venv\Scripts\activate`
pip install -r requirements.txt
```

**Environment Variables:**
Create a `.env` file in the `/backend` directory and add your Google Books API key:
```env
GOOGLE_BOOKS_API_KEY="your_api_key_here"
# Optional: the frontend URL allowed by CORS (default "*")
ALLOWED_ORIGIN="http://localhost:5173"
```
Without an API key, Google Books uses a small shared daily quota; when it runs out, search falls back to the books already stored in ChromaDB.

Run the FastAPI server:
```bash
python -m uvicorn app.main:app --reload --port 8000
```
*The backend API will be available at http://localhost:8000*

### 2. Frontend Setup
Navigate to the frontend directory and install the Node dependencies:
```bash
cd frontend
npm install
```

Run the Vite development server:
```bash
npm run dev
```
Create `frontend/.env.local` with `VITE_API_URL=http://localhost:8000` to point the frontend at your local backend.

*The frontend application will be available at http://localhost:5173*

## Deployment
- **Backend:** Hugging Face Spaces (Docker). `backend/Dockerfile` downloads both models at build time and serves the API on port 7860. Pushing to this GitHub repository does not update the Space by itself; push the `backend/` folder to the Space as well.
- **Frontend:** Vercel, with `VITE_API_URL` set to the Space URL.
- **Docker Compose:** `docker-compose up` runs the backend on port 8000 and the frontend on port 3000.

## Future Scope
- **Cloud Vector Scaling:** Migrating the local ChromaDB instance to a managed cloud vector database (e.g., Pinecone) to support a massive global book corpus.
- **User Feedback Loop:** Implementing reinforcement learning by allowing users to "thumbs up/down" recommendations to fine-tune the emotional weights.
- **Custom LLM Fine-tuning:** Training a specialized language model exclusively on literary critiques to produce even more accurate atmospheric embeddings.

---
*Built by Sunny Kant Kumar*

