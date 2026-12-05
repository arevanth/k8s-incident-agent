"""Where Tasks are stored: a `tasks` table in this agent's own MySQL database.

TaskRow is the table (like a JPA @Entity); TaskRepository reads and writes it and hands out the
A2A Task model, so the rest of the server never deals with database rows.
"""
import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, Engine, String, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from specialists.models.task import Artifact, Message, Part, Task, TaskState, TaskStatus


class Base(DeclarativeBase):
    pass


class TaskRow(Base):
    __tablename__ = "tasks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    context_id: Mapped[str] = mapped_column(String(36), index=True)
    state: Mapped[str] = mapped_column(String(32))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    history: Mapped[list] = mapped_column(JSON)     # the messages, as A2A JSON
    artifacts: Mapped[list] = mapped_column(JSON)   # the outputs, as A2A JSON


def now() -> datetime:
    return datetime.now(timezone.utc)


def to_task(row: TaskRow) -> Task:
    return Task(
        id=row.id,
        context_id=row.context_id,
        status=TaskStatus(state=TaskState(row.state), timestamp=row.updated_at.isoformat()),
        history=[Message.model_validate(m) for m in row.history],
        artifacts=[Artifact.model_validate(a) for a in row.artifacts],
    )


class TaskRepository:
    def __init__(self, engine: Engine):
        self.engine = engine
        Base.metadata.create_all(engine)  # create the tasks table if it doesn't exist yet

    def create(self, message: Message) -> Task:
        row = TaskRow(id=str(uuid.uuid4()), context_id=message.context_id or str(uuid.uuid4()),
                      state=TaskState.SUBMITTED.value, updated_at=now(),
                      history=[message.to_json()], artifacts=[])
        with Session(self.engine) as session, session.begin():
            session.add(row)
            session.flush()
            return to_task(row)

    def get(self, task_id: str) -> Task | None:
        with Session(self.engine) as session:
            row = session.get(TaskRow, task_id)
            return to_task(row) if row else None

    def set_state(self, task_id: str, state: TaskState) -> None:
        with Session(self.engine) as session, session.begin():
            row = session.get(TaskRow, task_id)
            row.state, row.updated_at = state.value, now()

    def add_artifact(self, task_id: str, name: str, text: str) -> None:
        artifact = Artifact(artifact_id=str(uuid.uuid4()), name=name, parts=[Part(text=text)])
        with Session(self.engine) as session, session.begin():
            row = session.get(TaskRow, task_id)
            row.artifacts = row.artifacts + [artifact.to_json()]  # a new list, so SQLAlchemy sees the change
            row.updated_at = now()

    def fail_unfinished(self, reason: str) -> int:
        """Mark every task still submitted or working as failed. Call it on startup: those tasks were running
        when the server stopped, and nothing will ever finish them. Returns how many were marked."""
        unfinished = [TaskState.SUBMITTED.value, TaskState.WORKING.value]
        with Session(self.engine) as session, session.begin():
            rows = session.scalars(select(TaskRow).where(TaskRow.state.in_(unfinished))).all()
            for row in rows:
                artifact = Artifact(artifact_id=str(uuid.uuid4()), name="error", parts=[Part(text=reason)])
                row.artifacts = row.artifacts + [artifact.to_json()]
                row.state, row.updated_at = TaskState.FAILED.value, now()
            return len(rows)
