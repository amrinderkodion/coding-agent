# main.py
from agent import Orchestrator, init_db

if __name__ == "__main__":
    # 1. Initialize Database
    init_db()
    
    # 2. Point to a real folder on your machine
    agent = Orchestrator(project_name="MyWebApp", root_path="./my_web_app")
    
    # 3. Scan files, generate missing summaries using Flash
    agent.sync_files()
    
    # 4. Run a task
    agent.execute_task("Add a new endpoint to users.py that exports data to CSV")