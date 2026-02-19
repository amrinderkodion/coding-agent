# database.py
from sqlalchemy import create_engine, Column, Integer, String, Text, ForeignKey, DateTime
from sqlalchemy.orm import declarative_base, relationship, sessionmaker
from datetime import datetime

Base = declarative_base()

class Project(Base):
    __tablename__ = 'projects'
    id = Column(Integer, primary_key=True)
    name = Column(String, unique=True)
    root_path = Column(String)
    files = relationship("CodeFile", back_populates="project", cascade="all, delete-orphan")

class CodeFile(Base):
    __tablename__ = 'code_files'
    id = Column(Integer, primary_key=True)
    project_id = Column(Integer, ForeignKey('projects.id', ondelete='CASCADE'))
    file_path = Column(String)  # Relative path
    content = Column(Text)      # Full code
    summary = Column(Text)      # AI generated summary
    last_updated = Column(DateTime, default=datetime.utcnow)
    
    project = relationship("Project", back_populates="files")

# Setup DB connection (Replace with your Postgres Creds)
DATABASE_URL = "postgresql://postgres:mysecretpassword@localhost/codegpt_db"
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(bind=engine)

def init_db():
    Base.metadata.create_all(engine)