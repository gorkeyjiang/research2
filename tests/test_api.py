import time


def _create_mistake(client, **overrides):
    payload = {
        "question_text": "计算：1/2 + 1/3 = ?",
        "question_format": "fill",
        "student_answer": "2/5",
        "correct_answer": "5/6",
        "subject": "math",
        "error_reason": "calculation",
        "difficulty": 3,
        "kp_names": ["分数运算"],
    }
    payload.update(overrides)
    resp = client.post("/api/mistakes", json=payload)
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_health_and_meta(client):
    assert client.get("/api/health").json()["status"] == "ok"
    meta = client.get("/api/meta").json()
    assert meta["llm"]["provider"] == "fake"
    assert set(meta["subjects"]) == {"chinese", "math", "english", "science"}
    kps = client.get("/api/knowledge-points", params={"subject": "math"}).json()
    assert any(kp["name"] == "分数运算" and kp["usage_count"] == 0 for kp in kps)


def test_dashboard_empty(client):
    dash = client.get("/api/dashboard").json()
    assert dash["total"] == 0
    assert dash["student"]["name"]
    assert set(dash["by_subject"]) == {"chinese", "math", "english", "science"}


def test_extract_fake(client):
    resp = client.post("/api/mistakes/extract", data={"text": "计算：12 × 8 = ?", "subject": "math"})
    assert resp.status_code == 200, resp.text
    draft = resp.json()
    assert draft["subject"] == "math"
    assert draft["mode"] == "fake"
    assert draft["knowledge_points"]
    # 没有图片也没有文字 -> 400
    assert client.post("/api/mistakes/extract", data={}).status_code == 400


def test_mistake_crud_and_attempts(client):
    m = _create_mistake(client)
    assert m["status"] == "open"
    assert m["knowledge_points"][0]["name"] == "分数运算"
    assert m["subject"] == "math"

    assert len(client.get("/api/mistakes", params={"subject": "math"}).json()) == 1
    assert len(client.get("/api/mistakes", params={"subject": "english"}).json()) == 0

    patched = client.patch(f"/api/mistakes/{m['id']}", json={"error_reason": "concept", "status": "learning"}).json()
    assert patched["error_reason"] == "concept"
    assert patched["status"] == "learning"

    r1 = client.post(f"/api/mistakes/{m['id']}/attempts", json={"result": "correct", "student_answer": "5/6"}).json()
    assert r1["status"] == "learning"
    r2 = client.post(f"/api/mistakes/{m['id']}/attempts", json={"result": "correct", "student_answer": "5/6"}).json()
    assert r2["status"] == "mastered"
    r3 = client.post(f"/api/mistakes/{m['id']}/attempts", json={"result": "wrong"}).json()
    assert r3["status"] == "learning"
    assert len(r3["attempts"]) == 3

    assert client.get("/api/mistakes/9999").status_code == 404
    assert client.delete(f"/api/mistakes/{m['id']}").json()["ok"] is True
    assert client.get("/api/mistakes").json() == []


def test_explain_stream_and_cache(client):
    m = _create_mistake(client)
    with client.stream("POST", f"/api/mistakes/{m['id']}/explain", json={"mode": "standard"}) as resp:
        assert resp.status_code == 200
        body = "".join(resp.iter_text())
    assert "演示模式" in body

    with client.stream("POST", f"/api/mistakes/{m['id']}/explain", json={"mode": "standard"}) as resp:
        body2 = "".join(resp.iter_text())
    assert "cached" in body2

    detail = client.get(f"/api/mistakes/{m['id']}").json()
    assert "演示模式" in detail["explanation"]
    assert detail["explanation_mode"] == "standard"


def test_tutor_stream(client):
    m = _create_mistake(client)
    with client.stream("POST", f"/api/mistakes/{m['id']}/tutor", json={"question": "第一步该怎么做？"}) as resp:
        assert resp.status_code == 200
        body = "".join(resp.iter_text())
    assert "演示模式回复" in body
    history = client.get(f"/api/mistakes/{m['id']}/tutor").json()
    assert len(history) == 2
    assert history[0]["role"] == "user"
    assert history[1]["role"] == "assistant"


def test_weakness(client):
    _create_mistake(client, kp_names=["分数运算"], difficulty=4)
    _create_mistake(
        client,
        question_text="解方程 2x + 3 = 7",
        correct_answer="x=2",
        kp_names=["一元一次方程"],
    )
    data = client.get("/api/weakness", params={"days": 30}).json()
    math = next(s for s in data["subjects"] if s["subject"] == "math")
    assert math["mistake_count"] == 2
    names = [w["name"] for w in math["weak_points"]]
    assert "分数运算" in names and "一元一次方程" in names
    assert math["weak_points"][0]["score"] == 100.0
    assert len(math["weekly"]) == 8
    # 难度更高的题权重更高
    assert names[0] == "分数运算"
    refreshed = client.post("/api/weakness/refresh").json()
    assert len(refreshed["subjects"]) == 4


def test_quiz_generate_submit_flow(client):
    _create_mistake(client, kp_names=["分数运算"])
    _create_mistake(client, question_text="解方程 2x + 3 = 7", correct_answer="x=2", kp_names=["一元一次方程"])

    resp = client.post(
        "/api/quizzes/generate",
        params={"wait": "true"},
        json={
            "subjects": {"math": 3, "chinese": 1},
            "mix": {"redo": 0.34, "variant": 0.33, "new": 0.33},
            "duration_min": 30,
        },
    )
    assert resp.status_code == 200, resp.text
    paper = resp.json()
    assert paper["status"] == "ready", paper
    assert paper["item_count"] == 4
    assert [s["subject"] for s in paper["sections"]] == ["math", "chinese"]
    items = [it for s in paper["sections"] for it in s["items"]]
    assert sum(1 for it in items if it["origin"] == "redo") == 1
    assert any(it["origin"] in ("variant", "new") for it in items)

    target = items[-1]
    regen = client.post(f"/api/quizzes/{paper['id']}/items/{target['id']}/regenerate", json={"origin": "variant"})
    assert regen.status_code == 200, regen.text
    assert regen.json()["origin"] == "variant"
    assert regen.json()["stem"]

    paper = client.get(f"/api/quizzes/{paper['id']}").json()
    answers = {}
    for section in paper["sections"]:
        for it in section["items"]:
            answers[str(it["id"])] = it["answer"]
    wrong_id = str(paper["sections"][0]["items"][0]["id"])
    answers[wrong_id] = "错误答案"

    submit = client.post(f"/api/quizzes/{paper['id']}/submit", json={"answers": answers})
    assert submit.status_code == 200, submit.text
    result = submit.json()["result"]
    assert result["full_score"] == 20.0
    assert result["correct_count"] == 3
    assert result["total_score"] == 15.0

    graded = client.get(f"/api/quizzes/{paper['id']}").json()
    assert graded["status"] == "graded"
    assert graded["attempt"]["total_score"] == 15.0

    print_html = client.get(f"/api/quizzes/{paper['id']}/print", params={"part": "paper"}).text
    assert "打印" in print_html and "姓名" in print_html
    # 打印页用本地 KaTeX 渲染公式
    assert "/katex/katex.min.js" in print_html and "renderMathInElement" in print_html
    answer_html = client.get(f"/api/quizzes/{paper['id']}/print", params={"part": "answer"}).text
    assert "答案：" in answer_html

    dash = client.get("/api/dashboard").json()
    assert dash["latest_paper"]["status"] == "graded"


def test_quiz_background_and_list(client):
    _create_mistake(client)
    resp = client.post("/api/quizzes/generate", json={"subjects": {"math": 1}})
    assert resp.status_code == 200
    paper_id = resp.json()["id"]
    progress = {}
    for _ in range(40):
        progress = client.get(f"/api/quizzes/{paper_id}/progress").json()
        if progress["status"] in ("ready", "error"):
            break
        time.sleep(0.05)
    assert progress["status"] == "ready", progress
    papers = client.get("/api/quizzes").json()
    assert papers[0]["item_count"] == 1

    # 参数校验
    assert client.post("/api/quizzes/generate", json={"subjects": {"math": 0}}).status_code == 400
    assert client.post("/api/quizzes/generate", json={"subjects": {"math": 31}}).status_code == 400
