import os
import io
import re
import json
import math
import time
import uuid
import urllib.request
import urllib.parse
from datetime import datetime
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Dict, Tuple, Optional
import streamlit as st
from groq import Groq

# Optional document parsing libraries with graceful fallbacks
try:
    import pypdf
    HAS_PYPDF = True
except ImportError:
    HAS_PYPDF = False

try:
    import docx
    HAS_DOCX = True
except ImportError:
    HAS_DOCX = False

# Optional web search & HTML extraction libraries (supports both ddgs and legacy duckduckgo_search)
try:
    from ddgs import DDGS
    HAS_DDGS = True
except ImportError:
    try:
        from duckduckgo_search import DDGS
        HAS_DDGS = True
    except ImportError:
        HAS_DDGS = False

try:
    import requests
    from bs4 import BeautifulSoup
    HAS_WEB_FETCH = True
except ImportError:
    HAS_WEB_FETCH = False

# ==============================================================================
# 1. PAGE CONFIGURATION & COLOR PALETTE CONSTANTS
# ==============================================================================
PALETTE = {
    "deep_teal": "#EC5B38",     # Primary dark abyssal background
    "mid_teal": "#35858B",      # Secondary structural surface / borders
    "bright_aqua": "#4FBDBA",   # Interactive highlights / primary accents
    "ice_cyan": "#AEFEFF",      # High-contrast focal text & active glow
}

MEMORY_ARCHIVE_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "rag_persistent_chat_memory.json"
)

st.set_page_config(
    page_title="Enterprise RAG Studio",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ==============================================================================
# 2. DESIGN SYSTEM (#072227 / #35858B / #4FBDBA / #AEFEFF)
# ==============================================================================
def inject_teal_design_system() -> None:
    """
    Applies the Deep Oceanic Teal palette (#072227, #35858B, #4FBDBA, #AEFEFF)
    across the workspace, sidebar, KPI cards, chat containers, and citation blocks
    with high-contrast typography and smooth hardware-accelerated transitions.
    """
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&family=Inter:wght@400;500;600;700&display=swap');

        :root {
            --bg-abyss: #072227;
            --bg-surface: #0b2f36;
            --bg-elevated: #0f3d46;
            --teal-mid: #35858B;
            --teal-bright: #4FBDBA;
            --cyan-ice: #AEFEFF;
            --text-primary: #F2FFFF;
            --text-muted: #9FD8DA;
        }

        /* Global App Background & Typography */
        .stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"] {
            background-color: #072227 !important;
            color: #F2FFFF !important;
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        }

        [data-testid="stHeader"] {
            background-color: rgba(7, 34, 39, 0.92) !important;
            border-bottom: 1px solid rgba(53, 133, 139, 0.35);
        }

        /* Sidebar Styling */
        section[data-testid="stSidebar"] {
            background-color: #05191d !important;
            border-right: 1px solid #35858B !important;
        }
        section[data-testid="stSidebar"] * {
            color: #F2FFFF !important;
        }
        section[data-testid="stSidebar"] input,
        section[data-testid="stSidebar"] select,
        section[data-testid="stSidebar"] [data-baseweb="select"] > div {
            background-color: #0b2f36 !important;
            border-color: #35858B !important;
            color: #AEFEFF !important;
        }

        code, pre, .stCode {
            font-family: 'IBM Plex Mono', monospace !important;
            background-color: #0b2f36 !important;
            color: #AEFEFF !important;
        }

        .block-container {
            padding-top: 3.4rem !important;
            padding-bottom: 3rem !important;
            max-width: 1360px;
        }

        /* Animations */
        @keyframes slideFadeIn {
            from { opacity: 0; transform: translateY(6px); }
            to   { opacity: 1; transform: translateY(0); }
        }

        @keyframes pulseCyan {
            0%, 100% { opacity: 1; box-shadow: 0 0 8px #AEFEFF; }
            50%      { opacity: 0.45; box-shadow: 0 0 2px #4FBDBA; }
        }

        /* Top Workspace Banner */
        .app-banner {
            background: linear-gradient(135deg, #072227 0%, #0d363e 60%, #134a53 100%);
            border: 1px solid #35858B;
            border-left: 5px solid #4FBDBA;
            border-radius: 8px;
            padding: 1.25rem 1.5rem;
            margin-bottom: 1.15rem;
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: center;
            gap: 1rem;
            animation: slideFadeIn 0.25s ease-out;
            box-shadow: 0 6px 20px rgba(0, 0, 0, 0.35);
        }
        .app-banner-title {
            font-size: 1.4rem;
            font-weight: 700;
            color: #AEFEFF !important;
            margin: 0;
            letter-spacing: -0.01em;
        }
        .app-banner-sub {
            font-size: 0.85rem;
            color: #9FD8DA !important;
            margin-top: 0.25rem;
        }
        .status-chip {
            font-family: 'IBM Plex Mono', monospace;
            font-size: 0.75rem;
            font-weight: 600;
            padding: 0.42rem 0.85rem;
            border-radius: 999px;
            background-color: #072227;
            border: 1px solid #4FBDBA;
            color: #AEFEFF !important;
            display: inline-flex;
            align-items: center;
            gap: 0.5rem;
        }
        .dot-live {
            width: 8px;
            height: 8px;
            border-radius: 50%;
            background-color: #AEFEFF;
            animation: pulseCyan 2s infinite ease-in-out;
        }
        .dot-idle {
            width: 8px;
            height: 8px;
            border-radius: 50%;
            background-color: #35858B;
        }

        /* Telemetry KPI Row */
        .metric-row {
            display: grid;
            grid-template-columns: repeat(5, 1fr);
            gap: 0.8rem;
            margin-bottom: 1.25rem;
            animation: slideFadeIn 0.3s ease-out;
        }
        @media (max-width: 1024px) {
            .metric-row { grid-template-columns: repeat(3, 1fr); }
        }
        @media (max-width: 640px) {
            .metric-row { grid-template-columns: repeat(2, 1fr); }
        }
        .metric-box {
            background-color: #0b2f36;
            border: 1px solid #35858B;
            border-top: 3px solid #4FBDBA;
            border-radius: 6px;
            padding: 0.85rem 1rem;
            transition: transform 0.16s ease, border-color 0.16s ease, background-color 0.16s ease;
        }
        .metric-box:hover {
            transform: translateY(-2px);
            border-top-color: #AEFEFF;
            background-color: #0e3a42;
        }
        .metric-box-label {
            font-size: 0.7rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            color: #9FD8DA !important;
        }
        .metric-box-val {
            font-family: 'IBM Plex Mono', monospace;
            font-size: 1.45rem;
            font-weight: 700;
            color: #AEFEFF !important;
            margin: 0.22rem 0 0.12rem 0;
            font-variant-numeric: tabular-nums;
        }
        .metric-box-hint {
            font-size: 0.71rem;
            color: #4FBDBA !important;
        }

        /* Tabs Styling */
        button[data-baseweb="tab"] {
            color: #9FD8DA !important;
            font-weight: 600 !important;
            font-size: 0.9rem !important;
        }
        button[data-baseweb="tab"][aria-selected="true"] {
            color: #AEFEFF !important;
            border-bottom-color: #AEFEFF !important;
        }

        /* Chat Message Containers */
        [data-testid="stChatMessage"] {
            background-color: #0b2f36 !important;
            border: 1px solid #35858B !important;
            border-radius: 8px !important;
            padding: 0.9rem 1.1rem !important;
            margin-bottom: 0.75rem !important;
            animation: slideFadeIn 0.2s ease-out;
        }
        [data-testid="stChatMessage"] p,
        [data-testid="stChatMessage"] li,
        [data-testid="stChatMessage"] span {
            color: #F2FFFF !important;
        }

        /* Chat Input Bar */
        [data-testid="stChatInput"] {
            background-color: #0b2f36 !important;
            border: 1px solid #4FBDBA !important;
            border-radius: 8px !important;
        }
        [data-testid="stChatInput"] textarea {
            color: #AEFEFF !important;
            background-color: #0b2f36 !important;
        }

        /* Citation, Memory & Web Evidence Cards */
        .source-card {
            background-color: #072227;
            border: 1px solid #35858B;
            border-left: 4px solid #4FBDBA;
            border-radius: 6px;
            padding: 0.85rem 1rem;
            margin-bottom: 0.65rem;
            animation: slideFadeIn 0.2s ease-out;
        }
        .memory-card {
            background-color: #072227;
            border: 1px solid #4FBDBA;
            border-left: 4px solid #AEFEFF;
            border-radius: 6px;
            padding: 0.85rem 1rem;
            margin-bottom: 0.65rem;
            animation: slideFadeIn 0.2s ease-out;
        }
        .web-card {
            background-color: #061d22;
            border: 1px solid #35858B;
            border-left: 4px solid #AEFEFF;
            border-radius: 6px;
            padding: 0.85rem 1rem;
            margin-bottom: 0.65rem;
            animation: slideFadeIn 0.2s ease-out;
        }
        .source-card-header {
            font-family: 'IBM Plex Mono', monospace;
            font-size: 0.74rem;
            font-weight: 600;
            color: #AEFEFF !important;
            display: flex;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 0.5rem;
            padding-bottom: 0.35rem;
            margin-bottom: 0.45rem;
            border-bottom: 1px solid rgba(53, 133, 139, 0.45);
        }
        .source-card-text {
            font-size: 0.87rem;
            line-height: 1.55;
            color: #E6FFFF !important;
        }
        .web-link {
            color: #4FBDBA !important;
            text-decoration: underline;
            font-family: 'IBM Plex Mono', monospace;
            font-size: 0.72rem;
            word-break: break-all;
        }

        /* Onboarding & Context Window Banner */
        .onboarding-card {
            background-color: #0b2f36;
            border: 1px solid #35858B;
            border-left: 4px solid #AEFEFF;
            border-radius: 8px;
            padding: 1.65rem 1.85rem;
            margin: 0.65rem 0 1.2rem 0;
            animation: slideFadeIn 0.25s ease-out;
        }
        .onboarding-title {
            font-size: 1.05rem;
            font-weight: 700;
            color: #AEFEFF !important;
            margin-bottom: 0.5rem;
        }
        .onboarding-steps {
            font-size: 0.88rem;
            line-height: 1.7;
            color: #E6FFFF !important;
            margin: 0;
            padding-left: 1.25rem;
        }

        /* Context Window Progress Meter */
        .ctx-meter-wrap {
            background-color: #0b2f36;
            border: 1px solid #35858B;
            border-radius: 6px;
            padding: 0.65rem 0.85rem;
            margin-bottom: 0.85rem;
        }
        .ctx-meter-head {
            display: flex;
            justify-content: space-between;
            font-family: 'IBM Plex Mono', monospace;
            font-size: 0.73rem;
            color: #AEFEFF !important;
            margin-bottom: 0.35rem;
        }
        .ctx-meter-track {
            width: 100%;
            height: 7px;
            background-color: #072227;
            border-radius: 999px;
            overflow: hidden;
            border: 1px solid #35858B;
        }
        .ctx-meter-fill {
            height: 100%;
            background: linear-gradient(90deg, #35858B 0%, #4FBDBA 55%, #AEFEFF 100%);
            transition: width 0.25s ease;
        }

        /* Buttons & Inputs */
        .stButton > button {
            background-color: #0b2f36 !important;
            color: #AEFEFF !important;
            border: 1px solid #4FBDBA !important;
            border-radius: 6px !important;
            font-weight: 600 !important;
            transition: all 0.15s ease !important;
        }
        .stButton > button:hover {
            background-color: #35858B !important;
            color: #FFFFFF !important;
            border-color: #AEFEFF !important;
            transform: translateY(-1px);
        }
        .stButton > button[kind="primary"] {
            background-color: #35858B !important;
            color: #AEFEFF !important;
            border: 1px solid #AEFEFF !important;
        }
        .stButton > button[kind="primary"]:hover {
            background-color: #4FBDBA !important;
            color: #072227 !important;
        }

        /* Expanders & Inputs */
        [data-testid="stExpander"] {
            background-color: #0b2f36 !important;
            border: 1px solid #35858B !important;
            border-radius: 6px !important;
        }
        [data-testid="stExpander"] summary span {
            color: #AEFEFF !important;
            font-weight: 600 !important;
        }
        .stTextInput input, .stNumberInput input, .stTextArea textarea, [data-baseweb="select"] > div {
            background-color: #0b2f36 !important;
            color: #AEFEFF !important;
            border-color: #35858B !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

# ==============================================================================
# 3. MULTI-THREADED INVERTED-INDEX HYBRID RETRIEVAL ENGINE (BM25 + COSINE)
# ==============================================================================
class HybridRetrievalEngine:
    """
    Fast, thread-safe local retrieval engine combining BM25 lexical scoring
    and TF-IDF cosine similarity over an inverted term index.
    Used for Uploaded Files, Indexed Web URLs, and Persistent Chat Memory.
    """

    def __init__(self) -> None:
        self.chunks: List[Dict] = []
        self.inverted_index: Dict[str, List[int]] = {}
        self.idf: Dict[str, float] = {}
        self.avg_doc_len: float = 0.0
        self.last_search_ms: float = 0.0

    @staticmethod
    def tokenize(text: str) -> List[str]:
        return re.findall(r"\b[a-zA-Z0-9]{2,}\b", text.lower())

    @classmethod
    def _build_chunk(
        cls, filename: str, chunk_idx: int, segment: str, meta: Optional[Dict] = None
    ) -> Dict:
        tokens = cls.tokenize(segment)
        return {
            "id": f"{filename}::chunk-{chunk_idx}",
            "source": filename,
            "chunk_index": chunk_idx,
            "text": segment,
            "term_freqs": Counter(tokens),
            "length": len(tokens),
            "l2_norm": 0.0,
            "meta": meta or {},
        }

    def chunk_and_tokenize(
        self,
        filename: str,
        text: str,
        chunk_size: int = 400,
        overlap: int = 80,
        meta: Optional[Dict] = None,
    ) -> List[Dict]:
        cleaned = re.sub(r"\s+", " ", text).strip()
        if not cleaned:
            return []

        words = cleaned.split(" ")
        step = max(1, chunk_size - overlap)
        segments: List[Tuple[int, str]] = []
        chunk_idx = 1

        for i in range(0, len(words), step):
            segment = " ".join(words[i : i + chunk_size])
            if len(segment.strip()) >= 10:
                segments.append((chunk_idx, segment))
                chunk_idx += 1
            if i + chunk_size >= len(words):
                break

        if not segments:
            return []

        if len(segments) >= 12:
            workers = min(8, os.cpu_count() or 4)
            with ThreadPoolExecutor(max_workers=workers) as pool:
                return list(
                    pool.map(
                        lambda item: self._build_chunk(filename, item[0], item[1], meta),
                        segments,
                    )
                )

        return [self._build_chunk(filename, idx, seg, meta) for idx, seg in segments]

    def upsert_documents(self, chunks_by_file: Dict[str, List[Dict]]) -> None:
        replacing = set(chunks_by_file.keys())
        self.chunks = [c for c in self.chunks if c["source"] not in replacing]
        for file_chunks in chunks_by_file.values():
            self.chunks.extend(file_chunks)
        self._rebuild_index()

    def remove_document(self, filename: str) -> None:
        self.chunks = [c for c in self.chunks if c["source"] != filename]
        self._rebuild_index()

    def clear(self) -> None:
        self.chunks = []
        self.inverted_index = {}
        self.idf = {}
        self.avg_doc_len = 0.0
        self.last_search_ms = 0.0

    def _rebuild_index(self) -> None:
        n_docs = len(self.chunks)
        if n_docs == 0:
            self.clear()
            return

        inv: Dict[str, List[int]] = {}
        total_len = 0

        for idx, chunk in enumerate(self.chunks):
            total_len += chunk["length"]
            for term in chunk["term_freqs"].keys():
                if term not in inv:
                    inv[term] = []
                inv[term].append(idx)

        self.inverted_index = inv
        self.avg_doc_len = total_len / max(1, n_docs)
        self.idf = {
            term: math.log((n_docs - len(postings) + 0.5) / (len(postings) + 0.5) + 1.0)
            for term, postings in inv.items()
        }

        for chunk in self.chunks:
            sq_sum = 0.0
            for term, count in chunk["term_freqs"].items():
                w = count * self.idf.get(term, 0.0)
                sq_sum += w * w
            chunk["l2_norm"] = math.sqrt(sq_sum)

    def search(
        self,
        query: str,
        top_k: int = 4,
        min_score: float = 0.02,
        exclude_session_id: Optional[str] = None,
    ) -> List[Dict]:
        t0 = time.perf_counter()
        if not self.chunks:
            self.last_search_ms = 0.0
            return []

        q_tokens = self.tokenize(query)
        if not q_tokens:
            self.last_search_ms = 0.0
            return []

        q_tf = Counter(q_tokens)
        candidate_indices = set()
        for term in q_tf.keys():
            if term in self.inverted_index:
                candidate_indices.update(self.inverted_index[term])

        if not candidate_indices and len(self.chunks) <= 50:
            candidate_indices = set(range(len(self.chunks)))

        if not candidate_indices:
            self.last_search_ms = (time.perf_counter() - t0) * 1000.0
            return []

        q_sq_sum = 0.0
        q_weights: Dict[str, float] = {}
        for term, count in q_tf.items():
            w_q = count * self.idf.get(term, 0.0)
            q_weights[term] = w_q
            q_sq_sum += w_q * w_q
        q_norm = math.sqrt(q_sq_sum)

        k1, b = 1.5, 0.75
        results: List[Dict] = []

        for idx in candidate_indices:
            chunk = self.chunks[idx]
            if exclude_session_id and chunk.get("meta", {}).get("session_id") == exclude_session_id:
                continue

            doc_len = chunk["length"]
            bm25 = 0.0
            dot_product = 0.0

            for term, w_q in q_weights.items():
                tf = chunk["term_freqs"].get(term, 0)
                if tf > 0:
                    idf = self.idf.get(term, 0.0)
                    denom = tf + k1 * (1.0 - b + b * (doc_len / max(1.0, self.avg_doc_len)))
                    bm25 += idf * ((tf * (k1 + 1.0)) / denom)
                    dot_product += w_q * (tf * idf)

            d_norm = chunk.get("l2_norm", 0.0)
            cosine = dot_product / (q_norm * d_norm) if (q_norm > 0.0 and d_norm > 0.0) else 0.0

            norm_bm25 = bm25 / (bm25 + 4.0) if bm25 > 0.0 else 0.0
            hybrid_score = (0.70 * norm_bm25) + (0.30 * cosine)

            if hybrid_score >= min_score:
                results.append(
                    {
                        "id": chunk["id"],
                        "source": chunk["source"],
                        "chunk_index": chunk["chunk_index"],
                        "text": chunk["text"],
                        "score": round(hybrid_score, 4),
                        "bm25": round(bm25, 3),
                        "cosine": round(cosine, 3),
                        "meta": chunk.get("meta", {}),
                    }
                )

        results.sort(key=lambda x: x["score"], reverse=True)
        self.last_search_ms = (time.perf_counter() - t0) * 1000.0
        return results[:top_k]

# ==============================================================================
# 4. LIVE WEB SEARCH & MULTI-URL WEB SCRAPING ENGINE
# ==============================================================================
def _clean_html_to_text(html_bytes: bytes) -> str:
    """Strips scripts, styles, and nav boilerplate from raw HTML."""
    raw_html = html_bytes.decode("utf-8", errors="replace")
    if HAS_WEB_FETCH:
        soup = BeautifulSoup(raw_html, "html.parser")
        for tag in soup(["script", "style", "noscript", "header", "footer", "nav", "aside"]):
            tag.decompose()
        text = soup.get_text(separator=" ", strip=True)
        return re.sub(r"\s+", " ", text).strip()

    # Zero-dependency fallback HTML tag stripper
    no_scripts = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw_html, flags=re.DOTALL | re.IGNORECASE)
    stripped = re.sub(r"<[^>]+>", " ", no_scripts)
    return re.sub(r"\s+", " ", stripped).strip()


def _fetch_single_url_worker(
    url: str, chunk_size: int, chunk_overlap: int
) -> Tuple[str, List[Dict], int, str]:
    """Fetches a single web URL and chunks its extracted text (thread-safe)."""
    clean_url = url.strip()
    if not clean_url:
        return "", [], 0, ""
    if not clean_url.startswith(("http://", "https://")):
        clean_url = "https://" + clean_url

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
        )
    }

    try:
        if HAS_WEB_FETCH:
            resp = requests.get(clean_url, headers=headers, timeout=12)
            resp.raise_for_status()
            body_bytes = resp.content
        else:
            req = urllib.request.Request(clean_url, headers=headers)
            with urllib.request.urlopen(req, timeout=12) as resp:
                body_bytes = resp.read()

        text = _clean_html_to_text(body_bytes)
        if len(text) < 40:
            return clean_url, [], 0, f"{clean_url}: Page returned insufficient readable text."

        engine = HybridRetrievalEngine()
        chunks = engine.chunk_and_tokenize(
            filename=clean_url,
            text=text,
            chunk_size=chunk_size,
            overlap=chunk_overlap,
            meta={"type": "web_url", "url": clean_url},
        )
        return clean_url, chunks, len(text), ""
    except Exception as exc:
        return clean_url, [], 0, f"{clean_url}: Fetch failed ({exc})"


def parallel_ingest_urls(
    urls: List[str], chunk_size: int, chunk_overlap: int
) -> Tuple[Dict[str, List[Dict]], Dict[str, Dict], List[str], float]:
    """Fetches and indexes multiple web URLs concurrently."""
    t0 = time.perf_counter()
    unique_urls = list(dict.fromkeys([u.strip() for u in urls if u.strip()]))
    chunks_map: Dict[str, List[Dict]] = {}
    meta_map: Dict[str, Dict] = {}
    errors: List[str] = []

    if not unique_urls:
        return chunks_map, meta_map, ["Enter at least one valid URL."], 0.0

    workers = min(6, len(unique_urls))
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = [
            executor.submit(_fetch_single_url_worker, u, chunk_size, chunk_overlap)
            for u in unique_urls
        ]
        for fut in as_completed(futures):
            url_key, chunks, char_len, err = fut.result()
            if err:
                errors.append(err)
            elif url_key:
                chunks_map[url_key] = chunks
                meta_map[url_key] = {"chunks": len(chunks), "chars": char_len, "type": "Web URL"}

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return chunks_map, meta_map, errors, elapsed_ms


def perform_live_web_search(query: str, max_results: int = 4) -> Tuple[List[Dict], float, str]:
    """
    Executes live web search using ddgs (or duckduckgo_search), with a built-in
    Wikipedia/DuckDuckGo Instant Answer JSON fallback if rate-limited or uninstalled.
    """
    t0 = time.perf_counter()
    results: List[Dict] = []
    notice = ""

    # Primary: ddgs multi-backend metasearch
    if HAS_DDGS:
        try:
            with DDGS() as ddgs:
                raw_hits = list(ddgs.text(query, max_results=max_results))
            for idx, item in enumerate(raw_hits, start=1):
                title = (item.get("title") or "Web Result").strip()
                href = (item.get("href") or item.get("link") or "").strip()
                body = (item.get("body") or item.get("snippet") or "").strip()
                if body:
                    results.append(
                        {
                            "rank": idx,
                            "title": title,
                            "url": href,
                            "snippet": body,
                        }
                    )
            if results:
                return results, (time.perf_counter() - t0) * 1000.0, ""
        except Exception as exc:
            notice = f"Primary search fallback triggered ({exc})"
    else:
        notice = "Install 'ddgs' (pip install ddgs) for full multi-engine web results."

    # Fallback: Zero-dependency Wikipedia + DuckDuckGo Instant Answer API
    try:
        encoded = urllib.parse.quote(query)
        wiki_url = f"https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch={encoded}&utf8=&format=json&srlimit={max_results}"
        req = urllib.request.Request(wiki_url, headers={"User-Agent": "EnterpriseRAGStudio/1.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
        for idx, item in enumerate(data.get("query", {}).get("search", []), start=1):
            clean_snip = re.sub(r"<[^>]+>", "", item.get("snippet", "")).strip()
            page_title = item.get("title", "Wikipedia")
            page_url = f"https://en.wikipedia.org/wiki/{urllib.parse.quote(page_title.replace(' ', '_'))}"
            if clean_snip:
                results.append(
                    {
                        "rank": idx,
                        "title": page_title,
                        "url": page_url,
                        "snippet": clean_snip,
                    }
                )
    except Exception:
        pass

    return results, (time.perf_counter() - t0) * 1000.0, notice

# ==============================================================================
# 5. PERSISTENT CROSS-SESSION CHAT MEMORY MANAGER + TOKEN CONTEXT WINDOW
# ==============================================================================
class PersistentChatMemoryManager:
    """
    Stores completed chat turns on disk (JSON) and indexes them in a dedicated
    HybridRetrievalEngine. Filters out unhelpful refusal-only turns so future
    chats are never polluted with 'information not found' responses.
    """

    REFUSAL_MARKERS = (
        "do not contain information",
        "do not contain that information",
        "do not provide that information",
        "cannot answer this based on",
        "no matching document passages",
    )

    def __init__(self, storage_path: str) -> None:
        self.storage_path = storage_path
        self.records: List[Dict] = self._load_from_disk()
        self.memory_engine = HybridRetrievalEngine()
        self._rebuild_memory_index()

    def _load_from_disk(self) -> List[Dict]:
        if not os.path.exists(self.storage_path):
            return []
        try:
            with open(self.storage_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, list) else []
        except Exception:
            return []

    def _save_to_disk(self) -> None:
        try:
            with open(self.storage_path, "w", encoding="utf-8") as f:
                json.dump(self.records, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    @classmethod
    def is_low_value_refusal(cls, answer_text: str) -> bool:
        lowered = answer_text.lower()
        return any(marker in lowered for marker in cls.REFUSAL_MARKERS)

    def _rebuild_memory_index(self) -> None:
        all_chunks: List[Dict] = []
        for rec in self.records:
            rec_id = rec["record_id"]
            combined_text = f"Q: {rec['user_query']} | A: {rec['assistant_answer']}"
            meta = {
                "session_id": rec.get("session_id", ""),
                "session_title": rec.get("session_title", "Previous Chat"),
                "timestamp": rec.get("timestamp", ""),
                "user_query": rec.get("user_query", ""),
            }
            chunks = self.memory_engine.chunk_and_tokenize(
                filename=rec.get("session_title", rec_id),
                text=combined_text,
                chunk_size=350,
                overlap=50,
                meta=meta,
            )
            for c in chunks:
                c["id"] = f"{rec_id}::{c['chunk_index']}"
                c["source"] = rec_id
            all_chunks.extend(chunks)

        self.memory_engine.clear()
        self.memory_engine.chunks = all_chunks
        self.memory_engine._rebuild_index()

    def record_turn(
        self,
        session_id: str,
        session_title: str,
        user_query: str,
        assistant_answer: str,
    ) -> bool:
        """Persists a Q&A turn unless it is a pure refusal response."""
        if not assistant_answer.strip() or self.is_low_value_refusal(assistant_answer):
            return False

        record_id = f"mem_{uuid.uuid4().hex[:10]}"
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        entry = {
            "record_id": record_id,
            "session_id": session_id,
            "session_title": session_title,
            "timestamp": timestamp,
            "user_query": user_query.strip(),
            "assistant_answer": assistant_answer.strip(),
        }
        self.records.append(entry)
        self._save_to_disk()

        combined_text = f"Q: {entry['user_query']} | A: {entry['assistant_answer']}"
        meta = {
            "session_id": session_id,
            "session_title": session_title,
            "timestamp": timestamp,
            "user_query": entry["user_query"],
        }
        new_chunks = self.memory_engine.chunk_and_tokenize(
            filename=session_title,
            text=combined_text,
            chunk_size=350,
            overlap=50,
            meta=meta,
        )
        for c in new_chunks:
            c["id"] = f"{record_id}::{c['chunk_index']}"
            c["source"] = record_id
        self.memory_engine.chunks.extend(new_chunks)
        self.memory_engine._rebuild_index()
        return True

    def retrieve_past_memories(
        self,
        query: str,
        top_k: int = 3,
        min_score: float = 0.04,
        exclude_current_session: Optional[str] = None,
    ) -> List[Dict]:
        return self.memory_engine.search(
            query=query,
            top_k=top_k,
            min_score=min_score,
            exclude_session_id=exclude_current_session,
        )

    def delete_session(self, session_id: str) -> None:
        self.records = [r for r in self.records if r.get("session_id") != session_id]
        self._save_to_disk()
        self._rebuild_memory_index()

    def clear_all_memories(self) -> None:
        self.records = []
        self._save_to_disk()
        self.memory_engine.clear()

    def get_sessions_summary(self) -> List[Dict]:
        grouped: Dict[str, Dict] = {}
        for rec in self.records:
            sid = rec.get("session_id", "unknown")
            if sid not in grouped:
                grouped[sid] = {
                    "Session ID": sid,
                    "Session Title": rec.get("session_title", "Untitled Session"),
                    "Turns": 0,
                    "Last Active": rec.get("timestamp", ""),
                }
            grouped[sid]["Turns"] += 1
            grouped[sid]["Last Active"] = rec.get("timestamp", "")
        return list(reversed(list(grouped.values())))


def is_conversational_or_general_chat(prompt: str) -> bool:
    """
    Detects greetings, small talk, acknowledgments, and casual conversational turns
    that do not require external web search or document lookup.
    """
    cleaned = re.sub(r"[^a-zA-Z0-9\s]", "", prompt.lower()).strip()
    if not cleaned:
        return True

    words = cleaned.split()
    conversational_phrases = {
        "hi", "hello", "hey", "helo", "hii", "yo", "hola", "namaste", "vanakkam",
        "good morning", "good afternoon", "good evening", "good night",
        "how are you", "how r u", "whats up", "sup", "how is it going",
        "thanks", "thank you", "thx", "ok", "okay", "cool", "nice", "great",
        "bye", "goodbye", "see you", "who are you", "what can you do",
        "help", "help me"
    }
    if cleaned in conversational_phrases:
        return True
    if len(words) <= 3 and words[0] in {"hi", "hello", "hey", "thanks", "thank", "bye"}:
        return True
    return False


def estimate_tokens(text: str) -> int:
    return max(1, math.ceil(len(text) / 4.0))


def build_token_budgeted_context_window(
    messages: List[Dict],
    max_window_tokens: int,
    max_turns: int,
) -> Tuple[List[Dict], int, int]:
    if not messages or max_window_tokens <= 0 or max_turns <= 0:
        return [], 0, 0

    candidate_slice = messages[-(max_turns * 2) :]
    selected_reversed: List[Dict] = []
    used_tokens = 0

    for msg in reversed(candidate_slice):
        content = msg.get("content", "")
        msg_tokens = estimate_tokens(content) + 6
        if used_tokens + msg_tokens > max_window_tokens:
            break
        selected_reversed.append({"role": msg["role"], "content": content})
        used_tokens += msg_tokens

    selected = list(reversed(selected_reversed))
    return selected, used_tokens, len(selected)

# ==============================================================================
# 6. CONCURRENT FILE EXTRACTION & INGESTION
# ==============================================================================
def _extract_and_chunk_worker(
    filename: str, raw_bytes: bytes, chunk_size: int, chunk_overlap: int
) -> Tuple[str, List[Dict], int, str]:
    ext = os.path.splitext(filename)[1].lower()
    text = ""
    try:
        if ext in [".txt", ".md", ".csv", ".json", ".py", ".log"]:
            text = raw_bytes.decode("utf-8", errors="replace")
        elif ext == ".pdf":
            if not HAS_PYPDF:
                return filename, [], 0, f"{filename}: Install pypdf to parse PDF files (pip install pypdf)."
            reader = pypdf.PdfReader(io.BytesIO(raw_bytes))
            text = "\n".join(page.extract_text() or "" for page in reader.pages)
        elif ext == ".docx":
            if not HAS_DOCX:
                return filename, [], 0, f"{filename}: Install python-docx to parse DOCX files (pip install python-docx)."
            document = docx.Document(io.BytesIO(raw_bytes))
            text = "\n".join(p.text for p in document.paragraphs if p.text.strip())
        else:
            return filename, [], 0, f"{filename}: Unsupported file type ({ext})."

        if not text.strip():
            return filename, [], 0, f"{filename}: No extractable text found."

        engine = HybridRetrievalEngine()
        chunks = engine.chunk_and_tokenize(
            filename, text, chunk_size, chunk_overlap, meta={"type": "file"}
        )
        return filename, chunks, len(text), ""
    except Exception as exc:
        return filename, [], 0, f"{filename}: Failed to parse ({exc})"


def ingest_uploaded_files(
    files, chunk_size: int, chunk_overlap: int
) -> Tuple[Dict[str, List[Dict]], Dict[str, Dict], List[str], float]:
    t0 = time.perf_counter()
    payloads = [(f.name, f.getvalue()) for f in files]
    chunks_map: Dict[str, List[Dict]] = {}
    meta_map: Dict[str, Dict] = {}
    errors: List[str] = []

    workers = min(8, len(payloads), os.cpu_count() or 4)
    with ThreadPoolExecutor(max_workers=max(1, workers)) as executor:
        futures = [
            executor.submit(_extract_and_chunk_worker, name, data, chunk_size, chunk_overlap)
            for name, data in payloads
        ]
        for fut in as_completed(futures):
            name, chunks, char_count, err = fut.result()
            if err:
                errors.append(err)
            else:
                chunks_map[name] = chunks
                meta_map[name] = {"chunks": len(chunks), "chars": char_count, "type": "File"}

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return chunks_map, meta_map, errors, elapsed_ms

# ==============================================================================
# 7. PERSISTENT GROQ CLIENT & LIVE MODEL CATALOG
# ==============================================================================
@st.cache_resource(show_spinner=False)
def get_groq_client(api_key: str) -> Groq:
    return Groq(api_key=api_key.strip(), timeout=45.0, max_retries=2)


@st.cache_data(ttl=300, show_spinner=False)
def list_available_text_models(api_key: str) -> Tuple[List[str], str]:
    defaults = ["llama-3.3-70b-versatile", "llama-3.1-8b-instant", "gemma2-9b-it"]
    if not api_key or not api_key.strip():
        return defaults, ""
    try:
        client = get_groq_client(api_key)
        resp = client.models.list()
        ids = [m.id for m in resp.data]
        blocked = ["whisper", "guard", "saudi", "canopylabs", "orpheus", "tts"]
        filtered = sorted([m for m in ids if not any(b in m.lower() for b in blocked)])
        return (filtered if filtered else defaults), ""
    except Exception as exc:
        return defaults, f"Fallback model list active ({exc})"

# ==============================================================================
# 8. SESSION STATE & WORKFLOW HANDLERS
# ==============================================================================
def init_state() -> None:
    if "memory_manager" not in st.session_state:
        st.session_state.memory_manager = PersistentChatMemoryManager(MEMORY_ARCHIVE_PATH)
    if "current_session_id" not in st.session_state:
        st.session_state.current_session_id = f"sess_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:4]}"
    if "current_session_title" not in st.session_state:
        st.session_state.current_session_title = f"Chat Session ({datetime.now().strftime('%b %d, %H:%M')})"

    defaults = {
        "engine": HybridRetrievalEngine(),
        "docs": {},
        "messages": [],
        "groq_api_key": os.environ.get("GROQ_API_KEY", ""),
        "uploader_seq": 0,
        "status_banner": "",
        "telemetry": {
            "queries": 0,
            "avg_ms": 0.0,
            "last_doc_hits": 0,
            "last_mem_hits": 0,
            "last_web_hits": 0,
            "last_search_ms": 0.0,
            "last_ctx_tokens": 0,
        },
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


def start_new_chat_session() -> None:
    st.session_state.messages = []
    st.session_state.current_session_id = f"sess_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:4]}"
    st.session_state.current_session_title = f"Chat Session ({datetime.now().strftime('%b %d, %H:%M')})"
    st.session_state.telemetry["last_ctx_tokens"] = 0


def build_sample_corpus() -> Tuple[str, str]:
    filename = "enterprise_rag_architecture_brief.md"
    content = (
        "# Enterprise Retrieval-Augmented Generation Architecture Brief\n\n"
        "## 1. Tri-Source Hybrid Retrieval Pipeline\n"
        "The retrieval engine integrates three live knowledge channels: local uploaded documents, "
        "web URLs indexed into the BM25 + TF-IDF inverted index, and live web search results.\n\n"
        "## 2. Context-Window & Cross-Session Memory\n"
        "Conversations use a token-budgeted sliding context window for immediate turns paired with "
        "persistent disk-backed hybrid retrieval across previous chat sessions.\n"
    )
    return filename, content

# ==============================================================================
# 9. MAIN APPLICATION
# ==============================================================================
def main() -> None:
    inject_teal_design_system()
    init_state()

    mem_mgr: PersistentChatMemoryManager = st.session_state.memory_manager

    # --------------------------------------------------------------------------
    # SIDEBAR: API, WEB SEARCH, CONTEXT WINDOW & MEMORY GOVERNANCE
    # --------------------------------------------------------------------------
    with st.sidebar:
        st.markdown("### 1. API & Model Setup")
        key_val = st.text_input(
            "Groq API Key",
            value=st.session_state.groq_api_key,
            type="password",
            placeholder="gsk_...",
        )
        if key_val != st.session_state.groq_api_key:
            st.session_state.groq_api_key = key_val

        models, model_err = list_available_text_models(st.session_state.groq_api_key)
        preferred = ["llama-3.3-70b-versatile", "llama-3.1-8b-instant"]
        default_idx = next((models.index(m) for m in preferred if m in models), 0)

        active_model = st.selectbox("Inference Model", options=models, index=default_idx)
        if model_err:
            st.caption(model_err)

        st.divider()
        st.markdown("### 2. Live Web Connectivity")
        web_search_mode = st.selectbox(
            "Live Web Search Mode",
            options=[
                "Smart Fallback (When Docs/Memory Empty)",
                "Always Search Live Web",
                "Disabled (Local Docs & Memory Only)",
            ],
            index=0,
            help="Automatically queries live web results when local documents do not answer the question.",
        )
        web_max_results = st.slider("Max Live Web Results", min_value=2, max_value=8, value=4)

        st.divider()
        st.markdown("### 3. Context Window & Memory")
        ctx_token_budget = st.slider(
            "Context Window Token Budget",
            min_value=512,
            max_value=8192,
            value=3000,
            step=256,
        )
        ctx_max_turns = st.slider("Max Recent Turns in Window", min_value=2, max_value=20, value=8, step=1)
        enable_past_memory = st.toggle("Retrieve Previous Chat Memory", value=True)
        include_same_session_overflow = st.toggle(
            "Recall Older Turns From Current Chat",
            value=False,
            help="Disabled by default so active window turns are not duplicated in memory search.",
        )
        memory_top_k = st.slider("Top-K Past Memories", min_value=1, max_value=6, value=3)

        # Live Context Window Utilization Meter
        _, used_ctx_tok, kept_msg_count = build_token_budgeted_context_window(
            st.session_state.messages, ctx_token_budget, ctx_max_turns
        )
        pct_used = min(100, int((used_ctx_tok / max(1, ctx_token_budget)) * 100))
        st.markdown(
            f"""
            <div class="ctx-meter-wrap">
                <div class="ctx-meter-head">
                    <span>ACTIVE WINDOW: {kept_msg_count} MSGS</span>
                    <span>{used_ctx_tok} / {ctx_token_budget} TOK ({pct_used}%)</span>
                </div>
                <div class="ctx-meter-track">
                    <div class="ctx-meter-fill" style="width: {pct_used}%;"></div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.divider()
        st.markdown("### 4. Retrieval & Generation")
        c1, c2 = st.columns(2)
        with c1:
            chunk_size = st.number_input("Chunk Words", min_value=100, max_value=2000, value=400, step=50)
        with c2:
            chunk_overlap = st.number_input("Overlap Words", min_value=0, max_value=400, value=80, step=20)

        top_k = st.slider("Top-K Document Passages", min_value=1, max_value=10, value=4)
        min_score = st.slider("Min Relevance Score", min_value=0.00, max_value=0.50, value=0.03, step=0.01)

        with st.expander("Advanced Generation Policy", expanded=False):
            temperature = st.slider("Temperature", min_value=0.0, max_value=1.0, value=0.2, step=0.05)
            max_tokens = st.slider("Max Output Tokens", min_value=256, max_value=4096, value=1024, step=128)
            strict_grounding = st.toggle(
                "Strict Context Grounding (Disable for Normal Chat)",
                value=False,
                help="When OFF, supports normal conversation and general reasoning alongside RAG & Web results.",
            )

        st.divider()
        st.markdown("### 5. Session Controls")
        if st.button("New Chat Session (Archive Current)", type="primary", use_container_width=True):
            start_new_chat_session()
            st.rerun()

        if st.button("Clear Indexed Docs & URLs", use_container_width=True):
            st.session_state.engine.clear()
            st.session_state.docs = {}
            st.session_state.status_banner = ""
            st.session_state.uploader_seq += 1
            st.rerun()

    # --------------------------------------------------------------------------
    # HEADER & TELEMETRY STRIP
    # --------------------------------------------------------------------------
    api_ready = bool(st.session_state.groq_api_key.strip())
    dot_cls = "dot-live" if api_ready else "dot-idle"
    status_txt = "SYSTEM ONLINE" if api_ready else "API KEY REQUIRED"

    st.markdown(
        f"""
        <div class="app-banner">
            <div>
                <div class="app-banner-title">Enterprise RAG Studio &mdash; Connected Web &amp; Memory Edition</div>
                <div class="app-banner-sub">
                    Tri-Source RAG (Documents + Live Web Search + URLs) &bull; Sliding Context Window &bull; Cross-Session Memory
                </div>
            </div>
            <div class="status-chip">
                <span class="{dot_cls}"></span>
                <span>{status_txt} &bull; {active_model}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    doc_count = len(st.session_state.docs)
    chunk_count = len(st.session_state.engine.chunks)
    total_mem_turns = len(mem_mgr.records)
    last_doc_hits = st.session_state.telemetry["last_doc_hits"]
    last_mem_hits = st.session_state.telemetry["last_mem_hits"]
    last_web_hits = st.session_state.telemetry["last_web_hits"]
    last_search_ms = st.session_state.telemetry["last_search_ms"]
    avg_ms = st.session_state.telemetry["avg_ms"]

    st.markdown(
        f"""
        <div class="metric-row">
            <div class="metric-box">
                <div class="metric-box-label">Indexed Sources</div>
                <div class="metric-box-val">{doc_count} ({chunk_count})</div>
                <div class="metric-box-hint">Files &amp; URLs (passages)</div>
            </div>
            <div class="metric-box">
                <div class="metric-box-label">Long-Term Chat Memory</div>
                <div class="metric-box-val">{total_mem_turns}</div>
                <div class="metric-box-hint">Valid Q&amp;A turns archived</div>
            </div>
            <div class="metric-box">
                <div class="metric-box-label">Context Window</div>
                <div class="metric-box-val">{used_ctx_tok} tok</div>
                <div class="metric-box-hint">{kept_msg_count} active msgs ({pct_used}%)</div>
            </div>
            <div class="metric-box">
                <div class="metric-box-label">Last Tri-Source Recall</div>
                <div class="metric-box-val">{last_doc_hits}D / {last_web_hits}W / {last_mem_hits}M</div>
                <div class="metric-box-hint">Retrieval: {last_search_ms:.0f} ms</div>
            </div>
            <div class="metric-box">
                <div class="metric-box-label">Mean Response Time</div>
                <div class="metric-box-val">{avg_ms:.0f} ms</div>
                <div class="metric-box-hint">End-to-end streaming</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # --------------------------------------------------------------------------
    # MAIN WORKSPACE TABS
    # --------------------------------------------------------------------------
    tab_ask, tab_docs, tab_memory, tab_inspect = st.tabs(
        [
            "1. Connected RAG Chat",
            "2. Documents & Web URLs",
            "3. Persistent Chat Memory",
            "4. Tri-Source Probe & Export",
        ]
    )

    # ==========================================================================
    # TAB 2: DOCUMENTS & WEB URL INGESTION MANAGER
    # ==========================================================================
    with tab_docs:
        col_left, col_right = st.columns(2)

        with col_left:
            st.markdown("#### Upload Reference Files")
            allowed_ext = ["txt", "md", "csv", "json", "py", "log"]
            if HAS_PYPDF:
                allowed_ext.append("pdf")
            if HAS_DOCX:
                allowed_ext.append("docx")

            uploaded = st.file_uploader(
                "Choose local documents to parse and index in parallel",
                type=allowed_ext,
                accept_multiple_files=True,
                key=f"uploader_{st.session_state.uploader_seq}",
            )

            fc1, fc2 = st.columns(2)
            with fc1:
                run_ingest = st.button("Index Uploaded Files", type="primary", use_container_width=True)
            with fc2:
                load_demo = st.button("Load Sample Brief", use_container_width=True)

            if load_demo:
                s_name, s_text = build_sample_corpus()
                s_chunks = st.session_state.engine.chunk_and_tokenize(
                    s_name, s_text, int(chunk_size), int(chunk_overlap), meta={"type": "file"}
                )
                st.session_state.engine.upsert_documents({s_name: s_chunks})
                st.session_state.docs[s_name] = {
                    "chunks": len(s_chunks),
                    "chars": len(s_text),
                    "type": "Sample",
                }
                st.session_state.status_banner = f"Loaded sample brief '{s_name}' ({len(s_chunks)} passages)."
                st.rerun()

            if run_ingest:
                if not uploaded:
                    st.warning("Select one or more files first.")
                else:
                    with st.spinner("Parsing and indexing files across parallel threads..."):
                        c_map, m_map, errs, ms = ingest_uploaded_files(
                            uploaded, int(chunk_size), int(chunk_overlap)
                        )
                        if c_map:
                            st.session_state.engine.upsert_documents(c_map)
                            st.session_state.docs.update(m_map)
                            added_chunks = sum(len(v) for v in c_map.values())
                            st.session_state.status_banner = (
                                f"Indexed {len(c_map)} file(s) ({added_chunks} passages) in {ms:.1f} ms."
                            )
                        for e in errs:
                            st.error(e)
                        if c_map:
                            st.session_state.uploader_seq += 1
                            st.rerun()

        with col_right:
            st.markdown("#### Index Live Web Pages (URLs)")
            url_input_area = st.text_area(
                "Enter one or more web URLs (one per line) to scrape and index into your RAG store",
                placeholder="https://en.wikipedia.org/wiki/Tamil_Nadu\nhttps://docs.python.org/3/",
                height=132,
            )
            if st.button("Fetch & Index Web URLs", type="primary", use_container_width=True):
                raw_urls = [line.strip() for line in url_input_area.splitlines() if line.strip()]
                if not raw_urls:
                    st.warning("Enter at least one URL to fetch.")
                else:
                    with st.spinner(f"Fetching and indexing {len(raw_urls)} web page(s) in parallel..."):
                        u_chunks, u_meta, u_errs, u_ms = parallel_ingest_urls(
                            raw_urls, int(chunk_size), int(chunk_overlap)
                        )
                        if u_chunks:
                            st.session_state.engine.upsert_documents(u_chunks)
                            st.session_state.docs.update(u_meta)
                            total_u_chunks = sum(len(v) for v in u_chunks.values())
                            st.session_state.status_banner = (
                                f"Indexed {len(u_chunks)} web URL(s) ({total_u_chunks} passages) in {u_ms:.0f} ms."
                            )
                        for err in u_errs:
                            st.error(err)
                        if u_chunks:
                            st.rerun()

        if st.session_state.status_banner:
            st.success(st.session_state.status_banner)

        st.divider()
        st.markdown("#### Indexed Knowledge Registry (Files & Web URLs)")
        if not st.session_state.docs:
            st.info("No files or web URLs indexed yet. Live Web Search will still answer real-time questions automatically.")
        else:
            rows = [
                {
                    "Source Name / URL": fname,
                    "Type": info.get("type", "File"),
                    "Passages": info["chunks"],
                    "Characters": f"{info['chars']:,}",
                }
                for fname, info in st.session_state.docs.items()
            ]
            st.dataframe(rows, use_container_width=True, hide_index=True)

            r_col1, r_col2 = st.columns([3, 1])
            with r_col1:
                target_doc = st.selectbox(
                    "Remove source",
                    options=list(st.session_state.docs.keys()),
                    label_visibility="collapsed",
                )
            with r_col2:
                if st.button("Remove Selected Source", use_container_width=True):
                    st.session_state.engine.remove_document(target_doc)
                    del st.session_state.docs[target_doc]
                    st.session_state.status_banner = f"Removed '{target_doc}' from index."
                    st.rerun()

    # ==========================================================================
    # TAB 3: PERSISTENT CHAT MEMORY ARCHIVE & SESSION BROWSER
    # ==========================================================================
    with tab_memory:
        st.markdown("#### Cross-Session Persistent Memory Archive")
        st.caption(
            f"Completed Q&A turns are archived on disk ({os.path.basename(MEMORY_ARCHIVE_PATH)}) "
            "and indexed for future chats. Low-value refusal responses are automatically filtered out."
        )

        m_col1, m_col2, m_col3 = st.columns([2, 1.2, 1.2])
        with m_col1:
            custom_title = st.text_input(
                "Current Session Label",
                value=st.session_state.current_session_title,
            )
            if custom_title.strip() and custom_title != st.session_state.current_session_title:
                st.session_state.current_session_title = custom_title.strip()
        with m_col2:
            st.markdown("<div style='height: 1.75rem;'></div>", unsafe_allow_html=True)
            if st.button("Start Fresh Chat Session", use_container_width=True):
                start_new_chat_session()
                st.rerun()
        with m_col3:
            st.markdown("<div style='height: 1.75rem;'></div>", unsafe_allow_html=True)
            if st.button("Purge All Stored Memories", use_container_width=True):
                mem_mgr.clear_all_memories()
                st.rerun()

        st.divider()
        sessions_list = mem_mgr.get_sessions_summary()
        if not sessions_list:
            st.info("No previous conversations archived yet. Ask a question in Tab 1 to build persistent memory.")
        else:
            st.markdown("##### Archived Conversation Sessions")
            st.dataframe(sessions_list, use_container_width=True, hide_index=True)

            s_col1, s_col2, s_col3 = st.columns([2.5, 1.2, 1.2])
            session_options = {
                f"{s['Session Title']} [{s['Turns']} turns | {s['Last Active']}]": s["Session ID"]
                for s in sessions_list
            }
            with s_col1:
                chosen_label = st.selectbox(
                    "Select archived session",
                    options=list(session_options.keys()),
                    label_visibility="collapsed",
                )
                chosen_sid = session_options[chosen_label]
            with s_col2:
                if st.button("Load Session Into Active Window", use_container_width=True):
                    loaded_msgs = []
                    for rec in mem_mgr.records:
                        if rec.get("session_id") == chosen_sid:
                            loaded_msgs.append({"role": "user", "content": rec["user_query"]})
                            loaded_msgs.append({"role": "assistant", "content": rec["assistant_answer"]})
                    st.session_state.messages = loaded_msgs
                    st.session_state.current_session_id = chosen_sid
                    st.session_state.current_session_title = chosen_label.split(" [")[0]
                    st.rerun()
            with s_col3:
                if st.button("Delete Selected Session", use_container_width=True):
                    mem_mgr.delete_session(chosen_sid)
                    if st.session_state.current_session_id == chosen_sid:
                        start_new_chat_session()
                    st.rerun()

            st.markdown("##### Recent Stored Memory Turns")
            for rec in reversed(mem_mgr.records[-8:]):
                st.markdown(
                    f"""
                    <div class="memory-card">
                        <div class="source-card-header">
                            <span>SESSION: {rec.get('session_title', 'Chat')} &bull; {rec.get('timestamp', '')}</span>
                            <span>ID: {rec.get('record_id', '')}</span>
                        </div>
                        <div class="source-card-text">
                            <strong>User:</strong> {rec.get('user_query', '')}<br>
                            <strong>Assistant:</strong> {rec.get('assistant_answer', '')[:320]}{'...' if len(rec.get('assistant_answer', '')) > 320 else ''}
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    # ==========================================================================
    # TAB 4: TRI-SOURCE PROBE & TRANSCRIPT EXPORT
    # ==========================================================================
    with tab_inspect:
        st.markdown("#### Tri-Source Retrieval Probe (Documents + Live Web + Past Memory)")
        probe_q = st.text_input(
            "Test query across Documents, Live Web Search, and Persistent Chat Memory",
            placeholder="e.g., Chief Minister of Tamil Nadu",
        )
        if probe_q.strip():
            doc_hits = st.session_state.engine.search(probe_q, top_k=top_k, min_score=min_score)
            mem_hits = mem_mgr.retrieve_past_memories(probe_q, top_k=memory_top_k, min_score=min_score)
            web_hits, web_ms, web_note = perform_live_web_search(probe_q, max_results=web_max_results)

            if web_note:
                st.caption(web_note)

            p_c1, p_c2, p_c3 = st.columns(3)
            with p_c1:
                st.markdown(f"##### Docs & URLs ({len(doc_hits)})")
                if not doc_hits:
                    st.caption("No local matches.")
                for h in doc_hits:
                    st.markdown(
                        f"""
                        <div class="source-card">
                            <div class="source-card-header">
                                <span>{h['source']} #{h['chunk_index']}</span>
                                <span>{h['score']:.4f}</span>
                            </div>
                            <div class="source-card-text">{h['text'][:240]}...</div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
            with p_c2:
                st.markdown(f"##### Live Web ({len(web_hits)} | {web_ms:.0f} ms)")
                if not web_hits:
                    st.caption("No live web results.")
                for w in web_hits:
                    st.markdown(
                        f"""
                        <div class="web-card">
                            <div class="source-card-header">
                                <span>WEB #{w['rank']}: {w['title'][:42]}</span>
                            </div>
                            <div class="source-card-text">{w['snippet'][:220]}...</div>
                            <a class="web-link" href="{w['url']}" target="_blank">{w['url']}</a>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
            with p_c3:
                st.markdown(f"##### Chat Memory ({len(mem_hits)})")
                if not mem_hits:
                    st.caption("No past chat matches.")
                for m in mem_hits:
                    mm = m.get("meta", {})
                    st.markdown(
                        f"""
                        <div class="memory-card">
                            <div class="source-card-header">
                                <span>{mm.get('session_title', 'Chat')[:30]}</span>
                                <span>{m['score']:.4f}</span>
                            </div>
                            <div class="source-card-text">{m['text'][:220]}...</div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

        st.divider()
        st.markdown("#### Export Active Session Transcript")
        if st.session_state.messages:
            lines = [f"# {st.session_state.current_session_title}\n"]
            for m in st.session_state.messages:
                lines.append(f"## {m['role'].upper()}\n{m['content']}\n")
                if m.get("sources"):
                    lines.append("### Cited Document/URL Passages")
                    for s in m["sources"]:
                        lines.append(f"- [{s['source']} #{s['chunk_index']} | {s['score']:.4f}]: {s['text'][:200]}...")
                if m.get("web_results"):
                    lines.append("### Live Web Citations")
                    for w in m["web_results"]:
                        lines.append(f"- [{w['title']}]({w['url']}): {w['snippet'][:200]}...")
                if m.get("memories"):
                    lines.append("### Recalled Past Chat Memories")
                    for mem in m["memories"]:
                        mm = mem.get("meta", {})
                        lines.append(f"- [{mm.get('session_title', 'Past Chat')} | {mem['score']:.4f}]: {mem['text'][:200]}...")
                lines.append("")
            st.download_button(
                "Download Markdown Transcript",
                data="\n".join(lines),
                file_name="rag_connected_session.md",
                mime="text/markdown",
            )
        else:
            st.caption("No active messages to export.")

    # ==========================================================================
    # TAB 1: CONNECTED RAG CHAT WORKSPACE
    # ==========================================================================
    with tab_ask:
        if not st.session_state.messages:
            archived_count = len(mem_mgr.records)
            st.markdown(
                f"""
                <div class="onboarding-card">
                    <div class="onboarding-title">Tri-Source Connected RAG Studio Ready</div>
                    <ol class="onboarding-steps">
                        <li><strong>Live Web Search ({web_search_mode}):</strong> Automatically fetches live web results when a question is not covered by local files.</li>
                        <li><strong>Documents &amp; Web URLs:</strong> Upload files or scrape live URLs in <em>2. Documents &amp; Web URLs</em> for deep passage citations.</li>
                        <li><strong>Sliding Context Window &amp; Memory:</strong> Keeps up to <strong>{ctx_token_budget} tokens</strong> active while retrieving from <strong>{archived_count} archived Q&amp;A turn(s)</strong> across future chats.</li>
                    </ol>
                </div>
                """,
                unsafe_allow_html=True,
            )

        for msg in st.session_state.messages:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])
                if msg.get("latency_ms"):
                    st.caption(
                        f"Latency: {msg['latency_ms']:.0f} ms (Retrieval: {msg.get('search_ms', 0.0):.0f} ms) | "
                        f"Window: {msg.get('window_tokens', 0)} tok | "
                        f"Docs: {len(msg.get('sources', []))} | "
                        f"Web: {len(msg.get('web_results', []))} | "
                        f"Memory: {len(msg.get('memories', []))}"
                    )
                if msg.get("web_results"):
                    with st.expander(f"Live Web Sources ({len(msg['web_results'])})", expanded=False):
                        for w in msg["web_results"]:
                            st.markdown(
                                f"""
                                <div class="web-card">
                                    <div class="source-card-header">
                                        <span>WEB #{w['rank']} &bull; {w['title']}</span>
                                    </div>
                                    <div class="source-card-text">{w['snippet']}</div>
                                    <a class="web-link" href="{w['url']}" target="_blank">{w['url']}</a>
                                </div>
                                """,
                                unsafe_allow_html=True,
                            )
                if msg.get("memories"):
                    with st.expander(f"Recalled Previous Chat Memories ({len(msg['memories'])})", expanded=False):
                        for mem in msg["memories"]:
                            mm = mem.get("meta", {})
                            st.markdown(
                                f"""
                                <div class="memory-card">
                                    <div class="source-card-header">
                                        <span>MEMORY: {mm.get('session_title', 'Previous Chat')} &bull; {mm.get('timestamp', '')}</span>
                                        <span>Match Score: {mem['score']:.4f}</span>
                                    </div>
                                    <div class="source-card-text">{mem['text']}</div>
                                </div>
                                """,
                                unsafe_allow_html=True,
                            )
                if msg.get("sources"):
                    with st.expander(f"Cited Document & URL Passages ({len(msg['sources'])})", expanded=False):
                        for s in msg["sources"]:
                            st.markdown(
                                f"""
                                <div class="source-card">
                                    <div class="source-card-header">
                                        <span>{s['source']} &bull; Passage #{s['chunk_index']}</span>
                                        <span>Relevance: {s['score']:.4f}</span>
                                    </div>
                                    <div class="source-card-text">{s['text']}</div>
                                </div>
                                """,
                                unsafe_allow_html=True,
                            )

        prompt = st.chat_input("Ask any question across your documents, live web, and past chats...")

        if prompt:
            if not st.session_state.groq_api_key.strip():
                st.error("Enter your Groq API Key in the sidebar before sending a query.")
                st.stop()

            if not st.session_state.messages:
                clean_title = prompt.strip()[:46] + ("..." if len(prompt.strip()) > 46 else "")
                st.session_state.current_session_title = clean_title

            # Build token-budgeted sliding context window
            window_messages, window_tokens_used, _ = build_token_budgeted_context_window(
                messages=st.session_state.messages,
                max_window_tokens=ctx_token_budget,
                max_turns=ctx_max_turns,
            )

            st.session_state.messages.append({"role": "user", "content": prompt})
            with st.chat_message("user"):
                st.markdown(prompt)

            with st.chat_message("assistant"):
                t_start = time.perf_counter()

                # 1. Local Document & Indexed URL Search
                retrieved_docs = st.session_state.engine.search(
                    query=prompt, top_k=top_k, min_score=min_score
                )
                doc_search_ms = st.session_state.engine.last_search_ms

                # 2. Persistent Cross-Session Memory Search
                retrieved_memories: List[Dict] = []
                mem_search_ms = 0.0
                if enable_past_memory and mem_mgr.records:
                    exclude_sid = (
                        None if include_same_session_overflow else st.session_state.current_session_id
                    )
                    retrieved_memories = mem_mgr.retrieve_past_memories(
                        query=prompt,
                        top_k=memory_top_k,
                        min_score=max(min_score, 0.05),
                        exclude_current_session=exclude_sid,
                    )
                    mem_search_ms = mem_mgr.memory_engine.last_search_ms

                # 3. Live Web Search (Skips casual greetings/small talk automatically)
                retrieved_web: List[Dict] = []
                web_search_ms = 0.0
                casual_turn = is_conversational_or_general_chat(prompt)

                should_search_web = False
                if not casual_turn:
                    if web_search_mode == "Always Search Live Web":
                        should_search_web = True
                    elif web_search_mode == "Smart Fallback (When Docs/Memory Empty)":
                        if len(retrieved_docs) == 0:
                            should_search_web = True

                if should_search_web:
                    retrieved_web, web_search_ms, _ = perform_live_web_search(
                        query=prompt, max_results=web_max_results
                    )

                total_search_ms = doc_search_ms + mem_search_ms + web_search_ms

                # Build Context Blocks
                if retrieved_docs:
                    doc_context_str = "\n\n---\n\n".join(
                        f"[Document/URL: {c['source']} | Passage #{c['chunk_index']} | Score: {c['score']:.4f}]\n{c['text']}"
                        for c in retrieved_docs
                    )
                else:
                    doc_context_str = "NO MATCHING INDEXED DOCUMENTS OR URLS."

                if retrieved_web:
                    web_context_str = "\n\n---\n\n".join(
                        f"[Web #{w['rank']}: {w['title']} | URL: {w['url']}]\n{w['snippet']}"
                        for w in retrieved_web
                    )
                else:
                    web_context_str = "NO LIVE WEB SEARCH RESULTS RETRIEVED."

                if retrieved_memories:
                    mem_context_str = "\n\n---\n\n".join(
                        f"[Past Chat: {m.get('meta', {}).get('session_title', 'Previous Chat')} | "
                        f"Time: {m.get('meta', {}).get('timestamp', '')}]\n{m['text']}"
                        for m in retrieved_memories
                    )
                else:
                    mem_context_str = "NO MATCHING PAST CHAT MEMORIES."

                today_str = datetime.now().strftime("%B %d, %Y")
                if casual_turn:
                    sys_prompt = (
                        f"You are a helpful, natural, conversational AI assistant (Today's date: {today_str}). "
                        "Respond naturally and warmly to greetings, small talk, or general conversation without "
                        "forcing citations or web search mentions. Use the Active Context Window and Recalled "
                        "Past Chat Memories seamlessly if relevant. Do not use emojis."
                    )
                elif strict_grounding:
                    sys_prompt = (
                        f"You are an enterprise analytical assistant (Today's date: {today_str}). "
                        "Answer factual queries strictly using the provided Document/URL Passages, Live Web Results, "
                        "Active Context Window, and Recalled Past Chat Memories. Cite sources inline as "
                        "[Document: name, Passage #N], [Web #N: title], or [Past Chat: session_title]. "
                        "If none of the provided sources contain the answer, state clearly that the available "
                        "sources do not contain that information. Do not use emojis."
                    )
                else:
                    sys_prompt = (
                        f"You are an intelligent, conversational AI assistant (Today's date: {today_str}). "
                        "Support natural normal conversation, coding help, brainstorming, and general Q&A seamlessly. "
                        "Whenever relevant Document/URL Passages, Live Web Results, or Recalled Past Chat Memories "
                        "are provided, integrate them accurately with inline citations ([Document: name, Passage #N], "
                        "[Web #N: title], [Past Chat: session_title]); otherwise answer naturally from your own "
                        "knowledge without refusing. Do not use emojis."
                    )

                chat_payload = [{"role": "system", "content": sys_prompt}]
                chat_payload.extend(window_messages)
                chat_payload.append(
                    {
                        "role": "user",
                        "content": (
                            f"DOCUMENT & URL PASSAGES:\n{doc_context_str}\n\n"
                            f"LIVE WEB SEARCH RESULTS:\n{web_context_str}\n\n"
                            f"RECALLED PREVIOUS CHAT MEMORIES:\n{mem_context_str}\n\n"
                            f"CURRENT USER QUESTION:\n{prompt}"
                        ),
                    }
                )

                try:
                    client = get_groq_client(st.session_state.groq_api_key)
                    stream = client.chat.completions.create(
                        model=active_model,
                        messages=chat_payload,
                        temperature=temperature,
                        max_completion_tokens=max_tokens,
                        top_p=1,
                        stream=True,
                    )

                    def stream_tokens():
                        for event in stream:
                            delta = event.choices[0].delta.content
                            if delta:
                                yield delta

                    answer_text = st.write_stream(stream_tokens())
                    total_ms = (time.perf_counter() - t_start) * 1000.0

                    # Persist meaningful Q&A turns to disk memory (skips greetings & pure refusals)
                    if not casual_turn:
                        mem_mgr.record_turn(
                            session_id=st.session_state.current_session_id,
                            session_title=st.session_state.current_session_title,
                            user_query=prompt,
                            assistant_answer=answer_text,
                        )

                    # Update telemetry
                    n_prev = st.session_state.telemetry["queries"]
                    avg_prev = st.session_state.telemetry["avg_ms"]
                    n_new = n_prev + 1
                    st.session_state.telemetry["queries"] = n_new
                    st.session_state.telemetry["avg_ms"] = ((avg_prev * n_prev) + total_ms) / n_new
                    st.session_state.telemetry["last_doc_hits"] = len(retrieved_docs)
                    st.session_state.telemetry["last_web_hits"] = len(retrieved_web)
                    st.session_state.telemetry["last_mem_hits"] = len(retrieved_memories)
                    st.session_state.telemetry["last_search_ms"] = total_search_ms
                    st.session_state.telemetry["last_ctx_tokens"] = window_tokens_used

                    st.caption(
                        f"Latency: {total_ms:.0f} ms (Retrieval: {total_search_ms:.0f} ms) | "
                        f"Window: {window_tokens_used} tok | "
                        f"Docs: {len(retrieved_docs)} | "
                        f"Web: {len(retrieved_web)} | "
                        f"Memory: {len(retrieved_memories)}"
                    )

                    if retrieved_web:
                        with st.expander(f"Live Web Sources ({len(retrieved_web)})", expanded=False):
                            for w in retrieved_web:
                                st.markdown(
                                    f"""
                                    <div class="web-card">
                                        <div class="source-card-header">
                                            <span>WEB #{w['rank']} &bull; {w['title']}</span>
                                        </div>
                                        <div class="source-card-text">{w['snippet']}</div>
                                        <a class="web-link" href="{w['url']}" target="_blank">{w['url']}</a>
                                    </div>
                                    """,
                                    unsafe_allow_html=True,
                                )

                    if retrieved_memories:
                        with st.expander(
                            f"Recalled Previous Chat Memories ({len(retrieved_memories)})", expanded=False
                        ):
                            for mem in retrieved_memories:
                                mm = mem.get("meta", {})
                                st.markdown(
                                    f"""
                                    <div class="memory-card">
                                        <div class="source-card-header">
                                            <span>MEMORY: {mm.get('session_title', 'Previous Chat')} &bull; {mm.get('timestamp', '')}</span>
                                            <span>Match Score: {mem['score']:.4f}</span>
                                        </div>
                                        <div class="source-card-text">{mem['text']}</div>
                                    </div>
                                    """,
                                    unsafe_allow_html=True,
                                )

                    if retrieved_docs:
                        with st.expander(
                            f"Cited Document & URL Passages ({len(retrieved_docs)})", expanded=False
                        ):
                            for s in retrieved_docs:
                                st.markdown(
                                    f"""
                                    <div class="source-card">
                                        <div class="source-card-header">
                                            <span>{s['source']} &bull; Passage #{s['chunk_index']}</span>
                                            <span>Relevance: {s['score']:.4f}</span>
                                        </div>
                                        <div class="source-card-text">{s['text']}</div>
                                    </div>
                                    """,
                                    unsafe_allow_html=True,
                                )

                    st.session_state.messages.append(
                        {
                            "role": "assistant",
                            "content": answer_text,
                            "sources": retrieved_docs,
                            "web_results": retrieved_web,
                            "memories": retrieved_memories,
                            "latency_ms": total_ms,
                            "search_ms": total_search_ms,
                            "window_tokens": window_tokens_used,
                            "model": active_model,
                        }
                    )
                except Exception as exc:
                    st.error(f"Groq API Error: {exc}")


if __name__ == "__main__":
    main()
