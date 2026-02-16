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
        self.llm = LLMManager()
        self.project_name = project_name
        self.root_path = root_path
        self._ensure_project()

    def _ensure_project(self):
        """Register project in DB if not exists."""
        proj = self.db.query(Project).filter_by(name=self.project_name).first()
        if not proj:
            proj = Project(name=self.project_name, root_path=self.root_path)
            self.db.add(proj)
            self.db.commit()
        self.project_id = proj.id

    def sync_files(self):
        """
        Scans disk. If file changed, update DB and re-summarize using Flash.
        """
        print("🔄 Syncing files and updating summaries...")
        for root, _, files in os.walk(self.root_path):
            for file in files:
                if not file.endswith('.py'): continue # Filter for Python for now
                
                full_path = os.path.join(root, file)
                rel_path = os.path.relpath(full_path, self.root_path)
                
                with open(full_path, 'r', encoding='utf-8') as f:
                    content = f.read()

                db_file = self.db.query(CodeFile).filter_by(project_id=self.project_id, file_path=rel_path).first()
                
                # If new or changed, update DB and Generate Summary
                if not db_file or db_file.content != content:
                    print(f"   ⚡ Summarizing {rel_path} with Gemini Flash...")
                    summary = self.llm.generate_summary(content)
                    
                    if not db_file:
                        db_file = CodeFile(project_id=self.project_id, file_path=rel_path)
                    
                    db_file.content = content
                    db_file.summary = summary
                    db_file.last_updated = datetime.utcnow()
                    self.db.add(db_file)
        self.db.commit()

    def execute_task(self, user_prompt, auto_apply=False):
        """
        1. Load all file Summaries.
        2. Ask Pro Model which files are relevant.
        3. Load FULL content of ONLY relevant files.
        4. Ask Pro Model to generate code.
        """
        print(f"🤖 Processing Task: {user_prompt}")
        
        # Step 1: Get Global Context (Summaries only)
        all_files = self.db.query(CodeFile).filter_by(project_id=self.project_id).all()
        global_summary = "\n".join([f"File: {f.file_path}\nSummary: {f.summary}" for f in all_files])

        # Step 2: Planning
        print("   🧠 Planning (Gemini Pro)...")
        plan_json = self.llm.plan_task(user_prompt, global_summary)
        target_files = json.loads(plan_json) # Expecting list of file paths
        
        print(f"   📂 Targeted Files: {target_files}")

        # Step 3: Hydrate Context
        full_context = ""
        for f in all_files:
            if f.file_path in target_files:
                full_context += f"--- START {f.file_path} ---\n{f.content}\n--- END {f.file_path} ---\n"
            else:
                # Keep summary for unrelated files so the model knows they exist
                full_context += f"File {f.file_path}: {f.summary}\n"

        # Step 4: Execution        
        print("   ✍️  Coding (Gemini Pro)...")
        solution = self.llm.generate_code(user_prompt, full_context)
        
        print("\n=== PROPOSED SOLUTION ===")
        print(solution)
        
        # THE FIX:
        if auto_apply:
            self._apply_changes_to_disk(solution)
        else:
            confirm = input("\nApply changes to your files? (y/n): ")
            if confirm.lower() == 'y':
                self._apply_changes_to_disk(solution) # <--- CALL THE NEW FUNCTION
            else:
                print("❌ Changes rejected. No files modified.")
    
    # agent.py (Add this inside the Orchestrator class)

    def _apply_changes_to_disk(self, ai_response):
        # ai_response might be a string or already parsed; let's be safe
        if isinstance(ai_response, str):
            data = json.loads(ai_response)
        else:
            data = ai_response
        
        # Handle both formats: a list of files or a dict of {path: content}
        files_to_write = data if isinstance(data, list) else data.get("files", [])

        for file_obj in files_to_write:
            # Get filename and content (handling different potential AI key names)
            file_path = file_obj.get("filename") or file_obj.get("file_path")
            content = file_obj.get("content") or file_obj.get("code")
            
            if not file_path or content is None:
                continue

            # CLEANUP: Remove leading slashes and ensure extension
            safe_path = file_path.lstrip("/\\")
            if not safe_path.endswith('.py'):
                safe_path += '.py'
                
            full_path = os.path.join(self.root_path, safe_path)
            
            # Ensure directory exists
            os.makedirs(os.path.dirname(full_path), exist_ok=True)
            
            # Ensure content is a string (prevents the 'must be str, not list' error)
            if not isinstance(content, str):
                content = json.dumps(content, indent=4)

            with open(full_path, "w", encoding="utf-8") as f:
                f.write(content)
            print(f"✅ Successfully wrote to: {full_path}")