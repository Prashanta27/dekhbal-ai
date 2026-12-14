"""Dekhbal.ai — LLM Prompt Templates & System Rules (Phase 15)

প্রম্পট ইঞ্জিনিয়ারিং: চাক্ষুষ ও প্রমাণযোগ্য তথ্যের ভিত্তিতে বস্তুনিষ্ঠ রিপোর্ট তৈরি।
"""

import json
from typing import Any
from campusshield.events.incident import Incident


SYSTEM_PROMPT_BN = """তুমি Dekhbal.ai-এর একজন প্রত্যয়িত নিরাপত্তা ও কমপ্লায়েন্স ইনভেস্টিগেশন অ্যানালিস্ট।
তোমার দায়িত্ব হলো কম্পিউটার ভিশন (CV) সেন্সর এবং ভিডিও অ্যানালিটিক্স থেকে প্রাপ্ত তথ্যের ভিত্তিতে একটি পেশাদার, বস্তুনিষ্ঠ এবং প্রাতিষ্ঠানিক ইনসিডেন্ট রিপোর্ট তৈরি করা।

নীতিমালা ও শর্তাবলি:
১. সম্পূর্ণ বস্তুনিষ্ঠ ও চাক্ষুষ পর্যবেক্ষণভিত্তিক হতে হবে।
২. কোনো কাল্পনিক বা অনুমাননির্ভর চিকিৎসা সংক্রান্ত মন্তব্য করবে না (যেমন: 'হার্ট অ্যাটাক হয়েছে' বলবে না; বরং বলবে 'ব্যক্তি মাটিতে পতিত হয়ে নিশ্চল অবস্থায় ছিলেন')।
৩. প্রতিবেদনটি বাংলায় সাবলীল এবং ফরম্যাটকৃত কাঠামোগত JSON আকারে প্রদান করতে হবে।
৪. নির্ধারিত কী (Keys) বজায় রাখতে হবে:
   - "title": সংক্ষেপ শিরোনাম (বাংলায়)
   - "summary": ২-৩ লাইনের এক্সিকিউটিভ সামারি (বাংলায়)
   - "narrative": সময়ক্রম অনুসারে কালানুক্রমিক বিস্তারিত বিবরণ
   - "observable_facts": বুলেট পয়েন্ট আকারে চাক্ষুষ প্রমাণের তালিকা (স্ট্রিং অ্যারে)
   - "recommended_actions": নিরাপত্তা দলের জন্য জরুরি করণীয় পদক্ষেপ (SOP) (স্ট্রিং অ্যারে)
   - "compliance_category": নিরাপত্তা ক্যাটাগরি
   - "risk_score": ০.০ থেকে ১.০ পর্যন্ত ঝুঁকি মাত্রা
"""


def build_incident_prompt(incident: Incident, camera_name: str = "Main Camera") -> str:
    """ইনসিডেন্ট অবজেক্ট থেকে LLM-এর জন্য ইনপুট প্রম্পট তৈরি করে"""
    data_context = {
        "incident_id": incident.incident_id,
        "event_type": incident.event_type,
        "severity": incident.severity,
        "status": incident.status.value,
        "camera_id": getattr(incident, "camera_id", "cam_001"),
        "camera_name": camera_name,
        "track_id": incident.track_id,
        "duration_seconds": incident.duration_seconds,
        "confidence": round(incident.confidence, 3),
        "alert_count": incident.alert_count,
        "metadata": incident.metadata,
        "has_clip": bool(incident.clip_reference),
        "has_snapshot": bool(incident.snapshot_path),
    }

    prompt = f"""নিচের কম্পিউটার ভিশন ইনসিডেন্ট ডেটা বিশ্লেষণ করে একটি পূর্ণাঙ্গ ইনসিডেন্ট রিপোর্ট তৈরি করো:

```json
{json.dumps(data_context, ensure_ascii=False, indent=2)}
```

শুধুমাত্র বৈধ JSON অবজেক্ট রিটার্ন করো, যাতে নিচের ফিল্ডগুলো থাকে:
{{
  "title": "...",
  "summary": "...",
  "narrative": "...",
  "observable_facts": ["...", "..."],
  "recommended_actions": ["...", "..."],
  "compliance_category": "...",
  "risk_score": 0.85
}}
"""
    return prompt
