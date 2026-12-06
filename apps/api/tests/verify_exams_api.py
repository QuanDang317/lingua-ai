import httpx

r_auth = httpx.post("http://127.0.0.1:8000/api/v1/auth/login", json={"email": "learner@lingua.ai", "password": "LinguaAI@2026"})
print("Login status:", r_auth.status_code)
tokens = r_auth.json().get("tokens", {})
token = tokens.get("access_token")
headers = {"Authorization": "Bearer " + token}

r_en = httpx.get("http://127.0.0.1:8000/api/v1/exams/overview?language_code=en", headers=headers)
print("Exams EN status:", r_en.status_code)
en_data = r_en.json()
print("EN Mock tests count:", len(en_data.get("mock_tests", [])))
for t in en_data.get("mock_tests", []):
    print("  - [EN]", t["exam_system"], ":", t["title"], "->", t["total_questions"], "questions")

r_zh = httpx.get("http://127.0.0.1:8000/api/v1/exams/overview?language_code=zh", headers=headers)
print("Exams ZH status:", r_zh.status_code)
zh_data = r_zh.json()
print("ZH Mock tests count:", len(zh_data.get("mock_tests", [])))
for t in zh_data.get("mock_tests", []):
    print("  - [ZH]", t["exam_system"], ":", t["title"], "->", t["total_questions"], "questions")
