# context_manager.py
from database import CodeFile

class ContextManager:
    def __init__(self, db_session, project_id):
        self.db = db_session
        self.project_id = project_id

    def get_full_map(self):
        """Returns a high-level map of all files and summaries."""
        files = self.db.query(CodeFile).filter_by(project_id=self.project_id).all()
        return "\n".join([f"File: {f.file_path}\nSummary: {f.summary}" for f in files])

    def get_specific_file_contents(self, filenames):
        """Fetches full source code for specific files the AI wants to edit."""
        files = self.db.query(CodeFile).filter(
            CodeFile.project_id == self.project_id,
            CodeFile.file_path.in_(filenames)
        ).all()
        
        ctx = ""
        for f in files:
            ctx += f"--- START {f.file_path} ---\n{f.content}\n--- END ---\n"
        return ctx