"""对运行中的服务做端到端冒烟测试（演示模式即可）。

用法：
    python -m research_agent.server --host 127.0.0.1 --port 8011
    python scripts/smoke_test.py http://127.0.0.1:8011
    # 公网模式（PUBLIC_ACCESS=true）需要额外传入访问密码：
    python scripts/smoke_test.py http://127.0.0.1:8011 <ACCESS_PASSWORD>
"""

from __future__ import annotations

import json
import os
import sys

import httpx


def main(base: str, password: str = "") -> int:
    base = base.rstrip("/")
    client = httpx.Client(base_url=base, timeout=60.0)

    if password:
        login = client.post("/api/auth/login", json={"password": password})
        login.raise_for_status()
        print("[ok] login (public access mode)")

    health = client.get("/api/health").json()
    assert health["status"] == "ok", health
    print("[ok] health")

    meta = client.get("/api/meta").json()
    provider = meta["llm"]["provider"]
    print(f"[ok] meta provider={provider}")

    draft_resp = client.post("/api/mistakes/extract", data={"text": "计算 1/2 + 1/3 = ?", "subject": "math"})
    draft_resp.raise_for_status()
    draft = draft_resp.json()
    print("[ok] extract subject=", draft["subject"], "kps=", [k["name"] for k in draft["knowledge_points"]])

    payload = {
        "question_text": draft["question_text"],
        "question_format": "fill",
        "student_answer": "2/5",
        "correct_answer": "5/6",
        "subject": draft["subject"],
        "error_reason": "calculation",
        "difficulty": 3,
        "kp_names": ["分数运算"],
        "ai_summary": draft["ai_summary"],
    }
    created = client.post("/api/mistakes", json=payload)
    created.raise_for_status()
    mistake = created.json()
    mistake_id = mistake["id"]
    print(f"[ok] create mistake id={mistake_id}")

    second = client.post(
        "/api/mistakes",
        json={
            "question_text": "解方程 2x + 3 = 7",
            "question_format": "solve",
            "student_answer": "x=1",
            "correct_answer": "x=2",
            "subject": "math",
            "error_reason": "method",
            "difficulty": 4,
            "kp_names": ["一元一次方程"],
        },
    ).json()
    print(f"[ok] create second mistake id={second['id']}")

    explain_chunks: list[str] = []
    with client.stream("POST", f"/api/mistakes/{mistake_id}/explain", json={"mode": "standard"}) as resp:
        resp.raise_for_status()
        for line in resp.iter_lines():
            if line.startswith("data:"):
                data = line[5:].strip()
                if data != "[DONE]":
                    parsed = json.loads(data)
                    explain_chunks.append(parsed.get("delta", ""))
    explanation = "".join(explain_chunks)
    assert explanation, "explanation empty"
    print(f"[ok] explain stream chars={len(explanation)}")

    tutor_chunks: list[str] = []
    with client.stream("POST", f"/api/mistakes/{mistake_id}/tutor", json={"question": "为什么先通分？"}) as resp:
        resp.raise_for_status()
        for line in resp.iter_lines():
            if line.startswith("data:"):
                data = line[5:].strip()
                if data != "[DONE]":
                    tutor_chunks.append(json.loads(data).get("delta", ""))
    assert "".join(tutor_chunks), "tutor reply empty"
    print("[ok] tutor stream")

    weakness = client.get("/api/weakness", params={"days": 30}).json()
    math = next(s for s in weakness["subjects"] if s["subject"] == "math")
    assert math["weak_points"], weakness
    print("[ok] weakness top=", [w["name"] for w in math["weak_points"][:3]])

    gen = client.post(
        "/api/quizzes/generate",
        params={"wait": "true"},
        json={
            "subjects": {"math": 3, "chinese": 1},
            "mix": {"redo": 0.34, "variant": 0.33, "new": 0.33},
            "duration_min": 30,
        },
    )
    gen.raise_for_status()
    paper = gen.json()
    assert paper["status"] == "ready" and paper["item_count"] == 4, paper
    print(f"[ok] quiz generated id={paper['id']} items={paper['item_count']}")

    answers: dict[str, str] = {}
    for section in paper["sections"]:
        for item in section["items"]:
            answers[str(item["id"])] = item["answer"]
    first_id = str(paper["sections"][0]["items"][0]["id"])
    answers[first_id] = "错误答案"
    submit = client.post(f"/api/quizzes/{paper['id']}/submit", json={"answers": answers}).json()
    result = submit["result"]
    assert result["correct_count"] == 3, result
    print(f"[ok] quiz submitted score={result['total_score']}/{result['full_score']} new_mistakes={result['new_mistakes']}")

    print_html = client.get(f"/api/quizzes/{paper['id']}/print", params={"part": "paper"}).text
    assert "window.print()" in print_html
    answer_html = client.get(f"/api/quizzes/{paper['id']}/print", params={"part": "answer"}).text
    assert "答案：" in answer_html
    print("[ok] print pages")

    index = client.get("/")
    assert index.status_code == 200 and "错题学习助手" in index.text, index.status_code
    spa = client.get("/mistakes/123")
    assert spa.status_code == 200 and 'id="root"' in spa.text, spa.status_code
    manifest = client.get("/manifest.webmanifest")
    assert manifest.status_code == 200 and "错题学习助手" in manifest.text
    sw = client.get("/sw.js")
    assert sw.status_code == 200
    print("[ok] static frontend + PWA manifest + service worker")

    dashboard = client.get("/api/dashboard").json()
    assert dashboard["total"] >= 2, dashboard
    print(f"[ok] dashboard total={dashboard['total']} top_weak={[w['name'] for w in dashboard['top_weak'][:3]]}")

    print("\nALL SMOKE CHECKS PASSED")
    return 0


if __name__ == "__main__":
    base_url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8011"
    access_password = sys.argv[2] if len(sys.argv) > 2 else os.environ.get("SMOKE_PASSWORD", "")
    sys.exit(main(base_url, access_password))
