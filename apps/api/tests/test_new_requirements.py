import asyncio
from httpx import AsyncClient, ASGITransport
from app.main import app

async def run_verification():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        r_login = await ac.post("/api/v1/auth/demo-login")
        token = r_login.json()["tokens"]["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # 1. Dashboard
        r_dash = await ac.get("/api/v1/dashboard/overview?lang=zh", headers=headers)
        assert r_dash.status_code == 200, r_dash.text
        dash_data = r_dash.json()
        print("[PASS] Dashboard user_full_name:", dash_data["user_full_name"])
        
        # 2. Roadmap
        r_road = await ac.get("/api/v1/roadmap?lang=zh", headers=headers)
        assert r_road.status_code == 200, r_road.text
        road_data = r_road.json()
        locked_lessons = []
        all_lessons = []
        for lvl in road_data["levels"]:
            for crs in lvl["courses"]:
                for les in crs["lessons"]:
                    all_lessons.append(les)
                    if les["status"] == "locked":
                        locked_lessons.append(les["id"])
        print(f"[PASS] Roadmap open check: total lessons = {len(all_lessons)}, locked = {len(locked_lessons)}")
        assert len(locked_lessons) == 0, f"Found locked lessons: {locked_lessons}"
        
        # 3. Direct Lesson Access
        sample_lesson_id = all_lessons[-1]["id"]
        r_les = await ac.get(f"/api/v1/lessons/{sample_lesson_id}", headers=headers)
        print(f"[PASS] Direct access to lesson {sample_lesson_id}: status={r_les.status_code}")
        assert r_les.status_code == 200, r_les.text
        
        # 4. Continuous Listening Generation
        r_listen = await ac.post("/api/v1/skills/listening/generate", json={"language_code": "en"}, headers=headers)
        assert r_listen.status_code == 200, r_listen.text
        track = r_listen.json()
        print(f"[PASS] Generated Listening Track: id={track['track_id']}, title='{track['title']}', blanks={len(track['dictation_blanks'])}")
        
        # 5. Continuous Speaking Generation
        r_speak = await ac.post("/api/v1/voice/generate-scenario", json={"language_code": "en"}, headers=headers)
        assert r_speak.status_code == 200, r_speak.text
        scen = r_speak.json()
        print(f"[PASS] Generated Speaking Scenario: id={scen['scenario_id']}, title='{scen['title']}'")
        print("\n>>> ALL USER REQUIREMENT VERIFICATION CHECKS PASSED 100%! <<<")

if __name__ == "__main__":
    asyncio.run(run_verification())
