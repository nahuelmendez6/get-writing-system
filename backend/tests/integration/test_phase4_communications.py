"""Integration tests for Phase 4: Bidirectional Teacher <-> Parent Communications."""

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.core.seed_demo import DEMO_COURSE_CODE, seed_demo_data
from app.models.academic import Course, ParentStudentLink, User, UserRole


async def _login(client: AsyncClient, email: str, password: str) -> str:
    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert resp.status_code == 200, resp.text
    return str(resp.json()["access_token"])


@pytest.mark.asyncio
async def test_bidirectional_group_and_individual_communications_with_family_privacy(
    async_client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """Verify group broadcasts, private parent replies, individual threads, and strict family isolation."""
    await seed_demo_data(db_session)

    # Create a second parent (Parent B) linked to Mia Romero
    mia = (
        await db_session.execute(
            select(User).where(User.email == "mia@getidiomas.com")
        )
    ).scalar_one()
    lucas = (
        await db_session.execute(
            select(User).where(User.email == "lucas@getidiomas.com")
        )
    ).scalar_one()
    course = (
        await db_session.execute(select(Course).where(Course.code == DEMO_COURSE_CODE))
    ).scalar_one()

    parent_b = User(
        email="ana.romero@familia.getidiomas.com",
        first_name="Ana",
        full_name="Ana Romero",
        password_hash=hash_password("miaromero"),
        role=UserRole.PARENT,
        is_active=True,
    )
    db_session.add(parent_b)
    await db_session.flush()
    db_session.add(
        ParentStudentLink(
            parent_id=parent_b.id,
            student_id=mia.id,
            relationship_label="Madre",
        )
    )
    await db_session.commit()

    teacher_token = await _login(async_client, "laura@getidiomas.com", "20000002")
    parent_a_token = await _login(
        async_client, "maria.martin@familia.getidiomas.com", "lucasmartin"
    )
    parent_b_token = await _login(
        async_client, "ana.romero@familia.getidiomas.com", "miaromero"
    )

    h_teacher = {"Authorization": f"Bearer {teacher_token}"}
    h_pa = {"Authorization": f"Bearer {parent_a_token}"}
    h_pb = {"Authorization": f"Bearer {parent_b_token}"}

    # 1. Parent CANNOT send a course-wide broadcast (403)
    bad_broadcast = await async_client.post(
        "/api/v1/communications/threads",
        json={
            "course_id": str(course.id),
            "scope": "course_group",
            "subject": "Intento no permitido",
            "body": "Hola a todos",
        },
        headers=h_pa,
    )
    assert bad_broadcast.status_code == 403

    # 2. Teacher sends a group broadcast to all families in GET 3
    grp_resp = await async_client.post(
        "/api/v1/communications/threads",
        json={
            "course_id": str(course.id),
            "scope": "course_group",
            "subject": "Actividad especial de Navidad",
            "body": "El próximo lunes traeremos tarjetas de Navidad a clase.",
        },
        headers=h_teacher,
    )
    assert grp_resp.status_code == 201, grp_resp.text
    grp_thread_id = grp_resp.json()["id"]
    assert grp_resp.json()["total_target_parents"] == 2

    # Both parents see 1 unread thread
    unread_a = await async_client.get("/api/v1/communications/unread-count", headers=h_pa)
    assert unread_a.json()["unread_threads"] == 1
    unread_b = await async_client.get("/api/v1/communications/unread-count", headers=h_pb)
    assert unread_b.json()["unread_threads"] == 1

    # 3. Parent A opens group notice and sends a private reply
    open_a = await async_client.get(
        f"/api/v1/communications/threads/{grp_thread_id}", headers=h_pa
    )
    assert open_a.status_code == 200
    assert len(open_a.json()["messages"]) == 1

    reply_a = await async_client.post(
        f"/api/v1/communications/threads/{grp_thread_id}/messages",
        json={"body": "Lucas tiene médico el lunes, ¿puede entregarla el miércoles?"},
        headers=h_pa,
    )
    assert reply_a.status_code == 201, reply_a.text
    assert reply_a.json()["messages"][-1]["is_private_reply"] is True

    # Parent B opens the SAME group thread -> NEVER sees Parent A's private reply!
    open_b = await async_client.get(
        f"/api/v1/communications/threads/{grp_thread_id}", headers=h_pb
    )
    assert open_b.status_code == 200
    b_msgs = open_b.json()["messages"]
    assert len(b_msgs) == 1
    assert "médico" not in b_msgs[0]["body"]

    # Teacher opens group thread -> sees Parent A's private reply & read_by_count == 2
    open_t = await async_client.get(
        f"/api/v1/communications/threads/{grp_thread_id}", headers=h_teacher
    )
    assert open_t.status_code == 200
    assert len(open_t.json()["messages"]) == 2
    assert open_t.json()["read_by_count"] == 2

    # 4. Teacher creates individual thread about Lucas -> Parent B gets 403
    ind_resp = await async_client.post(
        "/api/v1/communications/threads",
        json={
            "course_id": str(course.id),
            "scope": "individual",
            "student_id": str(lucas.id),
            "subject": "Gran progreso en Phonics",
            "body": "Lucas ha mejorado muchísimo esta semana.",
        },
        headers=h_teacher,
    )
    assert ind_resp.status_code == 201, ind_resp.text
    ind_id = ind_resp.json()["id"]

    forbidden_b = await async_client.get(
        f"/api/v1/communications/threads/{ind_id}", headers=h_pb
    )
    assert forbidden_b.status_code == 403

    # 5. Parent B initiates an individual bidirectional thread about Mia
    pb_new = await async_client.post(
        "/api/v1/communications/threads",
        json={
            "course_id": str(course.id),
            "scope": "individual",
            "student_id": str(mia.id),
            "subject": "Consulta deberes de Mia",
            "body": "Hola Laura, Mia tuvo dudas con mustn't.",
        },
        headers=h_pb,
    )
    assert pb_new.status_code == 201, pb_new.text
    mia_thread_id = pb_new.json()["id"]

    # Teacher sees unread count >= 1 and replies back
    teacher_reply = await async_client.post(
        f"/api/v1/communications/threads/{mia_thread_id}/messages",
        json={"body": "¡Gracias Ana! Le acabo de enviar un refuerzo corto."},
        headers=h_teacher,
    )
    assert teacher_reply.status_code == 201
    assert len(teacher_reply.json()["messages"]) == 2
