"""Third-round integration tests for Auth, Saved Projects, Actuals, Calibration, and Scope Decisions."""

import json
from fastapi.testclient import TestClient

from app.main import app


def test_auth_projects_actuals_calibration_and_scope_decisions():
    with TestClient(app) as client:
        # 1. Register user A
        r_reg = client.post(
            "/api/auth/register",
            headers={"X-Requested-With": "BriefReady"},
            json={
                "name": "Alice",
                "email": "alice_test_round3@example.com",
                "password": "Password123!",
            },
        )
        assert r_reg.status_code in (201, 409)
        if r_reg.status_code == 409:
            r_login = client.post(
                "/api/auth/login",
                headers={"X-Requested-With": "BriefReady"},
                json={"email": "alice_test_round3@example.com", "password": "Password123!"},
            )
            assert r_login.status_code == 200

        # 2. Save a project with a draft plan
        sample_plan = {
            "id": "plan_1",
            "version": 1,
            "status": "approved",
            "rateConfig": {"rate": 50, "unit": "hourly", "currency": "USD"},
            "milestones": [
                {
                    "id": "ms_1",
                    "title": "Core",
                    "purpose": "Core",
                    "description": "Core",
                    "order": 1,
                    "dependencies": [],
                    "tasks": [
                        {
                            "id": "t_1",
                            "title": "Login",
                            "description": "Auth",
                            "effort": {"minHours": 4.0, "maxHours": 8.0},
                            "duration": {"minDays": 0.7, "maxDays": 1.3},
                            "cost": {"minCost": 200, "maxCost": 400, "currency": "USD"},
                        }
                    ],
                }
            ],
            "totalEffort": {"minHours": 4.0, "maxHours": 8.0},
            "totalDuration": {"minDays": 0.7, "maxDays": 1.3},
            "totalCost": {"minCost": 200, "maxCost": 400, "currency": "USD"},
            "durationNote": "Test",
            "createdAt": "2026-12-14T00:00:00Z",
            "updatedAt": "2026-12-14T00:00:00Z",
        }
        r_proj = client.post(
            "/api/projects",
            headers={"X-Requested-With": "BriefReady"},
            json={
                "title": "Test Project",
                "originalRequest": "Build a website with login and dashboard.",
                "analysis": {"projectDomain": "Web Development", "confirmed": [], "unclear": [], "missing": [], "questions": []},
                "brief": {"projectOverview": "Test"},
                "deliverables": [],
                "plan": sample_plan,
                "baseline": sample_plan,
                "status": "approved",
            },
        )
        assert r_proj.status_code == 201
        proj_id = r_proj.json()["id"]

        # 3. Save actuals & reload
        r_act = client.post(
            f"/api/projects/{proj_id}/actuals",
            headers={"X-Requested-With": "BriefReady"},
            json={
                "projectDomain": "Web Development",
                "estimatedMinHours": 4.0,
                "estimatedMaxHours": 8.0,
                "actualHours": 9.0,
                "estimatedMinDays": 0.7,
                "estimatedMaxDays": 1.3,
                "actualDays": 1.5,
                "currency": "USD",
                "scopeChanged": False,
                "varianceReason": "Extra QA",
            },
        )
        assert r_act.status_code == 201

        r_list_act = client.get(f"/api/projects/{proj_id}/actuals")
        assert r_list_act.status_code == 200
        assert len(r_list_act.json()["actuals"]) == 1

        # 4. Rejected scope decision does NOT mutate plan
        r_rej = client.post(
            f"/api/projects/{proj_id}/scope-decisions",
            headers={"X-Requested-With": "BriefReady"},
            json={
                "requestSnippet": "Add mobile app",
                "classification": "potential_scope_change",
                "reason": "New platform",
                "likelyImpact": "High",
                "decision": "rejected",
            },
        )
        assert r_rej.status_code == 201
        assert r_rej.json()["currentVersion"] == 1

        # 5. Accepted scope decision updates plan & increments version
        r_acc = client.post(
            f"/api/projects/{proj_id}/scope-decisions",
            headers={"X-Requested-With": "BriefReady"},
            json={
                "requestSnippet": "Add Stripe payment gateway",
                "classification": "potential_scope_change",
                "reason": "Not in original scope",
                "likelyImpact": "Adds payment integration task",
                "decision": "accepted",
            },
        )
        assert r_acc.status_code == 201
        assert r_acc.json()["currentVersion"] == 2

        r_get = client.get(f"/api/projects/{proj_id}")
        assert r_get.status_code == 200
        updated_plan = r_get.json()["plan"]
        assert len(updated_plan["milestones"][0]["tasks"]) == 2
        assert updated_plan["totalEffort"]["minHours"] == 8.0

        # Cleanup
        client.delete(
            f"/api/projects/{proj_id}",
            headers={"X-Requested-With": "BriefReady"},
        )
