"""Service layer for bidirectional teacher <-> parent communications."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.v1.endpoints.parent import assert_parent_child_link
from app.communications.models import (
    CommunicationMessage,
    CommunicationReadReceipt,
    CommunicationScope,
    CommunicationThread,
)
from app.communications.schemas import (
    CommunicationEmailDeliverySchema,
    CommunicationMessageSchema,
    CommunicationThreadDetailSchema,
    CommunicationThreadSummarySchema,
    MessageCreateRequest,
    ThreadCreateRequest,
    UnreadCountResponse,
)
from app.core.config import settings
from app.core.email_templates import (
    load_logo_inline_images,
    render_communication_copy_html,
)
from app.core.exceptions import AuthorizationError, BadRequestError, NotFoundError
from app.core.mailer import send_plain_text_email_async
from app.homework.pack_service import ensure_utc
from app.homework.services import HomeworkCurriculumService
from app.models.academic import (
    CourseEnrollment,
    CourseTeacher,
    EnrollmentStatus,
    ParentStudentLink,
    User,
    UserRole,
)


def _visible_messages_for_user(
    thread: CommunicationThread,
    user: User,
) -> list[CommunicationMessage]:
    """Filter thread messages enforcing strict family isolation on group replies."""
    if user.role in (UserRole.SUPERADMIN, UserRole.ADMIN, UserRole.TEACHER):
        return list(thread.messages)
    return [
        m
        for m in thread.messages
        if m.visible_to_parent_id is None or m.visible_to_parent_id == user.id
    ]


def _compute_unread(
    *,
    visible_messages: list[CommunicationMessage],
    receipts: list[CommunicationReadReceipt],
    user_id: uuid.UUID,
) -> bool:
    if not visible_messages:
        return False
    latest = visible_messages[-1]
    if latest.sender_id == user_id:
        return False
    my_receipt = next((r for r in receipts if r.user_id == user_id), None)
    if my_receipt is None:
        return True
    return ensure_utc(latest.created_at) > ensure_utc(my_receipt.last_read_at)


def _serialize_message(msg: CommunicationMessage) -> CommunicationMessageSchema:
    return CommunicationMessageSchema(
        id=msg.id,
        thread_id=msg.thread_id,
        sender_id=msg.sender_id,
        sender_name=msg.sender.full_name if msg.sender is not None else "Sistema",
        sender_role=msg.sender.role if msg.sender is not None else None,
        body=msg.body,
        is_private_reply=msg.visible_to_parent_id is not None,
        visible_to_parent_id=msg.visible_to_parent_id,
        visible_to_parent_name=(
            msg.visible_to_parent.full_name
            if msg.visible_to_parent is not None
            else None
        ),
        created_at=msg.created_at,
    )


class CommunicationService:
    """Handles creation, listing, reading, and replying to bidirectional threads."""

    @staticmethod
    async def _target_parent_ids_for_thread(
        db: AsyncSession,
        thread: CommunicationThread,
    ) -> set[uuid.UUID]:
        if thread.scope == CommunicationScope.INDIVIDUAL and thread.student_id:
            stmt = select(ParentStudentLink.parent_id).where(
                ParentStudentLink.student_id == thread.student_id
            )
            return set((await db.execute(stmt)).scalars().all())

        stmt = (
            select(ParentStudentLink.parent_id)
            .join(
                CourseEnrollment,
                CourseEnrollment.student_id == ParentStudentLink.student_id,
            )
            .where(
                CourseEnrollment.course_id == thread.course_id,
                CourseEnrollment.status.in_(
                    (EnrollmentStatus.ACTIVE, EnrollmentStatus.PRE_ENROLLED)
                ),
            )
        )
        return set((await db.execute(stmt)).scalars().all())

    @staticmethod
    async def _load_thread(
        db: AsyncSession, thread_id: uuid.UUID
    ) -> CommunicationThread | None:
        stmt = (
            select(CommunicationThread)
            .where(CommunicationThread.id == thread_id)
            .options(
                selectinload(CommunicationThread.course),
                selectinload(CommunicationThread.student),
                selectinload(CommunicationThread.creator),
                selectinload(CommunicationThread.messages).selectinload(
                    CommunicationMessage.sender
                ),
                selectinload(CommunicationThread.messages).selectinload(
                    CommunicationMessage.visible_to_parent
                ),
                selectinload(CommunicationThread.read_receipts),
            )
            .execution_options(populate_existing=True)
        )
        return (await db.execute(stmt)).scalar_one_or_none()

    @staticmethod
    async def _assert_thread_access(
        db: AsyncSession,
        *,
        thread: CommunicationThread,
        current_user: User,
    ) -> None:
        if current_user.role in (UserRole.SUPERADMIN, UserRole.ADMIN):
            return
        if current_user.role == UserRole.TEACHER:
            await HomeworkCurriculumService.assert_course_access(
                db, course_id=thread.course_id, current_user=current_user
            )
            return
        if current_user.role == UserRole.PARENT:
            if thread.scope == CommunicationScope.INDIVIDUAL:
                if thread.student_id is None:
                    raise AuthorizationError(
                        message="No tienes acceso a esta conversación."
                    )
                await assert_parent_child_link(
                    db, parent_id=current_user.id, student_id=thread.student_id
                )
                return

            # Course group thread: parent must have at least 1 linked child in course
            enr_stmt = (
                select(CourseEnrollment.id)
                .join(
                    ParentStudentLink,
                    ParentStudentLink.student_id == CourseEnrollment.student_id,
                )
                .where(
                    ParentStudentLink.parent_id == current_user.id,
                    CourseEnrollment.course_id == thread.course_id,
                    CourseEnrollment.status.in_(
                        (EnrollmentStatus.ACTIVE, EnrollmentStatus.PRE_ENROLLED)
                    ),
                )
            )
            if (await db.execute(enr_stmt)).scalar_one_or_none() is None:
                raise AuthorizationError(
                    message="No tienes hijos matriculados en este curso."
                )
            return

        raise AuthorizationError(
            message="Solo docentes, dirección y familias acceden a comunicaciones."
        )

    @classmethod
    async def _upsert_read_receipt(
        cls,
        db: AsyncSession,
        *,
        thread_id: uuid.UUID,
        user_id: uuid.UUID,
        when: datetime,
    ) -> None:
        stmt = select(CommunicationReadReceipt).where(
            CommunicationReadReceipt.thread_id == thread_id,
            CommunicationReadReceipt.user_id == user_id,
        )
        existing = (await db.execute(stmt)).scalar_one_or_none()
        if existing is None:
            db.add(
                CommunicationReadReceipt(
                    thread_id=thread_id,
                    user_id=user_id,
                    last_read_at=when,
                )
            )
        else:
            existing.last_read_at = when
        await db.flush()

    @classmethod
    async def _serialize_summary(
        cls,
        db: AsyncSession,
        *,
        thread: CommunicationThread,
        current_user: User,
    ) -> CommunicationThreadSummarySchema:
        visible = _visible_messages_for_user(thread, current_user)
        last_msg = visible[-1] if visible else None
        target_parent_ids = await cls._target_parent_ids_for_thread(db, thread)
        read_parent_ids = {
            r.user_id
            for r in thread.read_receipts
            if r.user_id in target_parent_ids
        }
        return CommunicationThreadSummarySchema(
            id=thread.id,
            course_id=thread.course_id,
            course_code=thread.course.code if thread.course else "",
            course_name=thread.course.name if thread.course else "",
            scope=thread.scope,
            student_id=thread.student_id,
            student_name=thread.student.full_name if thread.student else None,
            subject=thread.subject,
            created_by_name=thread.creator.full_name if thread.creator else "",
            last_message_at=last_msg.created_at if last_msg else thread.last_message_at,
            last_message_preview=(
                (last_msg.body[:140] + "...")
                if last_msg and len(last_msg.body) > 140
                else (last_msg.body if last_msg else "")
            ),
            message_count=len(visible),
            unread=_compute_unread(
                visible_messages=visible,
                receipts=thread.read_receipts,
                user_id=current_user.id,
            ),
            read_by_count=len(read_parent_ids),
            total_target_parents=len(target_parent_ids),
            created_at=thread.created_at,
        )

    @classmethod
    async def _resolve_email_copy_recipients(
        cls,
        db: AsyncSession,
        *,
        thread: CommunicationThread,
        sender: User,
        visible_to_parent_id: uuid.UUID | None,
    ) -> tuple[list[str], int]:
        """Resolve active recipient emails honoring strict family privacy isolation."""
        if sender.role == UserRole.PARENT:
            teacher_stmt = (
                select(User)
                .join(CourseTeacher, CourseTeacher.teacher_id == User.id)
                .where(
                    CourseTeacher.course_id == thread.course_id,
                    User.is_active.is_(True),
                    User.id != sender.id,
                )
            )
            users = list((await db.execute(teacher_stmt)).scalars().all())
        elif visible_to_parent_id is not None:
            parent_stmt = select(User).where(
                User.id == visible_to_parent_id,
                User.is_active.is_(True),
                User.id != sender.id,
            )
            users = list((await db.execute(parent_stmt)).scalars().all())
        else:
            parent_ids = await cls._target_parent_ids_for_thread(db, thread)
            parent_ids.discard(sender.id)
            if not parent_ids:
                return [], 0
            parents_stmt = select(User).where(
                User.id.in_(parent_ids),
                User.is_active.is_(True),
            )
            users = list((await db.execute(parents_stmt)).scalars().all())

        emails: list[str] = []
        seen: set[str] = set()
        skipped_no_email = 0
        for u in users:
            cleaned = (u.email or "").strip().lower()
            if not cleaned:
                skipped_no_email += 1
                continue
            if cleaned not in seen:
                seen.add(cleaned)
                emails.append(cleaned)
        return emails, skipped_no_email

    @classmethod
    async def _dispatch_email_copy(
        cls,
        db: AsyncSession,
        *,
        thread: CommunicationThread,
        message_body: str,
        sender: User,
        visible_to_parent_id: uuid.UUID | None,
    ) -> CommunicationEmailDeliverySchema:
        """Send an email copy of a communication message via SMTP without failing the save."""
        recipients, skipped_no_email = await cls._resolve_email_copy_recipients(
            db,
            thread=thread,
            sender=sender,
            visible_to_parent_id=visible_to_parent_id,
        )
        if not recipients:
            return CommunicationEmailDeliverySchema(
                requested=True,
                sent_count=0,
                failed_count=0,
                skipped_no_email=skipped_no_email,
                delivery_channel="no_recipient_email",
                detail="Mensaje guardado, pero no hay destinatarios con correo electrónico configurado.",
            )

        if not settings.SMTP_HOST.strip():
            return CommunicationEmailDeliverySchema(
                requested=True,
                sent_count=0,
                failed_count=0,
                skipped_no_email=skipped_no_email,
                delivery_channel="smtp_unconfigured",
                detail="Mensaje guardado en la plataforma. SMTP no configurado en entorno local.",
            )

        course_code = thread.course.code if thread.course else "Get Idiomas"
        course_name = thread.course.name if thread.course else "Curso"
        student_line = (
            f"Alumno/a: {thread.student.full_name}\n"
            if thread.student is not None
            else ""
        )
        private_tag = "[Privado] " if visible_to_parent_id is not None else ""
        portal_url = settings.FRONTEND_PUBLIC_BASE_URL.rstrip("/")
        subject = f"Get Idiomas · {private_tag}{course_code}: {thread.subject}"
        body = (
            f"Hola,\n\n"
            f"Has recibido una nueva comunicación en Get Idiomas.\n\n"
            f"De: {sender.full_name}\n"
            f"Curso: {course_name} ({course_code})\n"
            f"{student_line}"
            f"Asunto: {thread.subject}\n\n"
            f"{message_body}\n\n"
            f"Puedes leer y responder desde la plataforma:\n"
            f"{portal_url}/login\n"
        )

        inline_images = load_logo_inline_images()
        html_body = render_communication_copy_html(
            sender_name=sender.full_name,
            course_name=course_name,
            course_code=course_code,
            subject=thread.subject,
            message_body=message_body,
            student_name=thread.student.full_name if thread.student else None,
            is_private=visible_to_parent_id is not None,
            portal_login_url=f"{portal_url}/login",
            has_logo=bool(inline_images),
        )

        sent_count = 0
        failed_count = 0
        for email_addr in recipients:
            outcome = await send_plain_text_email_async(
                recipient_email=email_addr,
                subject=subject,
                body=body,
                html_body=html_body,
                inline_images=inline_images,
                context="communications_copy",
            )
            if outcome.sent:
                sent_count += 1
            else:
                failed_count += 1

        if sent_count > 0 and failed_count == 0:
            plural = "destinatario" if sent_count == 1 else "destinatarios"
            return CommunicationEmailDeliverySchema(
                requested=True,
                sent_count=sent_count,
                failed_count=0,
                skipped_no_email=skipped_no_email,
                delivery_channel="smtp",
                detail=f"Copia enviada por correo a {sent_count} {plural}.",
            )
        if sent_count > 0 and failed_count > 0:
            return CommunicationEmailDeliverySchema(
                requested=True,
                sent_count=sent_count,
                failed_count=failed_count,
                skipped_no_email=skipped_no_email,
                delivery_channel="partial",
                detail=(
                    f"Copia enviada por correo a {sent_count} destinatario(s), "
                    f"con {failed_count} fallo(s) SMTP."
                ),
            )
        return CommunicationEmailDeliverySchema(
            requested=True,
            sent_count=0,
            failed_count=failed_count,
            skipped_no_email=skipped_no_email,
            delivery_channel="smtp_error",
            detail="Mensaje guardado en la plataforma, pero falló el envío por SMTP.",
        )

    @classmethod
    async def create_thread(
        cls,
        db: AsyncSession,
        *,
        payload: ThreadCreateRequest,
        current_user: User,
    ) -> CommunicationThreadDetailSchema:
        """Create a course broadcast (teacher/admin) or individual thread (teacher/admin/parent)."""
        if current_user.role == UserRole.PARENT:
            if payload.scope != CommunicationScope.INDIVIDUAL:
                raise AuthorizationError(
                    message="Las familias solo pueden iniciar conversaciones individuales con el profesor.",
                    error_code="PARENT_BROADCAST_FORBIDDEN",
                )
            assert payload.student_id is not None
            await assert_parent_child_link(
                db, parent_id=current_user.id, student_id=payload.student_id
            )
            enr_check = (
                await db.execute(
                    select(CourseEnrollment.id).where(
                        CourseEnrollment.course_id == payload.course_id,
                        CourseEnrollment.student_id == payload.student_id,
                        CourseEnrollment.status.in_(
                            (EnrollmentStatus.ACTIVE, EnrollmentStatus.PRE_ENROLLED)
                        ),
                    )
                )
            ).scalar_one_or_none()
            if enr_check is None:
                raise BadRequestError(
                    message="El estudiante no está matriculado en el curso seleccionado."
                )
        elif current_user.role in (
            UserRole.SUPERADMIN,
            UserRole.ADMIN,
            UserRole.TEACHER,
        ):
            await HomeworkCurriculumService.assert_course_access(
                db, course_id=payload.course_id, current_user=current_user
            )
            if payload.scope == CommunicationScope.INDIVIDUAL:
                assert payload.student_id is not None
                enr_check = (
                    await db.execute(
                        select(CourseEnrollment.id).where(
                            CourseEnrollment.course_id == payload.course_id,
                            CourseEnrollment.student_id == payload.student_id,
                        )
                    )
                ).scalar_one_or_none()
                if enr_check is None:
                    raise NotFoundError(
                        message="El alumno seleccionado no está matriculado en este curso."
                    )
        else:
            raise AuthorizationError(
                message="Tu rol no tiene acceso a comunicaciones con familias."
            )

        now = datetime.now(UTC)
        thread = CommunicationThread(
            course_id=payload.course_id,
            scope=payload.scope,
            student_id=payload.student_id,
            subject=payload.subject,
            created_by_id=current_user.id,
            last_message_at=now,
        )
        db.add(thread)
        await db.flush()

        msg = CommunicationMessage(
            thread_id=thread.id,
            sender_id=current_user.id,
            body=payload.body,
            visible_to_parent_id=None,
            send_email_copy=payload.send_email_copy,
        )
        db.add(msg)
        await cls._upsert_read_receipt(
            db, thread_id=thread.id, user_id=current_user.id, when=now
        )
        await db.commit()

        reloaded = await cls._load_thread(db, thread.id)
        assert reloaded is not None
        email_delivery: CommunicationEmailDeliverySchema | None = None
        if payload.send_email_copy:
            email_delivery = await cls._dispatch_email_copy(
                db,
                thread=reloaded,
                message_body=payload.body,
                sender=current_user,
                visible_to_parent_id=None,
            )
        summary = await cls._serialize_summary(
            db, thread=reloaded, current_user=current_user
        )
        visible = _visible_messages_for_user(reloaded, current_user)
        return CommunicationThreadDetailSchema(
            **summary.model_dump(),
            messages=[_serialize_message(m) for m in visible],
            email_delivery=email_delivery,
        )

    @classmethod
    async def list_threads(
        cls,
        db: AsyncSession,
        *,
        current_user: User,
        course_id: uuid.UUID | None = None,
        student_id: uuid.UUID | None = None,
        scope: CommunicationScope | None = None,
    ) -> list[CommunicationThreadSummarySchema]:
        """List accessible threads for ADMIN, TEACHER, or PARENT."""
        stmt = (
            select(CommunicationThread)
            .options(
                selectinload(CommunicationThread.course),
                selectinload(CommunicationThread.student),
                selectinload(CommunicationThread.creator),
                selectinload(CommunicationThread.messages).selectinload(
                    CommunicationMessage.sender
                ),
                selectinload(CommunicationThread.messages).selectinload(
                    CommunicationMessage.visible_to_parent
                ),
                selectinload(CommunicationThread.read_receipts),
            )
            .order_by(CommunicationThread.last_message_at.desc())
        )

        if current_user.role == UserRole.TEACHER:
            assigned_course_ids = list(
                (
                    await db.execute(
                        select(CourseTeacher.course_id).where(
                            CourseTeacher.teacher_id == current_user.id
                        )
                    )
                )
                .scalars()
                .all()
            )
            if not assigned_course_ids:
                return []
            stmt = stmt.where(CommunicationThread.course_id.in_(assigned_course_ids))
        elif current_user.role == UserRole.PARENT:
            linked_child_ids = list(
                (
                    await db.execute(
                        select(ParentStudentLink.student_id).where(
                            ParentStudentLink.parent_id == current_user.id
                        )
                    )
                )
                .scalars()
                .all()
            )
            if not linked_child_ids:
                return []
            child_course_ids = list(
                (
                    await db.execute(
                        select(CourseEnrollment.course_id)
                        .where(
                            CourseEnrollment.student_id.in_(linked_child_ids),
                            CourseEnrollment.status.in_(
                                (
                                    EnrollmentStatus.ACTIVE,
                                    EnrollmentStatus.PRE_ENROLLED,
                                )
                            ),
                        )
                        .distinct()
                    )
                )
                .scalars()
                .all()
            )
            conditions = [
                (
                    (CommunicationThread.scope == CommunicationScope.INDIVIDUAL)
                    & (CommunicationThread.student_id.in_(linked_child_ids))
                )
            ]
            if child_course_ids:
                conditions.append(
                    (CommunicationThread.scope == CommunicationScope.COURSE_GROUP)
                    & (CommunicationThread.course_id.in_(child_course_ids))
                )
            stmt = stmt.where(or_(*conditions))
        elif current_user.role not in (UserRole.SUPERADMIN, UserRole.ADMIN):
            raise AuthorizationError(
                message="Tu rol no tiene acceso a comunicaciones con familias."
            )

        if course_id is not None:
            stmt = stmt.where(CommunicationThread.course_id == course_id)
        if student_id is not None:
            stmt = stmt.where(CommunicationThread.student_id == student_id)
        if scope is not None:
            stmt = stmt.where(CommunicationThread.scope == scope)

        threads = list((await db.execute(stmt)).scalars().unique().all())
        return [
            await cls._serialize_summary(db, thread=t, current_user=current_user)
            for t in threads
        ]

    @classmethod
    async def get_thread_detail(
        cls,
        db: AsyncSession,
        *,
        thread_id: uuid.UUID,
        current_user: User,
    ) -> CommunicationThreadDetailSchema:
        """Load thread detail, enforce privacy filtering, and record read receipt."""
        thread = await cls._load_thread(db, thread_id)
        if thread is None:
            raise NotFoundError(
                message="Conversación no encontrada.",
                details={"thread_id": str(thread_id)},
            )
        await cls._assert_thread_access(db, thread=thread, current_user=current_user)

        now = datetime.now(UTC)
        await cls._upsert_read_receipt(
            db, thread_id=thread.id, user_id=current_user.id, when=now
        )
        await db.commit()

        reloaded = await cls._load_thread(db, thread.id)
        assert reloaded is not None
        summary = await cls._serialize_summary(
            db, thread=reloaded, current_user=current_user
        )
        visible = _visible_messages_for_user(reloaded, current_user)
        return CommunicationThreadDetailSchema(
            **summary.model_dump(),
            messages=[_serialize_message(m) for m in visible],
        )

    @classmethod
    async def add_message(
        cls,
        db: AsyncSession,
        *,
        thread_id: uuid.UUID,
        payload: MessageCreateRequest,
        current_user: User,
    ) -> CommunicationThreadDetailSchema:
        """Post a bidirectional reply in a thread with automatic family privacy on group replies."""
        thread = await cls._load_thread(db, thread_id)
        if thread is None:
            raise NotFoundError(
                message="Conversación no encontrada.",
                details={"thread_id": str(thread_id)},
            )
        await cls._assert_thread_access(db, thread=thread, current_user=current_user)

        visible_to_parent_id: uuid.UUID | None = None
        if thread.scope == CommunicationScope.COURSE_GROUP:
            if current_user.role == UserRole.PARENT:
                # Privacy guard: parent replies to group announcements are private to teacher + this parent
                visible_to_parent_id = current_user.id
            else:
                # Teacher/Admin can optionally reply privately to a specific parent
                visible_to_parent_id = payload.visible_to_parent_id

        now = datetime.now(UTC)
        msg = CommunicationMessage(
            thread_id=thread.id,
            sender_id=current_user.id,
            body=payload.body,
            visible_to_parent_id=visible_to_parent_id,
            send_email_copy=payload.send_email_copy,
        )
        db.add(msg)
        thread.last_message_at = now
        await cls._upsert_read_receipt(
            db, thread_id=thread.id, user_id=current_user.id, when=now
        )
        await db.commit()

        reloaded = await cls._load_thread(db, thread.id)
        assert reloaded is not None
        email_delivery: CommunicationEmailDeliverySchema | None = None
        if payload.send_email_copy:
            email_delivery = await cls._dispatch_email_copy(
                db,
                thread=reloaded,
                message_body=payload.body,
                sender=current_user,
                visible_to_parent_id=visible_to_parent_id,
            )
        summary = await cls._serialize_summary(
            db, thread=reloaded, current_user=current_user
        )
        visible = _visible_messages_for_user(reloaded, current_user)
        return CommunicationThreadDetailSchema(
            **summary.model_dump(),
            messages=[_serialize_message(m) for m in visible],
            email_delivery=email_delivery,
        )

    @classmethod
    async def get_unread_count(
        cls,
        db: AsyncSession,
        *,
        current_user: User,
    ) -> UnreadCountResponse:
        """Return number of unread accessible threads for badge display."""
        threads = await cls.list_threads(db, current_user=current_user)
        unread = sum(1 for t in threads if t.unread)
        return UnreadCountResponse(unread_threads=unread)
