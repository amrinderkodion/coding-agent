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


class Workflow(Base):
    __tablename__ = "workflows"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"))
    prompt = Column(Text, nullable=False) # The original user request
    status = Column(String, default="pending") # pending, running, paused, failed, completed
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships (Optional but helpful)
    steps = relationship("WorkflowStep", back_populates="workflow", cascade="all, delete-orphan")

class WorkflowStep(Base):
    __tablename__ = "workflow_steps"

    id = Column(Integer, primary_key=True, index=True)
    workflow_id = Column(Integer, ForeignKey("workflows.id", ondelete="CASCADE"))
    step_order = Column(Integer, nullable=False) # 1, 2, 3...
    action_type = Column(String, nullable=False) # 'terminal', 'edit', 'chat'
    target = Column(Text, nullable=True) # The command to run OR the file to edit
    description = Column(String, nullable=True) # What this step is trying to achieve
    status = Column(String, default="pending") # pending, running, completed, failed
    error_log = Column(Text, nullable=True) # Stores the error if the step fails
    output = Column(Text, nullable=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    workflow = relationship("Workflow", back_populates="steps")
    
# Setup DB connection (Replace with your Postgres Creds)
DATABASE_URL = "postgresql://postgres:mysecretpassword@localhost/codegpt_db"
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def init_db():
    Base.metadata.create_all(engine)