"""Dekhbal.ai — Hybrid RAG Retrieval & Citation-Grounded Search Engine (Phase 25)

নতুন ইউজার ও অপারেটরদের জন্য ওয়েবসাইটের সমস্ত ফিচার ও ফেজ (Phase 1–24)-এর ওপর ভিত্তি করে:
  - BM25 + দ্বিভাষিক (বাংলা/Banglish/English) সিনোনিম ও Phase-নম্বর ম্যাচিং রিট্রিভার
  - ইনলাইন সাইটেশনসহ ([1], [2]) ধাপে ধাপে অপারেশন গাইড জেনারেশন
  - সরাসরি UI ট্যাব/মডাল নেভিগেশন অ্যাকশন (One-Click Jump & Configure)
"""

from __future__ import annotations

import json
import math
import re
import threading
import time
from collections import Counter
from typing import Any, Iterator

import httpx
from loguru import logger

from campusshield.assistant.knowledge_base import KnowledgeChunk, build_knowledge_chunks
from campusshield.config.settings import settings

# বাংলা ও ইংরেজি/বাংলিশ সার্চ টার্ম নরমালাইজেশন ম্যাপ
_SYNONYM_MAP: dict[str, tuple[str, ...]] = {
    "ওয়েবক্যাম": ("webcam", "camera", "video"),
    "ওয়েবক্যাম": ("webcam", "camera", "video"),
    "ক্যামেরা": ("camera", "video", "watchdog", "fleet"),
    "ভিডিও": ("video", "upload", "mp4", "stream"),
    "আপলোড": ("upload", "mp4", "video"),
    "মোবাইল": ("mobile", "ip", "camera"),
    "জোন": ("zone", "restricted", "polygon", "editor"),
    "রেস্ট্রিক্টেড": ("restricted", "zone", "polygon"),
    "আঁকবো": ("draw", "polygon", "editor", "zone"),
    "আঁকা": ("draw", "polygon", "editor", "zone"),
    "হেলথ": ("health", "watchdog", "fleet", "restart"),
    "ওয়াচডগ": ("watchdog", "health", "fleet"),
    "রিস্টার্ট": ("restart", "watchdog", "camera"),
    "পতন": ("fall", "pose"),
    "পড়ে": ("fall", "pose"),
    "নিশ্চল": ("inactivity", "worker", "stationary"),
    "অচেতন": ("inactivity", "worker", "down"),
    "লোইটারিং": ("loitering", "pacing", "dwell"),
    "ঘোরাফেরা": ("loitering", "pacing"),
    "ইনসিডেন্ট": ("incident", "report", "sla", "clip"),
    "রিপোর্ট": ("report", "briefing", "ai", "summary"),
    "অ্যাকনলেজ": ("acknowledge", "sla", "assign"),
    "ব্রীচ": ("breach", "sla", "wrong"),
    "ভিড়": ("crowd", "occupancy", "capacity"),
    "ক্রাউড": ("crowd", "occupancy", "capacity"),
    "হিটম্যাপ": ("heatmap", "hotspot", "overlay"),
    "ব্রিফিং": ("briefing", "shift", "markdown"),
    "শিফট": ("shift", "briefing"),
    "ট্রিপওয়্যার": ("tripwire", "line", "footfall", "counter"),
    "ফুটফল": ("footfall", "tripwire", "in", "out"),
    "উল্টো": ("wrong", "way", "tripwire"),
    "টিউনিং": ("tuning", "evaluation", "threshold"),
    "অ্যালার্ট": ("alert", "telegram", "slack", "webhook", "email"),
    "টেলিগ্রাম": ("telegram", "alert", "bot"),
    "স্ল্যাক": ("slack", "alert", "webhook"),
    "ইমেইল": ("email", "smtp", "alert"),
    "লগইন": ("login", "auth", "rbac", "password"),
    "পাসওয়ার্ড": ("password", "login", "auth", "admin"),
    "পাসওয়ার্ড": ("password", "login", "auth", "admin"),
    "অ্যাডমিন": ("admin", "rbac", "role", "login"),
    "রোল": ("role", "rbac", "permission", "operator"),
    "অডিট": ("audit", "trail", "security", "csv"),
    "প্রাইভেসি": ("privacy", "gdpr", "blur", "pixelate"),
    "ব্লার": ("blur", "face", "privacy", "pixelate"),
    "পিক্সেলেট": ("pixelate", "mosaic", "privacy"),
    "স্টোরেজ": ("storage", "retention", "cleanup", "disk"),
    "রিটেনশন": ("retention", "storage", "cleanup"),
    "ক্লিনআপ": ("cleanup", "retention", "dry-run"),
    "কারফিউ": ("curfew", "night", "after-hours", "schedule"),
    "কাস্টডি": ("custody", "sha256", "hmac", "tamper"),
    "হ্যাশ": ("sha256", "custody", "verify"),
    "টেম্পার": ("tamper", "custody", "sha256"),
    "জরুরি": ("emergency", "evacuation", "lockdown", "muster"),
    "ইমার্জেন্সি": ("emergency", "evacuation", "lockdown", "muster"),
    "লকডাউন": ("lockdown", "emergency", "muster"),
    "ইভাকুয়েশন": ("evacuation", "emergency", "muster"),
    "ইভাকুয়েশন": ("evacuation", "emergency", "muster"),
    "ডকার": ("docker", "deploy", "publish"),
    "পাবলিশ": ("publish", "deploy", "docker", "enforce", "rbac"),
    "প্রোডাকশন": ("production", "deploy", "publish", "rbac"),
    "ফেইজ": ("phase",),
    "ফেজ": ("phase",),
    "পরিচালনা": ("setup", "guide", "use"),
    "কিভাবে": ("how", "guide"),
    "কীভাবে": ("how", "guide"),
    "kivabe": ("how", "guide"),
    "phase": ("phase",),
    "sha-256": ("sha256", "custody", "verify"),
    # Banglish (Romanized Bengali) comprehensive vocabulary
    "manush": ("person", "crowd", "occupancy"),
    "manusher": ("person", "crowd", "privacy"),
    "mukh": ("face", "blur", "privacy", "gdpr"),
    "mukher": ("face", "blur", "privacy"),
    "chehara": ("face", "blur", "privacy"),
    "blur": ("blur", "face", "privacy", "pixelate"),
    "mosaic": ("pixelate", "mosaic", "privacy"),
    "privacy": ("privacy", "gdpr", "blur", "pixelate"),
    "chobi": ("snapshot", "frame", "privacy"),
    "akbo": ("draw", "polygon", "editor", "zone"),
    "akবো": ("draw", "polygon", "editor", "zone"),
    "banabo": ("create", "add", "draw", "setup"),
    "toiri": ("create", "add", "setup"),
    "jone": ("zone", "restricted", "polygon"),
    "zone": ("zone", "restricted", "polygon", "editor"),
    "simana": ("boundary", "polygon", "zone"),
    "elaka": ("zone", "restricted", "sector"),
    "probesh": ("entry", "zone", "tripwire"),
    "dhukle": ("entry", "zone", "wrong", "tripwire"),
    "dhuklo": ("in", "tripwire", "entry"),
    "dhuka": ("entry", "in", "tripwire"),
    "ber": ("out", "exit", "tripwire"),
    "ulto": ("wrong", "way", "tripwire"),
    "biporit": ("wrong", "way", "tripwire"),
    "geet": ("gate", "tripwire", "counter"),
    "gate": ("gate", "tripwire", "zone"),
    "line": ("tripwire", "line", "crossing"),
    "gonona": ("counter", "footfall", "crowd", "occupancy"),
    "gunbo": ("counter", "footfall", "tripwire"),
    "kotojon": ("occupancy", "crowd", "counter", "in", "out"),
    "bhir": ("crowd", "occupancy", "capacity", "cluster"),
    "vir": ("crowd", "occupancy", "capacity"),
    "beshi": ("overload", "crowd", "capacity"),
    "jotla": ("cluster", "crowd"),
    "rat": ("night", "curfew", "after-hours"),
    "rate": ("night", "curfew", "after-hours"),
    "raat": ("night", "curfew", "after-hours"),
    "ratre": ("night", "curfew", "after-hours"),
    "bondho": ("curfew", "lockdown", "off", "close"),
    "bondo": ("curfew", "lockdown", "off", "close"),
    "off": ("off", "stop", "curfew"),
    "agun": ("fire", "evacuation", "emergency"),
    "emergency": ("emergency", "evacuation", "lockdown", "muster"),
    "joruri": ("emergency", "critical", "evacuation", "lockdown"),
    "lockdown": ("lockdown", "emergency", "muster"),
    "evacuation": ("evacuation", "emergency", "muster"),
    "drill": ("drill", "emergency", "evacuation"),
    "bachan": ("emergency", "medical", "evacuation"),
    "oshustho": ("medical", "inactivity", "fall"),
    "pore": ("fall", "pose"),
    "porle": ("fall", "pose"),
    "poton": ("fall", "pose"),
    "ocheton": ("inactivity", "worker", "stationary", "medical"),
    "nishchol": ("inactivity", "stationary", "worker"),
    "chupchap": ("inactivity", "stationary"),
    "ghoraphera": ("loitering", "pacing", "dwell"),
    "paychari": ("loitering", "pacing", "dwell"),
    "pachari": ("loitering", "pacing", "dwell"),
    "sondheho": ("loitering", "restricted"),
    "webcame": ("webcam", "camera", "video"),
    "webcam": ("webcam", "camera", "video"),
    "cam": ("camera", "webcam", "video"),
    "notun": ("add", "create", "camera", "user"),
    "jog": ("add", "create"),
    "upload": ("upload", "mp4", "video"),
    "fail": ("offline", "degraded", "restart", "error"),
    "atke": ("degraded", "offline", "restart", "watchdog"),
    "cholche": ("online", "stream", "restart"),
    "chalu": ("start", "enable", "on"),
    "purono": ("old", "retention", "cleanup", "storage"),
    "porishkar": ("cleanup", "retention", "clear"),
    "clean": ("cleanup", "retention", "storage"),
    "khali": ("cleanup", "storage", "disk", "evacuation"),
    "full": ("quota", "storage", "disk", "crowd"),
    "disk": ("disk", "storage", "quota", "retention"),
    "jayga": ("storage", "disk", "quota"),
    "jaiga": ("storage", "disk", "quota"),
    "pass": ("password", "login", "rbac"),
    "password": ("password", "login", "auth", "admin"),
    "login": ("login", "auth", "rbac"),
    "user": ("user", "rbac", "role", "admin"),
    "permission": ("permission", "rbac", "role"),
    "admin": ("admin", "rbac", "role", "login"),
    "alert": ("alert", "telegram", "slack", "webhook", "email"),
    "message": ("alert", "telegram", "slack"),
    "msg": ("alert", "telegram", "slack"),
    "telegram": ("telegram", "alert", "bot"),
    "mail": ("email", "smtp", "alert"),
    "sound": ("alert", "notification", "mute"),
    "report": ("report", "briefing", "ai", "summary"),
    "shifte": ("shift", "briefing"),
    "shift": ("shift", "briefing"),
    "heatmap": ("heatmap", "hotspot", "overlay"),
    "rong": ("heatmap", "jet", "overlay"),
    "tamper": ("tamper", "custody", "sha256", "verify"),
    "jacha": ("verify", "custody", "sha256"),
    "jachai": ("verify", "custody", "sha256"),
    "proshno": ("query", "search", "guide"),
    "publish": ("publish", "deploy", "production", "rbac", "docker"),
    "live": ("live", "monitoring", "stream", "deploy"),
    "fez": ("phase",),
    "faze": ("phase",),
    "phaze": ("phase",),
    "phase": ("phase",),
    "sla": ("sla", "acknowledge", "breach", "assign"),
    "ack": ("acknowledge", "sla", "assign"),
    "assign": ("assign", "acknowledge", "sla"),
    "bichhed": ("breach", "sla"),
}

_TOKEN_RE = re.compile(r"[a-zA-Z0-9_\-]+|[\u0980-\u09FF]+")
_PHASE_NUM_RE = re.compile(r"(?:phase|fez|faze|phaze|ফেইজ|ফেজ)\s*[-#:]?\s*(\d{1,2})", re.IGNORECASE)
_BN_CHAR_RE = re.compile(r"[\u0980-\u09FF]")
_WORD_WS_TOKEN_RE = re.compile(r"\S+\s*|\n")

_BANGLISH_MARKERS = frozenset({
    "ami", "amar", "amr", "amader", "tumi", "tomar", "tmr", "kivabe", "kibhabe", "kemne",
    "korbo", "korte", "korbi", "kora", "kore", "akbo", "banabo", "chalabo", "dekhbo",
    "dekhao", "bolo", "bolen", "bolba", "bhai", "bondhu", "manush", "manusher", "mukh",
    "mukher", "chehara", "agun", "rat", "rate", "raat", "ratre", "ulto", "biporit",
    "bhir", "vir", "kotojon", "purono", "khali", "jayga", "jaiga", "ocheton", "nishchol",
    "chupchap", "ghoraphera", "paychari", "pachari", "notun", "porle", "poton", "gese",
    "gelo", "hoye", "hoyeche", "thake", "theke", "diye", "niye", "jonno", "jnno", "ektu",
    "parbo", "pari", "parchi", "bangla", "banglay", "bengali", "fez", "faze", "phaze",
    "sondheho", "probesh", "dhukle", "dhuklo", "dhuka", "simana", "gunbo", "gonona",
    "jachai", "porishkar", "oshustho", "atke", "cholche", "chalu", "bondho", "bondo",
    "sheta", "seta", "eta", "konta", "kothay", "bichhed", "beshi", "jotla", "webcame",
})

_SWITCH_TO_BN_RE = re.compile(
    r"(বাংলায়|বাংলায়|বাংলাতে|বাংলা(?:\s+করে|\s+বলো|\s+বল|\s+ভাষায়|\s+ভাষায়|\s+বুঝতে)?|"
    r"banglay|bangla\s*te|bangla\s*e|in\s+bangla|to\s+bangla|"
    r"in\s+bengali|to\s+bengali|bengali\s+please|explain\s+in\s+bangla|bangla\s+kore)",
    re.IGNORECASE,
)
_SWITCH_TO_EN_RE = re.compile(
    r"(ইংরেজিতে|ইংরেজি|ইংলিশে|ইংলিশ|ইংরেজী|ইংরেজীতে|"
    r"ingreji(?:te)?|english\s*e|english\s*te|englishe|in\s+english|to\s+english|"
    r"english\s+please|explain\s+in\s+english|say\s+in\s+english|english\s+kore)",
    re.IGNORECASE,
)
_LANG_SWITCH_FILLER = frozenset({
    "বাংলা", "বাংলায়", "বাংলায়", "বাংলাতে", "ইংরেজি", "ইংরেজিতে", "ইংরেজী", "ইংরেজীতে",
    "ইংলিশ", "ইংলিশে", "তুমি", "আপনি", "বলো", "বল", "বলেন", "বুঝিয়ে", "বুঝিয়ে", "বুঝতে",
    "অনুবাদ", "ট্রান্সলেট", "উত্তর", "বিষয়", "বিষয়", "বিষয়টা", "বিষয়টা", "বিষয়টাকে", "বিষয়টাকে",
    "বিষয়টি", "বিষয়টি", "টপিক", "টপিকটা", "টপিকটাকে", "ফিচার", "ফিচারটা", "ফিচারটাকে",
    "এটা", "এটাকে", "এটি", "এইটা", "ওটা", "ওটাকে", "সেটা", "সেটাকে", "আগের", "আগেরটা", "পূর্বের",
    "করে", "করিয়ে", "করিয়ে", "দাও", "দিন", "দেন", "কারণ", "কেননা", "যেহেতু",
    "চাচ্ছি", "চাইছি", "চাই", "পারছি", "প্লিজ", "দয়া", "দয়া", "বিস্তারিত", "সহজ", "সহজভাবে",
    "আবার", "পুনরায়", "পুনরায়", "একটু", "ভালোভাবে", "ভালভাবে", "লিখে", "দেখাও", "দাওনা", "থেকে",
    "bangla", "banglay", "banglate", "bengali", "english", "englishe", "englishte", "ingreji", "ingrejite",
    "tumi", "apni", "bolo", "bol", "bolen", "bolba", "bujhao", "bujhiye", "bujhte",
    "translate", "uttor", "bishoy", "bishoyta", "bishoytake", "topic", "eta", "etake",
    "eita", "ota", "otake", "seta", "setake", "sheta", "ager", "agerta", "kore", "dao", "din", "den",
    "karon", "chacchi", "chai", "parchi", "please", "plz", "bistarito", "shohoj", "abar", "ektu",
    "likhe", "dekhao", "theke", "reply", "explain", "say", "answer", "repeat", "convert",
    "rephrase", "rewrite", "elaborate", "detail", "details", "more", "again", "previous",
    "last", "above", "same", "subject", "thing", "matter", "it", "this", "that",
    "because", "want", "understand", "into", "from", "make", "give", "back", "feature",
})

_STOPWORDS = frozenset({
    "আমি", "আমার", "আমাদের", "এই", "এটা", "সেটা", "কোন", "কোনটা", "কি", "কী", "কেন", "কোথায়",
    "কিভাবে", "কীভাবে", "করবো", "করব", "করে", "করা", "হয়", "হবে", "হয়েছে", "থেকে", "দিয়ে",
    "নিয়ে", "জন্য", "একটু", "দেখায়", "দেখিয়ে", "দাও", "দিন", "বলো", "পারি", "পারবো", "চাই",
    "পরিচালনা", "ব্যবহার", "চালাবো", "সেট", "করতে", "পারছি", "না", "এবং", "ও", "বা", "আর",
    "how", "to", "can", "i", "do", "use", "operate", "run", "guide", "me", "show", "tell",
    "the", "is", "are", "a", "an", "in", "on", "for", "of", "and", "or", "with", "this",
    "that", "what", "which", "setup",
    # Banglish stopwords
    "ami", "amar", "amr", "amader", "ei", "eta", "sheta", "seta", "kon", "konta", "ki", "kono",
    "kivabe", "kibhabe", "kemne", "kothay", "korte", "korbo", "korbi", "kora", "kore", "hoy",
    "hobe", "hoye", "hoyeche", "gese", "gelo", "thake", "theke", "diye", "niye", "jonno", "jnno",
    "ektu", "dekhao", "dekha", "dekhbo", "dao", "din", "bolo", "parbo", "pari", "parchi", "chai",
    "lagbe", "asole", "bondhu", "bhai", "asche", "ache", "ase", "na", "er", "ta", "ti", "gulo",
    "ke", "ba", "ar", "r", "o", "chalabo", "korar", "age", "por", "pore",
})

_STEM_HINTS: tuple[tuple[str, str], ...] = (
    ("webcam", "webcam"),
    ("camera", "camera"),
    ("zone", "zone"),
    ("blur", "blur"),
    ("privacy", "privacy"),
    ("mosaic", "pixelate"),
    ("pixel", "pixelate"),
    ("tripwire", "tripwire"),
    ("curfew", "curfew"),
    ("heatmap", "heatmap"),
    ("evacuat", "evacuation"),
    ("lockdown", "lockdown"),
    ("emergen", "emergency"),
    ("custod", "custody"),
    ("sha256", "sha256"),
    ("telegram", "telegram"),
    ("slack", "slack"),
    ("webhook", "webhook"),
    ("password", "password"),
    ("loiter", "loitering"),
    ("inactiv", "inactivity"),
    ("crow", "crowd"),
    ("retent", "retention"),
    ("brief", "briefing"),
    ("docker", "docker"),
)


def _tokenize(text: str, expand_synonyms: bool = False) -> list[str]:
    raw_tokens = [t.lower() for t in _TOKEN_RE.findall(text or "")]
    out: list[str] = []
    for tok in raw_tokens:
        if (len(tok) <= 1 and not tok.isdigit()) or tok in _STOPWORDS:
            continue
        out.append(tok)
        if expand_synonyms:
            if tok in _SYNONYM_MAP:
                for syn in _SYNONYM_MAP[tok]:
                    if syn not in _STOPWORDS:
                        out.append(syn)
            for prefix, canonical in _STEM_HINTS:
                if prefix in tok and canonical != tok:
                    out.append(canonical)
    return out


class DekhbalRAG:
    """ইন-মেমরি BM25 + সাইটেশন-ভিত্তিক ও কনভারসেশন-মেমোরি সমৃদ্ধ RAG সার্চ ইঞ্জিন (Phase 25)"""

    def __init__(self, chunks: list[KnowledgeChunk] | None = None):
        self.chunks: list[KnowledgeChunk] = chunks or build_knowledge_chunks()
        self._chunk_by_id: dict[str, KnowledgeChunk] = {ch.chunk_id: ch for ch in self.chunks}
        self._doc_tokens: list[list[str]] = [
            _tokenize(ch.searchable_text(), expand_synonyms=True) for ch in self.chunks
        ]
        self._doc_tf: list[Counter[str]] = [Counter(toks) for toks in self._doc_tokens]
        self._avg_dl = sum(len(t) for t in self._doc_tokens) / max(len(self._doc_tokens), 1)
        self._df: Counter[str] = Counter()
        for tf in self._doc_tf:
            for term in tf.keys():
                self._df[term] += 1
        self._n_docs = len(self.chunks)
        self._sessions: dict[str, list[dict[str, Any]]] = {}
        self._sessions_lock = threading.Lock()

    def get_session_history(self, session_id: str | None) -> list[dict[str, Any]]:
        if not session_id:
            return []
        with self._sessions_lock:
            return list(self._sessions.get(session_id, []))

    def clear_session(self, session_id: str | None = None) -> None:
        with self._sessions_lock:
            if session_id:
                self._sessions.pop(session_id, None)
            else:
                self._sessions.clear()

    def _record_turn(
        self,
        session_id: str | None,
        user_text: str,
        assistant_text: str,
        effective_query: str,
        chunk_ids: list[str],
        language: str,
        client_history: list[dict[str, Any]] | None = None,
    ) -> None:
        if not session_id:
            return
        with self._sessions_lock:
            hist = list(self._sessions.get(session_id, []))
            if not hist and client_history:
                hist = list(client_history)
            hist.append({"role": "user", "text": user_text})
            hist.append({
                "role": "assistant",
                "text": assistant_text,
                "effective_query": effective_query,
                "chunk_ids": chunk_ids,
                "language": language,
            })
            self._sessions[session_id] = hist[-30:]

    def retrieve(self, query: str, top_k: int = 4) -> list[tuple[KnowledgeChunk, float]]:
        """প্রশ্ন অনুযায়ী শীর্ষ প্রাসঙ্গিক নলেজ চাঙ্ক ও স্কোর রিটার্ন করো"""
        q_tokens = _tokenize(query, expand_synonyms=True)
        if not q_tokens:
            return []

        phase_matches = {int(m) for m in _PHASE_NUM_RE.findall(query or "")}
        k1 = 1.5
        b = 0.75

        scored: list[tuple[KnowledgeChunk, float]] = []
        for idx, chunk in enumerate(self.chunks):
            tf_map = self._doc_tf[idx]
            dl = max(len(self._doc_tokens[idx]), 1)
            score = 0.0

            for term in q_tokens:
                f = tf_map.get(term, 0)
                if f == 0:
                    continue
                df = self._df.get(term, 0)
                idf = math.log(1.0 + (self._n_docs - df + 0.5) / (df + 0.5))
                denom = f + k1 * (1.0 - b + b * (dl / max(self._avg_dl, 1.0)))
                score += idf * ((f * (k1 + 1.0)) / max(denom, 1e-6))

            # এক্সাক্ট Phase নম্বর ম্যাচ করলে শক্তিশালী বুস্ট (যাতে "Phase 19" জিজ্ঞাসা করলে সোজাসুজি সঠিক চাঙ্ক আসে)
            if phase_matches:
                overlap = phase_matches.intersection(set(chunk.phase_numbers))
                if overlap:
                    specificity = 1.0 / max(len(chunk.phase_numbers), 1)
                    score += 18.0 * specificity + 4.0 * len(overlap)
                else:
                    score *= 0.25

            # নলেজ বেসের কিওয়ার্ড সরাসরি সাবস্ট্রিং ম্যাচ করলে মৃদু বুস্ট
            q_lower = (query or "").lower()
            kw_hits = sum(1 for kw in chunk.keywords if len(kw) >= 3 and kw in q_lower)
            if kw_hits:
                score += 1.2 * min(kw_hits, 4)

            if score > 0.0:
                scored.append((chunk, score))

        scored.sort(key=lambda x: x[1], reverse=True)
        if not scored:
            return []

        # নরমালাইজড কনফিডেন্স স্কোর [0..1]
        max_raw = max(scored[0][1], 1e-6)
        results: list[tuple[KnowledgeChunk, float]] = []
        for ch, raw in scored[: max(1, top_k)]:
            # raw >= 1.5 ভালো ম্যাচ ধরা হয়; নরমালাইজড স্কোর রিট্রিভাল কোয়ালিটি দেখায়
            conf = min(0.99, (raw / max(max_raw, 4.0)) * 0.95)
            if raw >= 2.5:
                conf = max(conf, 0.72)
            results.append((ch, round(conf, 3)))
        return results

    def _non_filler_domain_tokens(self, text: str) -> list[str]:
        tokens = [
            t for t in _tokenize(text, expand_synonyms=False)
            if t not in _LANG_SWITCH_FILLER
        ]
        return tokens

    def _detect_target_language(self, q: str) -> tuple[str, bool]:
        """ইনপুট ভাষা বা explicit language-switch নির্দেশ শনাক্ত করো"""
        bn_matches = list(_SWITCH_TO_BN_RE.finditer(q))
        en_matches = list(_SWITCH_TO_EN_RE.finditer(q))
        if bn_matches and en_matches:
            return ("bn", True) if bn_matches[-1].end() >= en_matches[-1].end() else ("en", True)
        if bn_matches:
            return "bn", True
        if en_matches:
            return "en", True
        if _BN_CHAR_RE.search(q):
            return "bn", False
        raw_words = [w.lower() for w in _TOKEN_RE.findall(q)]
        return ("bn" if any(w in _BANGLISH_MARKERS for w in raw_words) else "en"), False

    def _extract_topic_from_history(self, history: list[dict[str, Any]] | None) -> str | None:
        if not history:
            return None
        for item in reversed(history):
            eff = str(item.get("effective_query") or "").strip()
            if eff and self._non_filler_domain_tokens(eff):
                return eff
        for item in reversed(history):
            if item.get("role") == "user":
                prev_text = str(item.get("text") or item.get("content") or "").strip()
                if prev_text and self._non_filler_domain_tokens(prev_text):
                    return prev_text
        for item in reversed(history):
            chunk_ids = item.get("chunk_ids") or []
            if isinstance(chunk_ids, list) and chunk_ids:
                ch = self._chunk_by_id.get(str(chunk_ids[0]))
                if ch:
                    return f"{ch.title} {ch.phase}"
            citations = item.get("citations") or []
            if isinstance(citations, list) and citations:
                cid = str(citations[0].get("chunk_id") or "")
                ch = self._chunk_by_id.get(cid)
                if ch:
                    return f"{ch.title} {ch.phase}"
        return None

    def _resolve_language_and_query(
        self,
        raw_query: str,
        history: list[dict[str, Any]] | None = None,
    ) -> tuple[str, str]:
        """ইনপুট ভাষা (বাংলা/Banglish -> 'bn', English -> 'en') ও মাল্টি-টার্ন ফলো-আপ হ্যান্ডেল করো"""
        q = (raw_query or "").strip()
        target_lang, has_explicit_switch = self._detect_target_language(q)

        remaining_tokens = self._non_filler_domain_tokens(q)
        has_kb_match = False
        if remaining_tokens:
            expanded_rem = _tokenize(" ".join(remaining_tokens), expand_synonyms=True)
            has_kb_match = any(tok in self._df for tok in expanded_rem)

        is_followup = (not remaining_tokens) or (has_explicit_switch and not has_kb_match)
        if not is_followup and history and not has_kb_match:
            is_followup = True

        if is_followup and history:
            prev_topic = self._extract_topic_from_history(history)
            if prev_topic:
                return target_lang, prev_topic

        return target_lang, q

    def _synthesize_local_answer(
        self,
        query: str,
        retrieved: list[tuple[KnowledgeChunk, float]],
        language: str = "bn",
    ) -> str:
        """রিট্রিভ করা চাঙ্ক থেকে নির্ধারিত ভাষায় ('bn' বা 'en') সাইটেশনসহ [1], [2] গাইড তৈরি করো"""
        primary, _ = retrieved[0]
        if language == "en":
            title = primary.title
            summary = primary.summary_en or primary.summary_bn
            steps = primary.steps_en or primary.steps_bn
            lines: list[str] = [
                f"### {title} [{1}]",
                "",
                f"{summary} [{1}]",
                "",
                "**Step-by-Step Instructions:**",
            ]
            for step_no, step in enumerate(steps, start=1):
                lines.append(f"{step_no}. {step} [{1}]")
            if len(retrieved) > 1:
                lines.append("")
                lines.append("**Related Features & Controls:**")
                for idx, (ch, _sc) in enumerate(retrieved[1:], start=2):
                    lines.append(f"- **{ch.title}** ({ch.phase}): {ch.summary_en or ch.summary_bn} [{idx}]")
            return "\n".join(lines)

        lines = [
            f"### {primary.title_bn} [{1}]",
            "",
            f"{primary.summary_bn} [{1}]",
            "",
            "**কীভাবে পরিচালনা করবেন (ধাপে ধাপে নির্দেশনা):**",
        ]
        for step_no, step in enumerate(primary.steps_bn, start=1):
            lines.append(f"{step_no}. {step} [{1}]")

        if len(retrieved) > 1:
            lines.append("")
            lines.append("**সংশ্লিষ্ট সহায়ক ফিচার ও সংযোগ:**")
            for idx, (ch, _sc) in enumerate(retrieved[1:], start=2):
                lines.append(f"- **{ch.title_bn}** ({ch.phase}): {ch.summary_bn} [{idx}]")

        return "\n".join(lines)

    def _try_llm_rag_synthesis(
        self,
        query: str,
        retrieved: list[tuple[KnowledgeChunk, float]],
        language: str = "bn",
    ) -> str | None:
        """ঐচ্ছিক: বাহ্যিক OpenAI/Ollama কনফিগার করা থাকলে RAG কনটেক্সট দিয়ে সাইটেড উত্তর"""
        if not settings.llm.enabled or settings.llm.provider not in ("openai", "ollama"):
            return None

        context_blocks: list[str] = []
        for idx, (ch, _) in enumerate(retrieved, start=1):
            if language == "en":
                steps_txt = "\n".join(f"  - {s}" for s in (ch.steps_en or ch.steps_bn))
                context_blocks.append(
                    f"[{idx}] {ch.title} ({ch.phase}) | Source: {ch.source_ref}\n"
                    f"Summary: {ch.summary_en or ch.summary_bn}\nSteps:\n{steps_txt}"
                )
            else:
                steps_txt = "\n".join(f"  - {s}" for s in ch.steps_bn)
                context_blocks.append(
                    f"[{idx}] {ch.title_bn} ({ch.phase}) | Source: {ch.source_ref}\n"
                    f"Summary: {ch.summary_bn}\nSteps:\n{steps_txt}"
                )
        context_str = "\n\n".join(context_blocks)
        lang_instruction = "clear natural English" if language == "en" else "clear natural Bengali (বাংলা)"

        prompt = (
            "You are the Dekhbal.ai Security Platform Assistant. "
            f"Answer the user's question in {lang_instruction} using ONLY the verified Context below. "
            "Include inline numeric citations [1], [2] matching the exact source numbers from Context. "
            "Provide concrete step-by-step UI instructions.\n\n"
            f"Context:\n{context_str}\n\nUser Question: {query}"
        )

        headers = {"Content-Type": "application/json"}
        if settings.llm.api_key:
            headers["Authorization"] = f"Bearer {settings.llm.api_key}"

        try:
            resp = httpx.post(
                f"{settings.llm.api_base.rstrip('/')}/chat/completions",
                headers=headers,
                json={
                    "model": settings.llm.model,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.15,
                },
                timeout=settings.llm.timeout_seconds,
            )
            resp.raise_for_status()
            data = resp.json()
            text = data.get("choices", [{}])[0].get("message", {}).get("content", "").strip()
            return text or None
        except Exception as exc:
            logger.debug(f"RAG external LLM skipped/fallback to rag-local: {exc}")
            return None

    def answer(
        self,
        query: str,
        top_k: int = 3,
        history: list[dict[str, Any]] | None = None,
        session_id: str | None = None,
    ) -> dict[str, Any]:
        """RAG পাইপলাইন চালিয়ে নির্ধারিত ভাষায় সাইটেশন, স্টেপ-গাইড ও UI অ্যাকশন রিটার্ন করো"""
        clean_q = (query or "").strip()
        if not clean_q:
            return {
                "query": "",
                "found": False,
                "language": "bn",
                "provider": "rag-local",
                "answer": "অনুগ্রহ করে কোনো প্রশ্ন বা ফিচারের নাম লিখুন (যেমন: 'কিভাবে রেস্ট্রিক্টেড জোন আঁকবো?' বা 'Phase 21')।",
                "citations": [],
                "suggested_actions": [],
                "related_questions": self.get_starter_prompts()[:4],
            }

        stored_history = self.get_session_history(session_id)
        if history and stored_history:
            effective_history = stored_history if len(stored_history) > len(history) else history
        else:
            effective_history = history or stored_history

        target_lang, effective_q = self._resolve_language_and_query(clean_q, history=effective_history)
        retrieved = self.retrieve(effective_q, top_k=top_k)
        if not retrieved or retrieved[0][1] < 0.08:
            not_found_msg = (
                "Sorry, I could not find matching documentation in the Dekhbal.ai knowledge base. "
                "Try asking about Restricted Zones, Webcam/RTSP setup, Privacy Face Blur, Heatmaps, Tripwires, Curfew, RBAC, or Emergency Command."
                if target_lang == "en"
                else "দুঃখিত, এই প্রশ্নের সাথে সরাসরি মিলে এমন কোনো ডকুমেন্টেশন Dekhbal.ai নলেজ বেসে পাওয়া যায়নি। "
                "আপনি জোন আঁকা, ক্যামেরা/Webcam সেটআপ, Privacy Face Blur, হিটম্যাপ, ট্রিপওয়্যার, কারফিউ, RBAC বা Emergency কমান্ড সম্পর্কে জিজ্ঞেস করতে পারেন।"
            )
            return {
                "query": clean_q,
                "found": False,
                "language": target_lang,
                "provider": "rag-local",
                "answer": not_found_msg,
                "citations": [],
                "suggested_actions": [
                    {"label": "Open Live CCTV Monitoring", "ui_tab": "monitoring", "ui_action": None},
                    {"label": "Open Security & RBAC", "ui_tab": "security", "ui_action": None},
                ],
                "related_questions": self.get_starter_prompts()[:4],
            }

        citations = [
            ch.to_citation(index=idx, score=sc, language=target_lang)
            for idx, (ch, sc) in enumerate(retrieved, start=1)
        ]

        llm_answer = self._try_llm_rag_synthesis(effective_q, retrieved, language=target_lang)
        if llm_answer:
            answer_text = llm_answer
            provider = f"rag-{settings.llm.provider}"
        else:
            answer_text = self._synthesize_local_answer(effective_q, retrieved, language=target_lang)
            provider = "rag-local"

        seen_actions: set[tuple[str, str | None]] = set()
        actions: list[dict[str, Any]] = []
        for ch, _ in retrieved:
            key = (ch.ui_tab, ch.ui_action)
            if key not in seen_actions:
                seen_actions.add(key)
                actions.append({
                    "label": ch.ui_action_label,
                    "ui_tab": ch.ui_tab,
                    "ui_action": ch.ui_action,
                    "phase": ch.phase,
                })

        related: list[str] = []
        for ch, _ in retrieved:
            for rq in ch.related_questions:
                if rq not in related:
                    related.append(rq)

        self._record_turn(
            session_id=session_id,
            user_text=clean_q,
            assistant_text=answer_text,
            effective_query=effective_q,
            chunk_ids=[c["chunk_id"] for c in citations],
            language=target_lang,
            client_history=history,
        )

        return {
            "query": clean_q,
            "effective_query": effective_q,
            "found": True,
            "language": target_lang,
            "provider": provider,
            "answer": answer_text,
            "citations": citations,
            "suggested_actions": actions[:3],
            "related_questions": related[:4] or self.get_starter_prompts()[:3],
        }

    def stream_answer(
        self,
        query: str,
        top_k: int = 3,
        history: list[dict[str, Any]] | None = None,
        session_id: str | None = None,
        token_delay_sec: float = 0.015,
    ) -> Iterator[str]:
        """টোকেন-বাই-টোকেন NDJSON স্ট্রিমিং রেসপন্স জেনারেটর (meta -> token* -> done)"""
        res = self.answer(query=query, top_k=top_k, history=history, session_id=session_id)
        meta_payload = {
            "type": "meta",
            "query": res["query"],
            "effective_query": res.get("effective_query", res["query"]),
            "found": res["found"],
            "language": res.get("language", "bn"),
            "provider": res["provider"],
            "citations": res["citations"],
            "suggested_actions": res["suggested_actions"],
            "related_questions": res["related_questions"],
        }
        yield json.dumps(meta_payload, ensure_ascii=False) + "\n"

        tokens = _WORD_WS_TOKEN_RE.findall(res["answer"] or "")
        for tok in tokens:
            yield json.dumps({"type": "token", "delta": tok}, ensure_ascii=False) + "\n"
            if token_delay_sec > 0:
                time.sleep(token_delay_sec)

        yield json.dumps({"type": "done"}, ensure_ascii=False) + "\n"

    def get_starter_prompts(self) -> list[str]:
        return [
            "কিভাবে কাস্টম রেস্ট্রিক্টেড জোন আঁকবো?",
            "ami manusher mukh blur korbo kemne?",
            "আমি Phase 19 কিভাবে পরিচালনা করবো?",
            "agun lagle emergency evacuation kivabe chalabo?",
            "notun camera ba webcam add korbo kivabe?",
            "পাবলিশ করার আগে RBAC ও Security কিভাবে সেট করবো?",
        ]

    def get_topics_catalog(self) -> dict[str, Any]:
        return {
            "total_indexed_guides": len(self.chunks),
            "starter_prompts": self.get_starter_prompts(),
            "topics": [
                {
                    "chunk_id": ch.chunk_id,
                    "phase": ch.phase,
                    "title_bn": ch.title_bn,
                    "ui_tab": ch.ui_tab,
                    "ui_action": ch.ui_action,
                    "ui_action_label": ch.ui_action_label,
                }
                for ch in self.chunks
            ],
        }


# ব্যাকওয়ার্ড-কম্প্যাটিবিলিটি এলিয়াস
CampusShieldRAG = DekhbalRAG
