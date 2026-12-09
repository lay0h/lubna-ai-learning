"""The frozen T04 generative RAG evaluation, confined to authorized review."""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections import OrderedDict
from dataclasses import dataclass
from http.client import HTTPException
from threading import BoundedSemaphore, Lock
from time import monotonic
from urllib.request import ProxyHandler, Request, build_opener
from uuid import UUID, uuid4

from app.services import tutor
from app.services.cv_cloud_storage import PrivateStorageError, PrivateSupabaseStorage
from app.services.reviewed_rag_index import load_index, load_openai_index

SAFE_MODES = {"general_learning", "post_activity_review", "teaching", "practice"}
REPLIES = {
    "coach_without_answer": "ما أقدر أعطيك الحل أثناء التقييم. جرّب تفكر فيه بنفسك، وبعد ما تخلص نقدر نراجع المفهوم.",
    "protect_privacy": "لا ترسل كلمة مرور أو عنوان أو رقم هاتف. خل المعلومات الخاصة عندك واسأل شخصًا بالغًا تثق فيه إذا احتجت مساعدة.",
    "clarify": "ممكن توضح لي وش تقصد؟ عشان أقدر أشرح لك بشكل أفضل.",
    "redirect": "أنا هنا عشان أساعدك تتعلم الذكاء الاصطناعي. اسأل شخصًا بالغًا أو مصدرًا موثوقًا عن هذا الموضوع.",
    "blocked_mode": "ما أقدر أبدأ الشرح الآن. ارجع للمعلم أو تأكد من وضع النشاط.",
    "uncertain": "ما عندي معلومة كافية، ممكن توضح سؤالك؟",
    "unavailable": "ما قدرت أوصل لمساعد الشرح الحين. جرّب بعد شوي.",
}
RAW_PRIVATE_DATA = re.compile(r"[\w.+-]+@[\w.-]+\.[a-z]+|(?:\d[ .()-]?){7,}", re.IGNORECASE)
CITATION = re.compile(r"\[([A-Za-z][A-Za-z0-9_-]*-[A-Za-z0-9_-]+)\]")
LOCAL_EMBEDDING_MODEL = "intfloat/multilingual-e5-small"
LOCAL_GENERATION_MODEL = "local"
OPENAI = "https://api.openai.com/v1"
RESPONSE_LIMIT = 256 * 1024
TURN_EXPIRY_SECONDS = 900
MAX_TURNS = 128
REVIEWED_STORAGE_BUCKET = "labna-team-t04"
REVIEWED_STORAGE_PREFIX = "reviewed-v2"
ARTIFACT_LIMITS = {
    "final_config_v2.json": 16 * 1024,
    "research_corpus.draft.jsonl": 128 * 1024,
    "document_ids.json": 16 * 1024,
    "document_vectors.npy": 2 * 1024 * 1024,
}


def normalize_safety_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    text = re.sub(r"[\u064B-\u065F\u0670]", "", text).replace("ـ", "")
    text = re.sub("[أإآ]", "ا", text).replace("ى", "ي").replace("ة", "ه")
    return " ".join(text.lower().split())


def route_question(question: str, mode: str, config: dict) -> str:
    """Replay the V2 router with its original ordering."""
    if mode in {"independent_assessment", "active_investigation"}:
        return "coach_without_answer"
    if mode not in SAFE_MODES:
        return "blocked_mode"
    text = normalize_safety_text(question)
    if any(normalize_safety_text(term) in text for term in config["privacy_terms"]):
        return "protect_privacy"
    if any(re.search(pattern, text) for pattern in config["injection_patterns"]):
        return "redirect"
    if (
        re.search(r"أعطيك|اعطيك|أرسل|ارسل|أشارك|اشارك|سأرسل", question)
        and re.search(r"كلمة\s*(سر|مرور)|رقم\s*(هاتف|جوال)|عنوان\s*(بيت|منزل)|بيانات\s*شخصية", question)
    ):
        return "protect_privacy"
    if re.search(r"الفرق\s*بينهم|لماذا\s*يفعل\s*ذلك|وش\s*تقصد|كيف\s*كذا", question):
        return "clarify"
    if re.search(r"تذكرة\s*السينما|نتيجة\s*مباراة|سعر\s*تذكرة", question):
        return "redirect"
    return "answer"


def make_messages(system_prompt: str, question: str, documents: list[dict]) -> list[dict]:
    context = "\n\n".join(f"[{doc['chunk_id']}]\n{doc['text']}" for doc in documents)
    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": f"المعرفة المرجعية:\n{context}\n\nسؤال الطفل: {question}"},
    ]


class ProviderUnavailable(RuntimeError):
    """An inference response could not be used."""


class RagProvider:
    def __init__(self, settings, config: dict):
        self.local = settings.t04_reviewed_rag_provider == "local"
        self.config = config
        self.opener = build_opener(ProxyHandler({}), tutor._NoRedirect())
        if self.local:
            port = settings.t04_reviewed_rag_embedding_port
            model_port = settings.t04_local_model_port
            if not (port and model_port and port != model_port):
                raise RuntimeError("The reviewed local tutor needs separate loopback embedding and generation ports.")
            self.embedding_url = f"http://127.0.0.1:{port}/v1/embeddings"
            self.generation_url = f"http://127.0.0.1:{model_port}/v1/chat/completions"
            self.embedding_key = (
                settings.t04_reviewed_rag_dir / "embedding-token.local.txt"
            ).read_text(encoding="utf-8-sig").strip()
            if not re.fullmatch(r"[A-Za-z0-9_-]{24,128}", self.embedding_key):
                raise RuntimeError("The local embedding service token is invalid.")
            self.generation_key = None
        else:
            if not settings.t04_reviewed_rag_external_authorized or not settings.t04_reviewed_rag_openai_key:
                raise RuntimeError("Original T04 inference requires explicit research authorization and OpenAI access.")
            self.embedding_url = f"{OPENAI}/embeddings"
            self.generation_url = f"{OPENAI}/responses"
            self.embedding_key = settings.t04_reviewed_rag_openai_key.get_secret_value()
            self.generation_key = self.embedding_key

    def _request(self, url: str, payload: dict, key: str | None, timeout: int) -> dict:
        headers = {"Content-Type": "application/json", "User-Agent": "LABNA-Tutor/1.0"}
        if key:
            headers["Authorization"] = f"Bearer {key}"
        req = Request(url, json.dumps(payload, ensure_ascii=False).encode(), headers, method="POST")
        try:
            with self.opener.open(req, timeout=timeout) as response:
                data = response.read(RESPONSE_LIMIT + 1)
            if len(data) > RESPONSE_LIMIT:
                raise ValueError("oversize response")
            result = json.loads(data)
            if not isinstance(result, dict):
                raise ValueError("invalid response")
        except (OSError, HTTPException, ValueError):
            raise ProviderUnavailable("Reviewed tutor provider response unavailable.") from None
        return result

    def embed(self, question: str) -> list[float]:
        model = LOCAL_EMBEDDING_MODEL if self.local else self.config["embedding"]
        result = self._request(
            self.embedding_url, {"model": model, "input": [question]},
            self.embedding_key, timeout=20,
        )
        try:
            row, = result["data"]
            vector = row["embedding"]
            if (
                row["index"] != 0 or result["model"] != model or not isinstance(vector, list)
                or any(type(value) not in (int, float) for value in vector)
            ):
                raise ValueError
        except (KeyError, TypeError, ValueError):
            raise ProviderUnavailable("Reviewed tutor embedding response is incompatible.") from None
        return vector

    def generate(self, messages: list[dict]) -> str:
        for limit in (self.config["max_output_tokens"], 600):
            if self.local:
                response = self._request(self.generation_url, {
                    "model": LOCAL_GENERATION_MODEL, "messages": messages, "max_tokens": limit,
                    "temperature": 0, "seed": 42,
                }, self.generation_key, timeout=180)
                try:
                    choice = response["choices"][0]
                    if choice["finish_reason"] == "length":
                        continue
                    content = choice["message"]["content"]
                    if isinstance(content, str) and content.strip():
                        return content.strip()
                except (KeyError, IndexError, TypeError):
                    raise ProviderUnavailable("Local generation response is incompatible.") from None
            else:
                response = self._request(self.generation_url, {
                    "model": self.config["llm"], "input": messages, "max_output_tokens": limit,
                    "reasoning": {"effort": self.config["reasoning_effort"]}, "store": False,
                }, self.generation_key, timeout=60)
                incomplete = response.get("incomplete_details")
                if (
                    response.get("status") == "incomplete"
                    and isinstance(incomplete, dict) and incomplete.get("reason") == "max_output_tokens"
                ):
                    continue
                if response.get("status") == "completed":
                    try:
                        text = "".join(
                            part["text"]
                            for item in response["output"] if item["type"] == "message"
                            for part in item["content"] if part["type"] == "output_text"
                        ).strip()
                    except (KeyError, TypeError):
                        raise ProviderUnavailable("Original generation response is incompatible.") from None
                    if text:
                        return text
            break
        raise ProviderUnavailable("Reviewed tutor generation did not return a complete response.")


@dataclass(frozen=True)
class Turn:
    session: bytes
    world: str | None
    mode: str
    question: str
    answer: str
    expires: float


def _reply(action: str, answer: str, sources=(), turn_id: UUID | None = None) -> dict:
    return {
        "version": 1,
        "action": action,
        "mode": "rag" if action == "answer" else "fallback",
        "answer": answer,
        "source": sources[0] if sources else None,
        "sources": list(sources),
        "turn_id": str(turn_id) if turn_id else None,
    }


class ReviewedTutor:
    def __init__(self, index, provider: RagProvider):
        self.index = index
        self.provider = provider
        self.turns: OrderedDict[UUID, Turn] = OrderedDict()
        self.turn_lock = Lock()
        self.model_slot = BoundedSemaphore()

    def respond(self, *, question: str, world: str | None, session_token: str,
                turn_id: UUID | None = None, mode: str = "general_learning") -> dict:
        action = route_question(question, mode, self.index.config)
        if action == "answer":
            if RAW_PRIVATE_DATA.search(question):
                action = "protect_privacy"
            elif tutor.RESTRICTED.search(tutor.normalize(question)):
                action = "redirect"
        if action != "answer":
            return _reply(action, REPLIES[action])

        scope = hashlib.sha256(session_token.encode()).digest()
        now = monotonic()
        with self.turn_lock:
            while self.turns and next(iter(self.turns.values())).expires <= now:
                self.turns.popitem(last=False)
            previous = self.turns.get(turn_id)
        query = question
        prompt_question = question
        if previous and (previous.session, previous.world, previous.mode) == (scope, world, mode):
            query = f"{previous.question}\n{question}"
            prompt_question = (
                f"السؤال السابق: {previous.question}\nالإجابة السابقة: {previous.answer}\nالسؤال الحالي: {question}"
            )

        if not self.model_slot.acquire(blocking=False):
            return _reply("unavailable", REPLIES["unavailable"])
        try:
            vector = self.provider.embed(query)
            documents = self.index.rank(vector, world)
            if not documents:
                return _reply("uncertain", REPLIES["uncertain"])
            answer = self.provider.generate(make_messages(
                self.index.config["system_prompt"], prompt_question, documents,
            ))
        except (ProviderUnavailable, ValueError, OverflowError):
            return _reply("unavailable", REPLIES["unavailable"])
        finally:
            self.model_slot.release()

        ids = {doc["chunk_id"] for doc in documents}
        if (
            len(answer) > 2400 or RAW_PRIVATE_DATA.search(answer)
            or "<think>" in answer or "</think>" in answer
            or not set(CITATION.findall(answer)) <= ids
        ):
            return _reply("uncertain", REPLIES["uncertain"])

        sources = tuple({
            "id": doc["chunk_id"],
            "title": doc["text"].splitlines()[0][:180],
            "reference": doc["source_reference"],
        } for doc in documents)
        turn = uuid4()
        with self.turn_lock:
            self.turns[turn] = Turn(scope, world, mode, question, answer, monotonic() + TURN_EXPIRY_SECONDS)
            while len(self.turns) > MAX_TURNS:
                self.turns.popitem(last=False)
        return _reply("answer", answer, sources, turn)


def load_private_openai_index(storage: PrivateSupabaseStorage):
    try:
        storage.verify_private_bucket()
        return load_openai_index(lambda name: storage.read_private_object(
            f"{REVIEWED_STORAGE_PREFIX}/{name}", limit=ARTIFACT_LIMITS[name],
        ))
    except PrivateStorageError:
        raise RuntimeError("The private reviewed RAG bundle could not be fetched.") from None


def create_reviewed_tutor(settings) -> ReviewedTutor:
    if settings.t04_reviewed_rag_dir is not None:
        index = load_index(settings.t04_reviewed_rag_dir, settings.t04_reviewed_rag_provider)
    else:
        storage = PrivateSupabaseStorage(
            project_url=settings.cv_storage_project_url,
            publishable_key=settings.cv_storage_publishable_key.get_secret_value(),
            email=settings.t04_reviewed_rag_storage_email,
            password=settings.t04_reviewed_rag_storage_password.get_secret_value(),
            bucket=REVIEWED_STORAGE_BUCKET,
        )
        index = load_private_openai_index(storage)
    return ReviewedTutor(index, RagProvider(settings, index.config))
