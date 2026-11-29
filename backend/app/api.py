import threading
from typing import List, Optional

import numpy as np
from fastapi import APIRouter
from langchain_chroma import Chroma

from app.schemas import Book
from data.data_fetcher import GoogleBooksFetcher
from data.data_processor import DataProcessor

router = APIRouter()

# Load both models once at startup.
processor = DataProcessor(persist_directory="./chroma_db")

db_books = Chroma(
    embedding_function=processor.embedding_function,
    persist_directory=processor.persist_directory
)

EMOTIONS = ["joy", "sadness", "anger", "fear", "surprise", "disgust", "neutral"]

CAT_MAP = {
    "Fiction": "subject:fiction",
    "Nonfiction": "subject:nonfiction",
    "Mystery": "subject:mystery",
    "Thriller": "subject:thriller",
    "Horror": "subject:horror",
    "Sci-Fi": "subject:science fiction",
    "Fantasy": "subject:fantasy",
    "Romance": "subject:romance",
    "Adventure": "subject:adventure",
    "Drama": "subject:drama",
    "Comedy": "subject:humor",
    "History": "subject:history",
    "Biography": "subject:biography",
    "Memoir": "subject:autobiography",
    "Business": "subject:business",
    "Self-Help": "subject:self-help",
    "Psychology": "subject:psychology",
    "Philosophy": "subject:philosophy",
    "Science": "subject:science",
    "Technology": "subject:computers",
    "Health": "subject:health",
    "Cooking": "subject:cooking",
    "Travel": "subject:travel",
    "Art": "subject:art",
    "Music": "subject:music",
    "Sports": "subject:sports",
    "Poetry": "subject:poetry",
    "Comics": "subject:comics",
    "Children": "subject:juvenile",
    "Young Adult": "subject:young adult",
    "Religion": "subject:religion",
    "True Crime": "subject:true crime"
}
KEYWORD_MAP = {
    "Fiction": ["fiction", "novel", "literature"],
    "Nonfiction": ["nonfiction", "fact", "history", "biography", "science"],
    "Mystery": ["mystery", "detective", "crime"],
    "Thriller": ["thriller", "suspense", "espionage"],
    "Horror": ["horror", "scary", "ghost"],
    "Sci-Fi": ["science fiction", "sci-fi", "space", "future"],
    "Fantasy": ["fantasy", "magic", "wizard"],
    "Romance": ["romance", "love"],
    "Adventure": ["adventure", "action"],
    "Drama": ["drama", "play"],
    "Comedy": ["comedy", "humor", "funny"],
    "History": ["history", "past"],
    "Biography": ["biography", "autobiography", "memoir"],
    "Memoir": ["memoir", "autobiography"],
    "Business": ["business", "economics", "finance"],
    "Self-Help": ["self-help", "improvement", "guide"],
    "Psychology": ["psychology", "mental"],
    "Philosophy": ["philosophy", "thought"],
    "Science": ["science", "physics", "biology", "chemistry"],
    "Technology": ["technology", "computer", "coding", "digital"],
    "Health": ["health", "fitness", "medicine", "wellness"],
    "Cooking": ["cooking", "food", "recipes", "culinary"],
    "Travel": ["travel", "journey", "guide"],
    "Art": ["art", "design", "painting"],
    "Music": ["music", "song", "band"],
    "Sports": ["sports", "athlete", "game"],
    "Poetry": ["poetry", "poem", "verse"],
    "Comics": ["comics", "graphic novel", "manga"],
    "Children": ["juvenile", "children", "kids"],
    "Young Adult": ["young adult", "teen", "ya"],
    "Religion": ["religion", "spiritual", "faith", "theology"],
    "True Crime": ["crime", "murder", "forensic"]
}


def _book_text(title: str, authors: str, description: str) -> str:
    """Same text format that is embedded and stored in ChromaDB."""
    return f"Title: {title}. Author: {authors or 'Unknown'}. Description: {description}"


def _cosine_scores(query_vec: np.ndarray, vectors) -> List[float]:
    """Cosine similarity between the query vector and each book vector."""
    if len(vectors) == 0:
        return []
    matrix = np.asarray(vectors, dtype=float)
    norms = np.linalg.norm(matrix, axis=1) * np.linalg.norm(query_vec)
    norms[norms == 0] = 1e-12
    return (matrix @ query_vec / norms).tolist()


def _description_from_stored_text(text: str, isbn: str) -> str:
    """
    Return only the description from a stored ChromaDB document.
    New books are stored as 'Title: ... Author: ... Description: ...';
    older imported books are stored as '<isbn13> <description>'.
    """
    marker = "Description: "
    if marker in text:
        return text.split(marker, 1)[1].strip()
    return text.replace(isbn, "", 1).strip()


def _score_live_books(query_vec: np.ndarray, live_books: List[dict]) -> List[Book]:
    """Embed live Google Books results and score them against the query."""
    texts = [_book_text(b["title"], b.get("authors", ""), b["description"]) for b in live_books]
    scores = _cosine_scores(query_vec, processor.embedding_function.embed_documents(texts))

    books = []
    for b_dict, score in zip(live_books, scores):
        books.append(Book(
            isbn13=b_dict.get("isbn13"),
            title=b_dict.get("title"),
            authors=b_dict.get("authors"),
            categories=b_dict.get("categories"),
            description=b_dict.get("description"),
            thumbnail=b_dict.get("thumbnail"),
            published_year=b_dict.get("published_year"),
            num_pages=b_dict.get("num_pages"),
            average_rating=b_dict.get("average_rating"),
            match_score=score,
            **{e: b_dict.get(e, 0.0) for e in EMOTIONS},
        ))
    return books


def _search_stored_books(query_vec: np.ndarray, category: Optional[str], k: int) -> List[Book]:
    """
    Vector search over books already saved in ChromaDB.
    Also used as the offline fallback when Google Books is unreachable.
    """
    try:
        if db_books._collection.count() == 0:
            return []
        results = db_books._collection.query(
            query_embeddings=[query_vec.tolist()],
            n_results=k,
            include=["documents", "metadatas", "embeddings"],
        )
    except Exception as e:
        print(f"chromadb_search_error: {e}")
        return []

    docs = results["documents"][0]
    metas = results["metadatas"][0]
    scores = _cosine_scores(query_vec, results["embeddings"][0])

    books = []
    seen_isbns = set()
    for text, meta, score in zip(docs, metas, scores):
        isbn = str(meta.get("isbn13"))
        if isbn in seen_isbns:
            continue
        if category and category != "All":
            db_cats = str(meta.get("categories", "")).lower()
            target_keywords = KEYWORD_MAP.get(category, [category.lower()])
            if not any(kw in db_cats for kw in target_keywords):
                continue

        books.append(Book(
            isbn13=isbn,
            title=meta.get("title", "Unknown Title"),
            authors=str(meta.get("authors", "Unknown Author")),
            categories=str(meta.get("categories", "Unknown Category")),
            description=_description_from_stored_text(text, isbn),
            thumbnail=meta.get("thumbnail"),
            match_score=score,
            **{e: meta.get(e, 0.0) for e in EMOTIONS},
        ))
        seen_isbns.add(isbn)

    print(f"chromadb_search: results={len(books)}")
    return books


def _rank(books: List[Book], query: str) -> List[Book]:
    """
    Rank by cosine similarity to the query (highest first), with two boosts:
    1. a book whose title exactly matches the query goes first;
    2. books by an author named in the query come next (for searches like "Agatha Christie").
    """
    q_lower = query.strip().lower()

    def author_in_query(authors: str) -> bool:
        names = [a.strip().lower() for a in (authors or "").split(";")]
        return any(len(name) > 3 and name in q_lower for name in names)

    def sort_key(b: Book):
        exact_title = b.title.lower() == q_lower
        return (not exact_title, not author_in_query(b.authors), -(b.match_score or 0.0))

    return sorted(books, key=sort_key)


@router.get("/recommend", response_model=List[Book])
def recommend_books(
    query: str,
    category: Optional[str] = None,
    limit: int = 30,
):
    """
    1. Fetch live books from Google Books and score their emotions.
    2. Search books already saved in ChromaDB.
    3. Score every book by cosine similarity to the query and rank them.
    4. Save good new live books to ChromaDB in a background thread.
    Tone sorting is done in the frontend using the emotion scores.
    """
    print(f"Request: query='{query}', category='{category}'")

    google_query = query
    if category and category != "All" and category in CAT_MAP:
        google_query += f" {CAT_MAP[category]}"

    live_results = []
    try:
        live_results = GoogleBooksFetcher().fetch_books(query=google_query, max_results=30)
        if live_results:
            live_results = processor.process_emotions(live_results)
    except Exception as e:
        print(f"live_fetch_error: {e}")
        live_results = []

    # Decide which live books are new BEFORE the background save adds them.
    incoming_isbns = [str(b.get("isbn13")) for b in live_results if b.get("isbn13")]
    existing_isbns = processor.get_existing_isbns(incoming_isbns) if incoming_isbns else set()
    new_isbns = set(incoming_isbns) - existing_isbns

    if live_results:
        threading.Thread(
            target=processor.update_vector_store_safe,
            args=(list(live_results),),
            daemon=True,
        ).start()

    query_vec = np.asarray(processor.embedding_function.embed_query(query), dtype=float)

    final_books: List[Book] = []
    seen_isbns = set()
    for book in _score_live_books(query_vec, live_results) + _search_stored_books(query_vec, category, 60):
        if book.isbn13 in seen_isbns:
            continue
        book.source = "live" if book.isbn13 in new_isbns else "offline"
        final_books.append(book)
        seen_isbns.add(book.isbn13)

    ranked = _rank(final_books, query)[:limit]
    print(f"search_complete: total={len(ranked)}")
    return ranked


@router.get("/categories")
def get_categories():
    return list(CAT_MAP.keys())
