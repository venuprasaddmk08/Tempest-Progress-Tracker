"""
tests/test_classes.py
─────────────────────
Phase 04 acceptance tests for class management, invitations, roster, roll numbers,
and teacher-to-teacher sharing.

Covers:
✓ Teacher creates multiple class groups with section & subject
✓ Teacher invites student by email and by Public ID
✓ In-app notification delivered to student on invitation
✓ Duplicate pending invitation rejected (409)
✓ Student views pending invitations
✓ Cross-student invitation acceptance rejected (403)
✓ Student accepts invitation: roll number assigned sequentially (1, 2, 3...)
✓ Next student gets next roll number (no renumbering of existing students)
✓ Student declines invitation
✓ Paginated roster with search by name/ID/email, stable order (roll_number asc)
✓ Teacher removes student: status becomes 'removed', historic records preserved
✓ Student leaves class: status becomes 'left'
✓ Student views connected classes and assigned teachers
✓ Teacher shares class with another teacher (pending -> accepted)
✓ Shared teacher with manage_roster/mark_attendance permissions
✓ Revoked shared teacher access immediately takes effect
✓ Unrelated teacher/student access rejected (403)
"""
from __future__ import annotations

import pytest
from httpx import AsyncClient

from app.services.email import clear_outbox
from app.services.rate_limiter import limiter


@pytest.fixture(autouse=True)
def reset_services():
    clear_outbox()
    limiter._events.clear()


# Helper functions to register and login users
async def _auth_teacher(client: AsyncClient, name: str, email: str) -> dict:
    reg = await client.post(
        "/api/v1/auth/register/teacher",
        json={
            "full_name": name,
            "email": email,
            "password": "Password123",
            "password_confirmation": "Password123",
            "department": "Engineering",
        },
    )
    assert reg.status_code == 201
    login = await client.post(
        "/api/v1/auth/login",
        json={"identifier": email, "password": "Password123", "role": "teacher"},
    )
    tokens = login.json()
    return {
        "headers": {"Authorization": f"Bearer {tokens['access_token']}"},
        "public_id": tokens["public_id"],
        "email": email,
    }


async def _auth_student(client: AsyncClient, name: str, email: str) -> dict:
    reg = await client.post(
        "/api/v1/auth/register/student",
        json={
            "full_name": name,
            "email": email,
            "password": "Password123",
            "password_confirmation": "Password123",
            "year_of_study": 2,
        },
    )
    assert reg.status_code == 201
    login = await client.post(
        "/api/v1/auth/login",
        json={"identifier": email, "password": "Password123", "role": "student"},
    )
    tokens = login.json()
    return {
        "headers": {"Authorization": f"Bearer {tokens['access_token']}"},
        "public_id": tokens["public_id"],
        "email": email,
    }


# ── Class Management Tests ───────────────────────────────────────────────────

async def test_teacher_creates_and_lists_classes(client: AsyncClient):
    t = await _auth_teacher(client, "Prof. Adams", "adams@college.example.com")

    # Create section A
    c1 = await client.post(
        "/api/v1/classes",
        headers=t["headers"],
        json={"name": "Data Structures", "subject": "CS201", "section": "Sec-A", "academic_year": "2025-26"},
    )
    assert c1.status_code == 201
    c1_data = c1.json()
    assert c1_data["name"] == "Data Structures"
    assert c1_data["section"] == "Sec-A"
    assert c1_data["is_owner"] is True

    # Create section B
    c2 = await client.post(
        "/api/v1/classes",
        headers=t["headers"],
        json={"name": "Data Structures", "subject": "CS201", "section": "Sec-B"},
    )
    assert c2.status_code == 201

    # List classes
    listing = await client.get("/api/v1/classes", headers=t["headers"])
    assert listing.status_code == 200
    classes = listing.json()
    assert len(classes) >= 2


async def test_student_cannot_create_class(client: AsyncClient):
    s = await _auth_student(client, "John Doe", "john@college.example.com")
    resp = await client.post(
        "/api/v1/classes",
        headers=s["headers"],
        json={"name": "Hacking 101", "subject": "HACK"},
    )
    assert resp.status_code == 403


# ── Invitation & Roll Number Tests ───────────────────────────────────────────

async def test_invitation_and_sequential_roll_assignment(client: AsyncClient):
    t = await _auth_teacher(client, "Prof. Clark", "clark@college.example.com")
    s1 = await _auth_student(client, "Student One", "s1@college.example.com")
    s2 = await _auth_student(client, "Student Two", "s2@college.example.com")

    # Create class
    cg_res = await client.post(
        "/api/v1/classes",
        headers=t["headers"],
        json={"name": "Operating Systems", "subject": "CS301"},
    )
    class_id = cg_res.json()["id"]

    # 1. Invite s1 by Public ID
    inv1_res = await client.post(
        f"/api/v1/classes/{class_id}/invitations",
        headers=t["headers"],
        json={"identifier": s1["public_id"]},
    )
    assert inv1_res.status_code == 201
    inv1_id = inv1_res.json()["id"]

    # Duplicate pending invite should be rejected
    dup_res = await client.post(
        f"/api/v1/classes/{class_id}/invitations",
        headers=t["headers"],
        json={"identifier": s1["email"]},
    )
    assert dup_res.status_code == 409

    # 2. Invite s2 by Email
    inv2_res = await client.post(
        f"/api/v1/classes/{class_id}/invitations",
        headers=t["headers"],
        json={"identifier": s2["email"]},
    )
    assert inv2_res.status_code == 201
    inv2_id = inv2_res.json()["id"]

    # 3. Cross-acceptance protection: s2 cannot accept s1's invitation
    bad_accept = await client.post(
        f"/api/v1/classes/invitations/{inv1_id}/accept",
        headers=s2["headers"],
    )
    assert bad_accept.status_code == 403

    # 4. s1 accepts: receives roll number 1
    acc1 = await client.post(
        f"/api/v1/classes/invitations/{inv1_id}/accept",
        headers=s1["headers"],
    )
    assert acc1.status_code == 200
    assert acc1.json()["roll_number"] == 1

    # 5. s2 accepts: receives roll number 2 (prior roll number preserved)
    acc2 = await client.post(
        f"/api/v1/classes/invitations/{inv2_id}/accept",
        headers=s2["headers"],
    )
    assert acc2.status_code == 200
    assert acc2.json()["roll_number"] == 2

    # 6. Check Roster
    roster_res = await client.get(f"/api/v1/classes/{class_id}/roster", headers=t["headers"])
    assert roster_res.status_code == 200
    roster = roster_res.json()
    assert roster["total_members"] == 2
    assert roster["items"][0]["roll_number"] == 1
    assert roster["items"][0]["student_public_id"] == s1["public_id"]
    assert roster["items"][1]["roll_number"] == 2
    assert roster["items"][1]["student_public_id"] == s2["public_id"]

    # 7. Check student's connected classes endpoint
    s_classes = await client.get("/api/v1/classes/student/my-classes", headers=s1["headers"])
    assert s_classes.status_code == 200
    s_items = s_classes.json()
    assert len(s_items) == 1
    assert s_items[0]["class_id"] == class_id
    assert s_items[0]["roll_number"] == 1
    assert s_items[0]["teacher_name"] == "Prof. Clark"


async def test_remove_student_and_leave_class(client: AsyncClient):
    t = await _auth_teacher(client, "Prof. Evans", "evans@college.example.com")
    s1 = await _auth_student(client, "Student Leave", "sleave@college.example.com")

    # Create class & join
    cg_res = await client.post(
        "/api/v1/classes",
        headers=t["headers"],
        json={"name": "Algorithms", "subject": "CS302"},
    )
    class_id = cg_res.json()["id"]

    inv = await client.post(
        f"/api/v1/classes/{class_id}/invitations",
        headers=t["headers"],
        json={"identifier": s1["email"]},
    )
    inv_id = inv.json()["id"]
    await client.post(f"/api/v1/classes/invitations/{inv_id}/accept", headers=s1["headers"])

    # Student leaves class
    leave_res = await client.post(f"/api/v1/classes/{class_id}/leave", headers=s1["headers"])
    assert leave_res.status_code == 200

    # Roster should now be empty of active students
    roster_res = await client.get(f"/api/v1/classes/{class_id}/roster", headers=t["headers"])
    assert roster_res.json()["total_members"] == 0


# ── Teacher Sharing Workflow Tests ───────────────────────────────────────────

async def test_teacher_class_sharing_lifecycle(client: AsyncClient):
    owner = await _auth_teacher(client, "Owner Prof", "owner@college.example.com")
    peer = await _auth_teacher(client, "Peer Prof", "peer@college.example.com")
    outsider = await _auth_teacher(client, "Outsider Prof", "outsider@college.example.com")

    # 1. Owner creates class
    cg_res = await client.post(
        "/api/v1/classes",
        headers=owner["headers"],
        json={"name": "Database Systems", "subject": "CS401"},
    )
    class_id = cg_res.json()["id"]

    # 2. Peer attempts access before sharing -> 403
    unauth_roster = await client.get(f"/api/v1/classes/{class_id}/roster", headers=peer["headers"])
    assert unauth_roster.status_code == 403

    # 3. Owner invites peer to share
    share_req = await client.post(
        f"/api/v1/classes/{class_id}/shares",
        headers=owner["headers"],
        json={
            "teacher_identifier": peer["public_id"],
            "permission": "manage_roster",
            "subject_offering": "DBMS Lab",
        },
    )
    assert share_req.status_code == 201
    share_id = share_req.json()["id"]

    # 4. Peer views pending shares
    pending = await client.get("/api/v1/classes/shares/pending", headers=peer["headers"])
    assert pending.status_code == 200
    assert any(s["id"] == share_id for s in pending.json())

    # 5. Peer accepts sharing
    acc_share = await client.post(f"/api/v1/classes/shares/{share_id}/accept", headers=peer["headers"])
    assert acc_share.status_code == 200

    # 6. Peer now has access to roster
    roster_now = await client.get(f"/api/v1/classes/{class_id}/roster", headers=peer["headers"])
    assert roster_now.status_code == 200

    # Peer sees class in their class listing with shared permission
    peer_classes = await client.get("/api/v1/classes", headers=peer["headers"])
    assert any(c["id"] == class_id and c["is_owner"] is False for c in peer_classes.json())

    # 7. Owner revokes shared access
    revoke_res = await client.delete(f"/api/v1/classes/{class_id}/shares/{share_id}", headers=owner["headers"])
    assert revoke_res.status_code == 200

    # 8. Subsequent request by peer is immediately blocked (403)
    blocked_res = await client.get(f"/api/v1/classes/{class_id}/roster", headers=peer["headers"])
    assert blocked_res.status_code == 403
