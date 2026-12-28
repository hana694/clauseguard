"""SQL storage: analyses -> flagged clauses -> predicted labels, plus user feedback.

Uses DATABASE_URL (for example hosted PostgreSQL) when it is set, otherwise a local SQLite file.
Only flagged sentences are stored, never the whole document.
"""
import os
from datetime import datetime, timezone

from sqlalchemy import Float, ForeignKey, String, Text, UniqueConstraint, create_engine, func, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Analysis(Base):
    __tablename__ = "analyses"
    id: Mapped[int] = mapped_column(primary_key=True)
    workspace: Mapped[str] = mapped_column(String(32), index=True)
    service: Mapped[str] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    n_sentences: Mapped[int]
    clauses: Mapped[list["Clause"]] = relationship(back_populates="analysis", cascade="all, delete-orphan", order_by="Clause.position")


class Clause(Base):
    __tablename__ = "clauses"
    id: Mapped[int] = mapped_column(primary_key=True)
    analysis_id: Mapped[int] = mapped_column(ForeignKey("analyses.id"), index=True)
    position: Mapped[int]
    text: Mapped[str] = mapped_column(Text)
    analysis: Mapped[Analysis] = relationship(back_populates="clauses")
    predictions: Mapped[list["Prediction"]] = relationship(cascade="all, delete-orphan")


class Prediction(Base):
    __tablename__ = "predictions"
    __table_args__ = (UniqueConstraint("clause_id", "label"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    clause_id: Mapped[int] = mapped_column(ForeignKey("clauses.id"), index=True)
    label: Mapped[str] = mapped_column(String(60), index=True)
    probability: Mapped[float] = mapped_column(Float)
    feedback: Mapped[str | None] = mapped_column(String(10), default=None)  # "correct" or "wrong"


def make_engine(url: str | None = None):
    url = url or os.environ.get("DATABASE_URL") or "sqlite:///clauseguard.db"
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    engine = create_engine(url, pool_pre_ping=True)
    Base.metadata.create_all(engine)
    return engine


def save(engine, workspace, service, n_sentences, found) -> int:
    with Session(engine) as s:
        a = Analysis(workspace=workspace, service=service[:120], n_sentences=n_sentences)
        a.clauses = [Clause(position=f["position"], text=f["text"], predictions=[Prediction(label=l, probability=p) for l, p in f["labels"]]) for f in found]
        s.add(a)
        s.commit()
        return a.id


def history(engine, workspace) -> list[dict]:
    q = (select(Analysis.id, Analysis.service, Analysis.created_at, Analysis.n_sentences, func.count(Clause.id))
         .outerjoin(Clause).where(Analysis.workspace == workspace).group_by(Analysis.id, Analysis.service, Analysis.created_at, Analysis.n_sentences).order_by(Analysis.id.desc()))
    with Session(engine) as s:
        return [dict(id=i, service=n, created_at=t, sentences=k, flagged=c) for i, n, t, k, c in s.execute(q)]


def load(engine, workspace, analysis_id) -> list[dict]:
    with Session(engine) as s:
        a = s.get(Analysis, analysis_id)
        if a is None or a.workspace != workspace:
            return []
        return [dict(position=c.position, text=c.text, predictions=[dict(id=p.id, label=p.label, probability=p.probability, feedback=p.feedback)
                for p in sorted(c.predictions, key=lambda p: -p.probability)]) for c in a.clauses]


def label_counts(engine, workspace, analysis_id) -> dict[str, int]:
    q = (select(Prediction.label, func.count()).join(Clause, Clause.id == Prediction.clause_id).join(Analysis, Analysis.id == Clause.analysis_id)
         .where(Analysis.id == analysis_id, Analysis.workspace == workspace).group_by(Prediction.label))
    with Session(engine) as s:
        return dict(s.execute(q).all())


def set_feedback(engine, workspace, prediction_id, value) -> bool:
    with Session(engine) as s:
        p = s.scalar(select(Prediction).join(Clause, Clause.id == Prediction.clause_id).join(Analysis, Analysis.id == Clause.analysis_id)
                     .where(Prediction.id == prediction_id, Analysis.workspace == workspace))
        if p is None:
            return False
        p.feedback = value
        s.commit()
        return True


def delete(engine, workspace, analysis_id) -> None:
    with Session(engine) as s:
        a = s.get(Analysis, analysis_id)
        if a and a.workspace == workspace:
            s.delete(a)
            s.commit()
