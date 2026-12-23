import time

import pytest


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


# --------------------------------------------------------------------------- #
# 公网访问保护（PUBLIC_ACCESS / ACCESS_PASSWORD）
# --------------------------------------------------------------------------- #
def test_local_mode_has_no_login(client):
    """默认（PUBLIC_ACCESS 未开启）不需要登录，行为与以前一致。"""
    status = client.get("/api/auth/status").json()
    assert status["auth_required"] is False
    assert status["authenticated"] is True
    resp = client.post("/api/auth/login", json={"password": ""})
    assert resp.status_code == 200
    assert "mt_session" not in resp.cookies
    assert client.get("/api/mistakes").status_code == 200


def test_public_mode_requires_password_to_start(tmp_path, monkeypatch):
    """PUBLIC_ACCESS=true 但没有 ACCESS_PASSWORD 时拒绝启动。"""
    from research_agent.api.main import create_app
    from research_agent.settings import reset_settings_cache

    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data-no-pw"))
    monkeypatch.setenv("PUBLIC_ACCESS", "true")
    monkeypatch.setenv("ACCESS_PASSWORD", "")
    reset_settings_cache()
    try:
        with pytest.raises(RuntimeError, match="ACCESS_PASSWORD"):
            create_app()
    finally:
        reset_settings_cache()


def test_public_mode_login_flow(public_client):
    c = public_client
    assert c.get("/api/health").status_code == 200
    status = c.get("/api/auth/status").json()
    assert status["auth_required"] is True
    assert status["authenticated"] is False
    assert status["session_ttl_days"] == 7

    # 未登录：接口、上传图片、接口文档都是 401
    assert c.get("/api/mistakes").status_code == 401
    assert c.get("/api/meta").status_code == 401
    assert c.post("/api/mistakes", json={"question_text": "x"}).status_code == 401
    assert c.get("/uploads/nope.jpg").status_code == 401
    assert c.get("/docs").status_code == 401
    assert c.get("/openapi.json").status_code == 401
    # 前端静态壳必须能打开，否则浏览器拿不到登录页
    assert c.get("/").status_code in (200, 404)

    # 密码错误
    assert c.post("/api/auth/login", json={"password": "wrong"}).status_code == 401

    # 密码正确 → 下发 HttpOnly + SameSite=Lax 的会话 cookie
    ok = c.post("/api/auth/login", json={"password": "test-pass-123"})
    assert ok.status_code == 200, ok.text
    assert "mt_session" in ok.cookies
    cookie_header = ok.headers.get("set-cookie", "").lower()
    assert "httponly" in cookie_header and "samesite=lax" in cookie_header

    assert c.get("/api/auth/status").json()["authenticated"] is True
    assert c.get("/api/mistakes").status_code == 200
    assert c.get("/api/meta").status_code == 200
    _create_mistake(c)
    # 登录后 SSE 流式讲解依然可用（中间件不缓冲响应）
    with c.stream("POST", "/api/mistakes/1/explain", json={"mode": "standard"}) as resp:
        assert resp.status_code == 200
        assert "演示模式" in "".join(resp.iter_text())

    # 退出登录后恢复 401
    assert c.post("/api/auth/logout").status_code == 200
    assert c.get("/api/mistakes").status_code == 401


def test_public_mode_rejects_tampered_cookie(public_client):
    c = public_client
    c.cookies.set("mt_session", "eyJhIjoxfQ.deadbeef")
    assert c.get("/api/mistakes").status_code == 401

    ok = c.post("/api/auth/login", json={"password": "test-pass-123"})
    token = ok.cookies["mt_session"]
    tampered = token[:-1] + ("A" if token[-1] != "A" else "B")
    c.cookies.set("mt_session", tampered)
    assert c.get("/api/mistakes").status_code == 401


def test_public_mode_rate_limits_repeated_failures(public_client):
    c = public_client
    for _ in range(5):
        assert c.post("/api/auth/login", json={"password": "nope"}).status_code == 401
    blocked = c.post("/api/auth/login", json={"password": "test-pass-123"})
    assert blocked.status_code == 429
    assert "分钟" in blocked.json()["detail"]


def test_auth_guard_token_expiry_and_password_binding():
    from research_agent.api.auth import AuthGuard

    guard = AuthGuard(password="pw-123456", ttl_days=1)
    token = guard.issue_token(now=1000.0)
    assert guard.verify_token(token, now=1000.0 + 3600)
    assert not guard.verify_token(token, now=1000.0 + 2 * 86400)
    # 改密码后旧 cookie 失效
    assert not AuthGuard(password="other-password").verify_token(token, now=1000.0 + 3600)
    # 改签名密钥后旧 cookie 失效（无需改密码即可强制所有设备重新登录）
    assert not AuthGuard(password="pw-123456", secret="another-secret").verify_token(token, now=1000.0 + 3600)
    # payload 被改动
    payload, _, signature = token.partition(".")
    assert not guard.verify_token(payload + "x." + signature, now=1000.0 + 3600)
    # 空 / 非法 token
    assert not guard.verify_token(None)
    assert not guard.verify_token("")
    assert not guard.verify_token("not-a-token")
