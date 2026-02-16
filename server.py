# server.py
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from agent import Orchestrator
from database import CodeFile, Project
import json
from starlette.concurrency import run_in_threadpool # <--- CRITICAL for sync tasks

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize Orchestrator globally
agent = Orchestrator(project_name="MyProject", root_path="./my_project")

@app.websocket("/ws/agent")
async def websocket_endpoint(websocket: WebSocket):
    # STEP 1: Accept the handshake IMMEDIATELY
    await websocket.accept()
    print("✅ WebSocket Handshake Complete")

    try:
        while True:
            # Receive data from UI
            data = await websocket.receive_text()
            request = json.loads(data)
            user_prompt = request.get("prompt")

            # STEP 2: Use run_in_threadpool for synchronous agent methods
            await websocket.send_json({"type": "status", "message": "🔄 Syncing files..."})
            await run_in_threadpool(agent.sync_files)
            
            await websocket.send_json({"type": "status", "message": "🧠 Architect is planning..."})
            
            # Offload the database query
            all_files = await run_in_threadpool(
                lambda: agent.db.query(CodeFile).filter_by(project_id=agent.project_id).all()
            )
            
            global_summary = "\n".join([f"File: {f.file_path}\nSummary: {f.summary}" for f in all_files])
            
            # Step 3: LLM Planning
            plan_json = await run_in_threadpool(agent.llm.plan_task, user_prompt, global_summary)
            target_files = json.loads(plan_json)

            await websocket.send_json({
                "type": "plan_approval",
                "files": target_files,
                "message": "I need to modify these files. Proceed?",
                # We should ideally send the old/new code here for the Diff Viewer
                "oldCode": "Loading existing code...", 
                "newCode": "Generating suggestion..."
            })

            # 4. Wait specifically for the user's "Apply" or "Reject" click
            # This is where it was getting stuck because the loop wasn't handled right
            try:
                approval_data = await websocket.receive_text()
                approval_json = json.loads(approval_data)
                
                if approval_json.get("approved"):
                    await websocket.send_json({"type": "status", "message": "✍️  Writing code..."})
                    
                    # Hydrate context and generate code
                    full_context = ""
                    for f in all_files:
                        if f.file_path in target_files:
                            full_context += f"--- START {f.file_path} ---\n{f.content}\n--- END {f.file_path} ---\n"
                        else:
                            full_context += f"File {f.file_path}: {f.summary}\n"
                    
                    # Use run_in_threadpool for the heavy LLM coding task
                    solution = await run_in_threadpool(agent.llm.generate_code, user_prompt, full_context)
                    print(data)
                    # Apply to disk
                    await run_in_threadpool(agent._apply_changes_to_disk, solution)
                    
                    await websocket.send_json({"type": "success", "message": "✅ Changes applied successfully!"})
                else:
                    await websocket.send_json({"type": "status", "message": "❌ Plan rejected by user."})

            except Exception as e:
                await websocket.send_json({"type": "error", "message": f"Execution failed: {str(e)}"})

    except WebSocketDisconnect:
        print("❌ Client disconnected")
    except Exception as e:
        print(f"🔥 Server Error: {e}")
        await websocket.send_json({"type": "error", "message": str(e)})