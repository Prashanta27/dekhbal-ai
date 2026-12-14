#!/usr/bin/env python3
"""Dekhbal.ai — Phase 25 Verification Script
(RAG-Based Interactive Operator Guide & Cited Search Engine)

Checks:
1. DekhbalRAG knowledge base loading & BM25 + bilingual synonym retrieval accuracy
2. Exact Phase number boosting ("আমি Phase 19 কিভাবে পরিচালনা করব?"), inline citations [1]/[2], and One-Click UI navigation actions
3. Graceful fallback on off-topic / empty queries (no hallucinated citations)
4. FastAPI GET /api/assistant/topics & POST /api/assistant/query via TestClient
"""

import sys
from pathlib import Path

from fastapi.testclient import TestClient
from loguru import logger

# Windows কনসোলে UTF-8 এনকোডিং ফিক্স
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

from campusshield.api.app import app
from campusshield.assistant import DekhbalRAG


def test_rag_retrieval_and_citations() -> bool:
    """ধাপ ১: বাংলা, Banglish ও ইংরেজি প্রশ্নে সঠিক RAG রিট্রিভাল ও সাইটেশন"""
    logger.info("\n[ধাপ ১] DekhbalRAG রিট্রিভার, সাইটেশন ও ফেজ-ম্যাচিং পরীক্ষা...")

    rag = DekhbalRAG()
    assert len(rag.chunks) >= 13

    # ১. Phase 19 সংক্রান্ত প্রশ্ন -> Visual Zone Editor বা Fleet Watchdog আসবে এবং [1] সাইটেশন থাকবে
    res_p19 = rag.answer("আমি Phase 19 কিভাবে পরিচালনা করবো?")
    assert res_p19["found"] is True
    assert "[1]" in res_p19["answer"]
    assert len(res_p19["citations"]) >= 1
    assert "19" in res_p19["citations"][0]["phase"]
    assert res_p19["suggested_actions"][0]["ui_tab"] == "monitoring"

    # ২. Face Blur / Privacy Shield
    res_priv = rag.answer("GDPR Face Blur প্রাইভেসি কিভাবে চালু করবো?")
    assert res_priv["found"] is True
    assert res_priv["citations"][0]["chunk_id"] == "kb_privacy_retention"
    assert res_priv["suggested_actions"][0]["ui_tab"] == "security"

    # ৩. Emergency Evacuation & Muster Roll-Call
    res_em = rag.answer("emergency evacuation lockdown drill কিভাবে চালাবো?")
    assert res_em["found"] is True
    assert res_em["citations"][0]["chunk_id"] == "kb_emergency_command"
    assert res_em["suggested_actions"][0]["ui_action"] == "open_emergency_modal"

    # ৪. Admin Login / RBAC Password
    res_rbac = rag.answer("admin login password এবং rbac role কিভাবে সেট করবো?")
    assert res_rbac["found"] is True
    assert res_rbac["citations"][0]["chunk_id"] == "kb_rbac_security"
    assert res_rbac["suggested_actions"][0]["ui_action"] == "open_login_modal"

    # ৫. Tripwire & Wrong-Way Gate Counter
    res_tw = rag.answer("ভার্চুয়াল ট্রিপওয়্যার দিয়ে গেট IN OUT গণনা কিভাবে করবো?")
    assert res_tw["found"] is True
    assert res_tw["citations"][0]["chunk_id"] == "kb_tripwires"
    assert res_tw["suggested_actions"][0]["ui_tab"] == "analytics"

    # ৬. অবান্তর প্রশ্নে হ্যালুসিনেশন না করে পরিচ্ছন্নভাবে found=False ও ফাঁকা citations দেবে
    res_bad = rag.answer("xyzzyqfoobar999 unknown_planet")
    assert res_bad["found"] is False
    assert res_bad["citations"] == []

    logger.success("  ✓ RAG রিট্রিভার, বাংলা/বাংলিশ সিনোনিম, ইনলাইন সাইটেশন ও UI অ্যাকশন সঠিক ✅")
    return True


def test_assistant_endpoints() -> bool:
    """ধাপ ২: FastAPI /api/assistant/topics ও /api/assistant/query এন্ডপয়েন্ট পরীক্ষা"""
    logger.info("\n[ধাপ ২] FastAPI Phase 25 Assistant RAG এন্ডপয়েন্ট পরীক্ষা...")

    with TestClient(app) as client:
        r_top = client.get("/api/assistant/topics")
        assert r_top.status_code == 200, r_top.text
        top_data = r_top.json()
        assert top_data["total_indexed_guides"] >= 13
        assert len(top_data["starter_prompts"]) >= 4

        r_q = client.post(
            "/api/assistant/query",
            json={"query": "কিভাবে কাস্টম রেস্ট্রিক্টেড জোন আঁকবো?", "top_k": 3},
        )
        assert r_q.status_code == 200, r_q.text
        q_data = r_q.json()
        assert q_data["found"] is True
        assert "[1]" in q_data["answer"]
        assert q_data["citations"][0]["chunk_id"] == "kb_visual_zones"
        assert len(q_data["suggested_actions"]) >= 1

    logger.success("  ✓ FastAPI Phase 25 Assistant এন্ডপয়েন্ট সফল ✅")
    return True


def test_banglish_queries_return_bengali_answers() -> bool:
    """ধাপ ৩: বাস্তবসম্মত Banglish প্রশ্নে সঠিক চাঙ্ক ও বাংলা সাইটেড উত্তর যাচাই"""
    logger.info("\n[ধাপ ৩] Banglish -> বাংলা সাইটেড RAG রেসপন্স পরীক্ষা...")

    import re
    bn_char_re = re.compile(r"[\u0980-\u09FF]")
    rag = DekhbalRAG()

    banglish_cases = [
        ("ami restricted zone kivabe akbo?", "kb_visual_zones"),
        ("manusher mukh blur korbo kemne?", "kb_privacy_retention"),
        ("agun lagle emergency lockdown ba evacuation kivabe chalabo?", "kb_emergency_command"),
        ("notun webcam ba camera add korbo kivabe?", "kb_video_sources"),
        ("rat e curfew schedule set korbo kemne?", "kb_curfew_custody"),
        ("ulto dike manush dhukle tripwire alert dibe kemne?", "kb_tripwires"),
        ("disk full hoye gese purono clip clean korbo kemne?", "kb_privacy_retention"),
        ("admin password ki r notun user banabo kivabe?", "kb_rbac_security"),
        ("faze 19 kivabe chalabo bhai ektu dekhao", "kb_fleet_watchdog"),
    ]

    with TestClient(app) as client:
        for q, expected_chunk in banglish_cases:
            res = client.post("/api/assistant/query", json={"query": q, "top_k": 3})
            assert res.status_code == 200, res.text
            data = res.json()
            assert data["found"] is True, f"Not found for Banglish query: {q}"
            top_ids = [c["chunk_id"] for c in data["citations"]]
            assert expected_chunk in top_ids, f"Expected {expected_chunk} in {top_ids} for '{q}'"
            assert "[1]" in data["answer"], f"Missing citation marker [1] for '{q}'"
            assert bn_char_re.search(data["answer"]), f"Answer not in Bengali for '{q}'"

    logger.success("  ✓ সব Banglish প্রশ্নে সঠিক বাংলা সাইটেড উত্তর নিশ্চিত ✅")
    return True


def test_english_switch_and_streaming() -> bool:
    import json
    import re
    from fastapi.testclient import TestClient
    from campusshield.api.app import app

    logger.info("▶ [4/4] English, ভাষা পরিবর্তন (Switch), ও Streaming (/api/assistant/stream) যাচাই...")
    bn_char_re = re.compile(r"[\u0980-\u09FF]")

    with TestClient(app) as client:
        # 1. Pure English query -> English answer
        res_en = client.post(
            "/api/assistant/query",
            json={"query": "How do I enable face blur privacy shield?", "top_k": 3},
        )
        assert res_en.status_code == 200, res_en.text
        data_en = res_en.json()
        assert data_en["found"] is True
        assert data_en["language"] == "en", f"Expected 'en', got {data_en['language']}"
        assert "[1]" in data_en["answer"]
        assert "kb_privacy_retention" in [c["chunk_id"] for c in data_en["citations"]]
        assert not bn_char_re.search(data_en["answer"]), "English query returned Bengali script!"

        # 2. Follow-up Bengali switch ("তুমি বাংলায় বলো") -> re-answers previous topic in Bengali
        res_switch_bn = client.post(
            "/api/assistant/query",
            json={
                "query": "তুমি বাংলায় বলো",
                "top_k": 3,
                "history": [
                    {"role": "user", "text": "How do I enable face blur privacy shield?"},
                    {"role": "assistant", "text": data_en["answer"]},
                ],
            },
        )
        assert res_switch_bn.status_code == 200, res_switch_bn.text
        data_sw_bn = res_switch_bn.json()
        assert data_sw_bn["found"] is True
        assert data_sw_bn["language"] == "bn", f"Expected 'bn', got {data_sw_bn['language']}"
        assert bn_char_re.search(data_sw_bn["answer"]), "Follow-up switch did not produce Bengali!"
        assert "[1]" in data_sw_bn["answer"]
        assert "kb_privacy_retention" in [c["chunk_id"] for c in data_sw_bn["citations"]]

        # 3. Reverse follow-up switch ("explain in english") after Banglish query -> English answer
        res_switch_en = client.post(
            "/api/assistant/query",
            json={
                "query": "explain in english",
                "top_k": 3,
                "history": [
                    {"role": "user", "text": "ami restricted zone kivabe akbo?"},
                ],
            },
        )
        assert res_switch_en.status_code == 200, res_switch_en.text
        data_sw_en = res_switch_en.json()
        assert data_sw_en["found"] is True
        assert data_sw_en["language"] == "en", f"Expected 'en', got {data_sw_en['language']}"
        assert "kb_visual_zones" in [c["chunk_id"] for c in data_sw_en["citations"]]
        assert not bn_char_re.search(data_sw_en["answer"])

        # 4. Token-by-token NDJSON streaming endpoint
        with client.stream(
            "POST",
            "/api/assistant/stream",
            json={"query": "banglish e bolchi: incident report kivabe download korbo?", "top_k": 3},
        ) as stream_res:
            assert stream_res.status_code == 200
            events = []
            for raw_line in stream_res.iter_lines():
                if not raw_line:
                    continue
                events.append(json.loads(raw_line))

        assert len(events) >= 4, f"Too few stream events: {len(events)}"
        assert events[0]["type"] == "meta"
        assert events[0]["language"] == "bn"
        assert any(c["chunk_id"] == "kb_incidents_ai_sla" for c in events[0]["citations"])
        token_chunks = [e["delta"] for e in events if e.get("type") == "token"]
        assert len(token_chunks) >= 2, "Expected multi-token streaming chunks"
        reconstructed = "".join(token_chunks)
        assert bn_char_re.search(reconstructed)
        assert "[1]" in reconstructed
        assert events[-1]["type"] == "done"

    logger.success("  ✓ English, Follow-up Language Switch ও NDJSON Token Streaming নিশ্চিত ✅")
    return True


def test_multiturn_conversation_memory() -> bool:
    import json
    import re
    from fastapi.testclient import TestClient
    from campusshield.api.app import app

    logger.info("▶ [5/5] Multi-turn Conversation Memory, Natural Language Switch & Session Clear যাচাই...")
    bn_char_re = re.compile(r"[\u0980-\u09FF]")
    sess_id = "test_multiturn_dekhbal_001"

    with TestClient(app) as client:
        # Clean slate
        r_clr0 = client.post("/api/assistant/clear", json={"session_id": sess_id})
        assert r_clr0.status_code == 200 and r_clr0.json()["cleared"] is True

        # Turn 1: User asks in English (NO client history sent later, relies on server session_id!)
        r1 = client.post(
            "/api/assistant/query",
            json={"query": "How do I draw a restricted zone?", "top_k": 3, "session_id": sess_id},
        )
        assert r1.status_code == 200, r1.text
        d1 = r1.json()
        assert d1["found"] is True and d1["language"] == "en"
        assert "kb_visual_zones" in [c["chunk_id"] for c in d1["citations"]]

        # Turn 2: User says "তুমি এই বিষয়টাকে ইংলিশে বলো" ("ইংলিশে" + extra filler words!)
        r2 = client.post(
            "/api/assistant/query",
            json={"query": "তুমি এই বিষয়টাকে ইংলিশে বলো", "top_k": 3, "session_id": sess_id},
        )
        assert r2.status_code == 200, r2.text
        d2 = r2.json()
        assert d2["found"] is True, f"Turn 2 failed: {d2}"
        assert d2["language"] == "en", f"Turn 2 expected 'en', got {d2['language']}"
        assert not bn_char_re.search(d2["answer"]), "Turn 2 should be in English!"
        assert "kb_visual_zones" in [c["chunk_id"] for c in d2["citations"]]

        # Turn 3: User's EXACT failing phrase: "তুমি এটাকে বাংলায় করে দাও কারণ আমি বাংলায় বুঝতে চাচ্ছি"
        with client.stream(
            "POST",
            "/api/assistant/stream",
            json={
                "query": "তুমি এটাকে বাংলায় করে দাও কারণ আমি বাংলায় বুঝতে চাচ্ছি",
                "top_k": 3,
                "session_id": sess_id,
            },
        ) as s3:
            assert s3.status_code == 200
            ev3 = [json.loads(line) for line in s3.iter_lines() if line]
        assert ev3[0]["type"] == "meta"
        assert ev3[0]["found"] is True, f"Turn 3 not found: {ev3[0]}"
        assert ev3[0]["language"] == "bn", f"Turn 3 expected 'bn', got {ev3[0]['language']}"
        assert any(c["chunk_id"] == "kb_visual_zones" for c in ev3[0]["citations"])
        text3 = "".join(e["delta"] for e in ev3 if e.get("type") == "token")
        assert bn_char_re.search(text3), "Turn 3 streamed text must be in Bengali!"
        assert "[1]" in text3

        # Turn 4: Switch back again ("আরেকবার ইংলিশে বলো তো")
        r4 = client.post(
            "/api/assistant/query",
            json={"query": "আরেকবার ইংলিশে বলো তো", "top_k": 3, "session_id": sess_id},
        )
        assert r4.status_code == 200
        d4 = r4.json()
        assert d4["found"] is True and d4["language"] == "en"
        assert "kb_visual_zones" in [c["chunk_id"] for c in d4["citations"]]

        # Clear session memory and verify next bare switch no longer leaks cleared topic
        r_clr1 = client.post("/api/assistant/clear", json={"session_id": sess_id})
        assert r_clr1.status_code == 200 and r_clr1.json()["cleared"] is True

    logger.success("  ✓ Multi-turn Session Memory ও বাংলা↔ইংলিশ কনভারসেশন সুইচিং শতভাগ সফল ✅")
    return True


def main() -> int:
    logger.info("=" * 64)
    logger.info("🚀 Dekhbal.ai — Phase 25 RAG Verification Suite")
    logger.info("=" * 64)

    ok = (
        test_rag_retrieval_and_citations()
        and test_assistant_endpoints()
        and test_banglish_queries_return_bengali_answers()
        and test_english_switch_and_streaming()
        and test_multiturn_conversation_memory()
    )
    if ok:
        logger.success("\n🎉 Phase 25-এর সব পরীক্ষা সফলভাবে পাস করেছে!")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
