# server.py
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from agent import Orchestrator
from database import CodeFile, Project, SessionLocal
import json
from starlette.concurrency import run_in_threadpool # <--- CRITICAL for sync tasks

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

async def broadcast_projects(ws: WebSocket):
    db = SessionLocal()
    projs = db.query(Project).all()
    await ws.send_json({
        "type": "project_list", 
        "projects": [{"name": p.name, "path": p.root_path, "id": p.id} for p in projs]
    })
    db.close()

@app.websocket("/ws/agent")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    global agent
    await broadcast_projects(websocket)

    chat_history = []

    try:
        while True:
            data = await websocket.receive_text()
            msg = json.loads(data)

            if msg["type"] == "switch_project":
                agent = Orchestrator(msg["name"], msg["path"])
                chat_history = []
                await websocket.send_json({"type": "status", "message": f"📁 Active: {msg['name']}"})
            
            elif msg["type"] == "delete_project":
                db = SessionLocal()
                db.query(Project).filter_by(id=msg["id"]).delete()
                db.commit()
                db.close()
                await broadcast_projects(websocket)
            
            if msg["type"] == "change_model":
                if agent:
                    agent.llm.provider = msg["provider"]
                    await websocket.send_json({"type": "status", "message": f"🤖 Model Switched to: {msg['provider'].upper()}"})
            
            elif msg["type"] == "command":
                if not agent:
                    await websocket.send_json({"type": "error", "message": "Please select a project first."})
                    continue

                chat_history.append({"role": "user", "content": msg["prompt"]})
                
                await websocket.send_json({"type": "status", "message": "🧠 Planning changes..."})
                await run_in_threadpool(agent.sync_files)
                
                all_f = agent.db.query(CodeFile).filter_by(project_id=agent.project_id).all()
                ctx = "\n".join([f"File: {f.file_path}\nSummary: {f.summary}" for f in all_f])
                
                plan_raw = await run_in_threadpool(agent.llm.plan_task, msg["prompt"], ctx, chat_history)
                targets = json.loads(plan_raw)

                if isinstance(targets, dict): targets = targets.get("files", [])
                clean_targets = [f["filename"] if isinstance(f, dict) else str(f) for f in targets]
                
                # Pre-generate code
                full_ctx = ""
                old_code = ""
                for f in all_f:
                    if f.file_path in clean_targets:
                        full_ctx += f"--- START {f.file_path} ---\n{f.content}\n--- END ---\n"
                        old_code = f.content
                    else:
                        full_ctx += f"File {f.file_path}: {f.summary}\n"
                
                sol_raw = await run_in_threadpool(agent.llm.generate_code, msg["prompt"], full_ctx, chat_history)
                solution_data = json.loads(sol_raw)

                await websocket.send_json({
                    "type": "plan_approval",
                    "files": clean_targets,
                    "oldCode": old_code,
                    "newCode": solution_data['files'][0]['content'] if solution_data['files'] else "",
                    "solution_data": solution_data 
                })

                try:
                    resp_raw = await websocket.receive_text()
                    resp = json.loads(resp_raw)
                    if resp.get("approved"):
                        await run_in_threadpool(agent._apply_changes_to_disk, solution_data)
                        
                        chat_history.append({"role": "assistant", "content": f"Executed changes on {clean_targets}"})
                        await websocket.send_json({"type": "success", "message": "✅ Changes applied!"})
                    else:
                        chat_history.append({"role": "assistant", "content": "User rejected the proposed changes."})
                except WebSocketDisconnect:
                    print("Client disconnected during approval phase.")
                    break # Exit the loop since connection is gone

    except Exception as e:
        await websocket.send_json({"type": "error", "message": str(e)})
    except Exception as e:
        # Only try to send an error if the websocket is still open
        print(f"🔥 Server Error: {e}")
        try:
            await websocket.send_json({"type": "error", "message": str(e)})
        except:
            pass # Socket is already closed