# agent.py
import os
from sqlalchemy.orm import Session
from database import SessionLocal, Project, CodeFile, Workflow, WorkflowStep
from llm_interface import LLMManager
from context_manager import ContextManager

class Orchestrator:
    def __init__(self, project_name, root_path, db_id):
        self.db: Session = SessionLocal()
        self.project_id = db_id
        self.root_path = root_path
        self.llm = LLMManager()
        self.context = ContextManager(self.db, self.project_id)

    def create_workflow_plan(self, prompt_text, chat_history, images=[], attached_files=[], vision_analysis=""):
        # 1. Get Project Map
        project_map = self.context.get_full_map()
        
        # 2. Generate Plan with Vision
        plan_data = self.llm.generate_plan(
            prompt_text=prompt_text,
            context=project_map,
            history=chat_history,
            images=images, # <--- Pass to LLM Manager
            attached_files=attached_files,
            vision_analysis=vision_analysis
        )
        
        # 3. Save Workflow to DB
        workflow = Workflow(
            project_id=self.project_id,
            prompt=prompt_text, # Change 'goal' to 'prompt' here
            status="needs_approval"
        )
        self.db.add(workflow)
        self.db.commit()
        
        # 4. Save Steps
        for i, step in enumerate(plan_data.get("steps", [])):
            new_step = WorkflowStep(
                workflow_id=workflow.id,
                step_order=i + 1,
                description=step["description"],
                action_type=step["action_type"], # 'cmd', 'edit', or 'chat'
                target=step.get("target", ""),
                status="pending"
            )
            self.db.add(new_step)
        
        self.db.commit()
        return workflow.id

    def sync_files(self):
        """Scans disk and updates summaries using the new LLM interface."""
        ignored = {'.git', 'node_modules', '__pycache__', 'venv'}
        for root, dirs, files in os.walk(self.root_path):
            dirs[:] = [d for d in dirs if d not in ignored]
            for file in files:
                if file.endswith(('.png', '.jpg', '.pyc', '.exe')): continue
                
                rel_path = os.path.relpath(os.path.join(root, file), self.root_path)
                with open(os.path.join(root, file), 'r', encoding='utf-8', errors='ignore') as f:
                    content = f.read()
                
                db_file = self.db.query(CodeFile).filter_by(
                    project_id=self.project_id, 
                    file_path=rel_path
                ).first()
                
                if not db_file or db_file.content != content:
                    # Use the modular summary method
                    summary = self.llm.generate_summary(content)
                    if not db_file:
                        db_file = CodeFile(project_id=self.project_id, file_path=rel_path)
                        self.db.add(db_file)
                    db_file.content, db_file.summary = content, summary
                    self.db.commit()

    def get_project_context(self):
        """
        Gathers all file paths and their summaries from the database 
        to provide context for the LLM.
        """
        from database import SessionLocal, CodeFile
        db = SessionLocal()
        try:
            # Fetch all files associated with this project
            files = db.query(CodeFile).filter(CodeFile.project_id == self.project_id).all()
            
            if not files:
                return "No files found in the project context."

            context_parts = []
            for f in files:
                context_parts.append(f"File: {f.file_path}\nSummary: {f.summary}\n---")
            
            return "\n".join(context_parts)
        except Exception as e:
            print(f"❌ Error gathering context: {e}")
            return "Error gathering project context."
        finally:
            db.close()