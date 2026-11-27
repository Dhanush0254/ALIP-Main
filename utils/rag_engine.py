"""
Lightweight Retrieval-Augmented Generation engine.

Retrieval: TF-IDF + cosine similarity over document chunks (no external
model downloads needed, so the project runs fully offline).

Generation priority (automatic fallback on error/rate limit):
1. Google AI Studio Gemini Flash (if GEMINI_API_KEY is configured)
2. Groq free-tier open models (if GROQ_API_KEY is configured)
3. Anthropic Claude (if ANTHROPIC_API_KEY is configured)
4. Built-in offline TF-IDF extractive sentence answering (always available)
"""
import logging
import re

import httpx
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

logger = logging.getLogger(__name__)

GEMINI_MODELS = ("gemini-3.5-flash-lite", "gemini-3.1-flash-lite")
GROQ_MODELS = ("openai/gpt-oss-120b", "openai/gpt-oss-20b")


class RAGEngine:
    def __init__(self):
        self.vectorizer = None
        self.matrix = None
        self.chunks = []          # list of chunk text
        self.chunk_meta = []      # list of dicts: {doc_id, doc_name, chunk_index}

    def build_index(self, chunk_records):
        """
        chunk_records: list of dicts with keys 'text', 'doc_id', 'doc_name', 'chunk_index'
        """
        self.chunks = [c["text"] for c in chunk_records]
        self.chunk_meta = chunk_records
        if not self.chunks:
            self.vectorizer = None
            self.matrix = None
            return
        self.vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
        self.matrix = self.vectorizer.fit_transform(self.chunks)

    def retrieve(self, query, top_k=4):
        if not self.chunks or self.vectorizer is None:
            return []
        query_vec = self.vectorizer.transform([query])
        sims = cosine_similarity(query_vec, self.matrix).flatten()
        top_indices = np.argsort(sims)[::-1][:top_k]
        results = []
        for idx in top_indices:
            if sims[idx] <= 0:
                continue
            meta = self.chunk_meta[idx]
            results.append({
                "text": self.chunks[idx],
                "score": float(sims[idx]),
                "doc_id": meta.get("doc_id"),
                "doc_name": meta.get("doc_name"),
                "chunk_index": meta.get("chunk_index"),
            })
        return results

    def _extractive_answer(self, query, retrieved):
        """Pick the sentences most relevant to the query from retrieved chunks."""
        if not retrieved:
            return "No relevant content was found in your uploaded documents for this question. Try uploading related notes first."

        sentences = []
        for r in retrieved:
            for s in re.split(r"(?<=[.!?])\s+", r["text"]):
                s = s.strip()
                if len(s) > 20:
                    sentences.append((s, r["doc_name"]))

        if not sentences:
            return retrieved[0]["text"][:500]

        vectorizer = TfidfVectorizer(stop_words="english")
        try:
            all_texts = [query] + [s for s, _ in sentences]
            mat = vectorizer.fit_transform(all_texts)
            sims = cosine_similarity(mat[0:1], mat[1:]).flatten()
            ranked = sorted(zip(sentences, sims), key=lambda x: x[1], reverse=True)
            top_sents = [s for (s, _doc), score in ranked[:4] if score > 0]
        except ValueError:
            top_sents = [s for s, _ in sentences[:3]]

        if not top_sents:
            top_sents = [s for s, _ in sentences[:3]]

        return " ".join(top_sents)

    @staticmethod
    def _build_prompt(query, retrieved):
        context = "\n\n".join(f"[Source: {r['doc_name']}]\n{r['text']}" for r in retrieved)
        return (
            "You are a helpful study assistant. Answer the student's question clearly and concisely "
            "using ONLY the provided context. If the context does not contain enough information, say so.\n\n"
            f"Context:\n{context}\n\nQuestion: {query}\n\nAnswer:"
        )

    def _gemini_answer(self, prompt, api_key, timeout=15.0):
        for model in GEMINI_MODELS:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            try:
                resp = httpx.post(
                    url,
                    headers={"x-goog-api-key": api_key},
                    json={
                        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                        "generationConfig": {"maxOutputTokens": 600, "temperature": 0.2},
                    },
                    timeout=timeout,
                )
                if resp.status_code != 200:
                    logger.warning("Gemini model %s returned HTTP %s", model, resp.status_code)
                    continue
                data = resp.json()
                candidates = data.get("candidates") or []
                if not candidates:
                    continue
                parts = candidates[0].get("content", {}).get("parts") or []
                text = "\n".join(
                    p.get("text", "") for p in parts if p.get("text") and not p.get("thought")
                ).strip()
                if text:
                    return text
            except Exception as exc:
                logger.warning("Gemini model %s failed: %s", model, type(exc).__name__)
        return None

    def _groq_answer(self, prompt, api_key, timeout=15.0):
        for model in GROQ_MODELS:
            try:
                resp = httpx.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={"Authorization": f"Bearer {api_key}"},
                    json={
                        "model": model,
                        "messages": [{"role": "user", "content": prompt}],
                        "max_tokens": 700,
                        "temperature": 0.2,
                    },
                    timeout=timeout,
                )
                if resp.status_code != 200:
                    logger.warning("Groq model %s returned HTTP %s", model, resp.status_code)
                    continue
                choices = resp.json().get("choices") or []
                if not choices:
                    continue
                text = (choices[0].get("message", {}).get("content") or "").strip()
                if text:
                    return text
            except Exception as exc:
                logger.warning("Groq model %s failed: %s", model, type(exc).__name__)
        return None

    def generate_answer_with_provider(
        self,
        query,
        *,
        gemini_api_key=None,
        groq_api_key=None,
        anthropic_api_key=None,
        top_k=4,
    ):
        """Return (answer, retrieved, provider) where provider is 'gemini', 'groq', 'anthropic', or None."""
        retrieved = self.retrieve(query, top_k=top_k)
        if not retrieved:
            return self._extractive_answer(query, retrieved), retrieved, None

        prompt = self._build_prompt(query, retrieved)

        if gemini_api_key:
            text = self._gemini_answer(prompt, gemini_api_key)
            if text:
                return text, retrieved, "gemini"

        if groq_api_key:
            text = self._groq_answer(prompt, groq_api_key)
            if text:
                return text, retrieved, "groq"

        if anthropic_api_key:
            try:
                return self._llm_answer(query, retrieved, anthropic_api_key), retrieved, "anthropic"
            except Exception as exc:
                logger.warning("Anthropic failed, falling back to extractive: %s", type(exc).__name__)

        return self._extractive_answer(query, retrieved), retrieved, None

    def generate_answer(self, query, api_key=None, top_k=4):
        retrieved = self.retrieve(query, top_k=top_k)

        if api_key:
            try:
                answer = self._llm_answer(query, retrieved, api_key)
                return answer, retrieved
            except Exception:
                # Silently fall back to extractive mode if the API call fails
                pass

        return self._extractive_answer(query, retrieved), retrieved

    def _llm_answer(self, query, retrieved, api_key):
        import anthropic
        prompt = self._build_prompt(query, retrieved)
        client = anthropic.Anthropic(api_key=api_key)
        message = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=500,
            messages=[{"role": "user", "content": prompt}],
        )
        parts = [block.text for block in message.content if getattr(block, "type", "") == "text"]
        return "\n".join(parts).strip() or "I could not generate an answer from the provided context."
