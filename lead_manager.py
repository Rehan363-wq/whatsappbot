from sqlalchemy import create_engine, Column, String, Integer, DateTime, Text, Boolean
from sqlalchemy.orm import declarative_base, sessionmaker
from datetime import datetime
import config

Base = declarative_base()
engine = create_engine(config.DATABASE_URL)
Session = sessionmaker(bind=engine)


class Contact(Base):
    __tablename__ = "contacts"
    id           = Column(Integer, primary_key=True)
    phone        = Column(String, unique=True, index=True)
    name         = Column(String)
    status       = Column(String, default="pending")
    message_sent = Column(Boolean, default=False)
    sent_at      = Column(DateTime, nullable=True)
    created_at   = Column(DateTime, default=datetime.now)


class Conversation(Base):
    __tablename__ = "conversations"
    id        = Column(Integer, primary_key=True)
    phone     = Column(String, index=True)
    role      = Column(String)
    message   = Column(Text)
    timestamp = Column(DateTime, default=datetime.now)


class Lead(Base):
    __tablename__ = "leads"
    id           = Column(Integer, primary_key=True)
    phone        = Column(String)
    name         = Column(String)
    email        = Column(String, nullable=True)
    interest     = Column(Text)
    qualified_at = Column(DateTime, default=datetime.now)
    status       = Column(String, default="new")


Base.metadata.create_all(engine)


def save_lead(phone, name, email=None, interest=None):
    s = Session()
    try:
        lead = Lead(phone=phone, name=name, email=email, interest=interest)
        s.add(lead)
        c = s.query(Contact).filter_by(phone=phone).first()
        if c:
            c.status = "qualified"
        s.commit()
    finally:
        s.close()


def save_message(phone, role, message):
    s = Session()
    try:
        s.add(Conversation(phone=phone, role=role, message=message))
        s.commit()
    finally:
        s.close()


def get_conversation_history(phone, limit=10):
    s = Session()
    try:
        msgs = s.query(Conversation).filter_by(phone=phone)\
            .order_by(Conversation.timestamp.desc()).limit(limit).all()
        return [{"role": m.role, "content": m.message} for m in reversed(msgs)]
    finally:
        s.close()


def mark_opted_out(phone):
    s = Session()
    try:
        c = s.query(Contact).filter_by(phone=phone).first()
        if c:
            c.status = "opted_out"
            s.commit()
    finally:
        s.close()


def get_stats():
    s = Session()
    try:
        return {
            "total":     s.query(Contact).count(),
            "sent":      s.query(Contact).filter_by(message_sent=True).count(),
            "replied":   s.query(Contact).filter(Contact.status.in_(["replied","qualified"])).count(),
            "qualified": s.query(Contact).filter_by(status="qualified").count(),
            "opted_out": s.query(Contact).filter_by(status="opted_out").count(),
        }
    finally:
        s.close()


def show_leads():
    s = Session()
    leads = s.query(Lead).order_by(Lead.qualified_at.desc()).all()
    s.close()
    print(f"\n{'='*60}")
    print(f"🏆 QUALIFIED LEADS ({len(leads)} total)")
    print(f"{'='*60}")
    for l in leads:
        print(f"  📍 {l.name} | {l.phone} | {str(l.qualified_at)[:16]}")
        print(f"     Interest: {(l.interest or '')[:80]}")
    print(f"{'='*60}\n")
