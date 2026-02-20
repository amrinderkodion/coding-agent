# agent.py
import os
import json
from sqlalchemy.orm import Session
from database import SessionLocal, Project, CodeFile, init_db
from llm_interface import LLMManager

# Threshold: If file is larger than this chars, we initially only load the summary
CONTEXT_THRESHOLD = 5000 

class Orchestrator:
    def __init__(self, project_name, root_path):
        self.db: Session = SessionLocal()
        self.project_name = project_name
        self.root_path = root_path
        self._ensure_project()
        from llm_interface import LLMManager
        self.llm = LLMManager()

    def _ensure_project(self):
        """Register project in DB if not exists."""
        proj = self.db.query(Project).filter_by(name=self.project_name).first()
        if not proj:
            proj = Project(name=self.project_name, root_path=self.root_path)
            self.db.add(proj)
            self.db.commit()
        self.project_id = proj.id

    def get_project_context(self):
        """
        Gathers all file paths and their summaries from the database 
        to give the LLM a 'map' of the project.
        """
        from database import CodeFile # Import here to avoid circular imports if necessary
        
        all_files = self.db.query(CodeFile).filter_by(project_id=self.project_id).all()
        
        context_parts = []
        for f in all_files:
            context_parts.append(f"File: {f.file_path}\nSummary: {f.summary}")
            
        return "\n\n".join(context_parts)

    def sync_files(self):
        """Scans disk for ALL file types (except ignored ones)."""
        # List of folders/extensions to ignore to avoid bloating the DB
        ignored = {'.git', 'node_modules', '__pycache__', 'venv', 'dist', 'build'}
        for root, dirs, files in os.walk(self.root_path):
            dirs[:] = [d for d in dirs if d not in ignored]
            for file in files:
                if file.endswith(('.png', '.jpg', '.pyc', '.exe', '.zip')): continue
                rel_path = os.path.relpath(os.path.join(root, file), self.root_path)
                try:
                    with open(os.path.join(root, file), 'r', encoding='utf-8') as f:
                        content = f.read()
                except: continue
                
                db_file = self.db.query(CodeFile).filter_by(project_id=self.project_id, file_path=rel_path).first()
                if not db_file or db_file.content != content:
                    summary = self.llm.generate_summary(content)
                    if not db_file:
                        db_file = CodeFile(project_id=self.project_id, file_path=rel_path)
                        self.db.add(db_file)
                    db_file.content, db_file.summary = content, summary
                    self.db.commit()

    def _apply_changes_to_disk(self, solution_data):
        files = solution_data.get("files", [])
        for f_obj in files:
            full_path = os.path.join(self.root_path, f_obj['filename'].lstrip("/\\"))
            os.makedirs(os.path.dirname(full_path), exist_ok=True)
            with open(full_path, "w", encoding="utf-8") as f:
                f.write(f_obj['content'])