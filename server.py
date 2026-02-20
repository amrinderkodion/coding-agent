# server.py
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from agent import Orchestrator
from database import init_db, CodeFile, Project, SessionLocal, Workflow, WorkflowStep
import json
from starlette.concurrency import run_in_threadpool # <--- CRITICAL for sync tasks
import platform
import subprocess

init_db()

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
                agent.project_db_id = msg.get("project_id")
                chat_history = []
                await websocket.send_json({"type": "status", "message": f"📁 Active: {msg['name']}"})
            
            elif msg["type"] == "delete_project":
                db = SessionLocal()
                try:
                    db.query(CodeFile).filter_by(project_id=msg["id"]).delete()
                    db.query(Project).filter_by(id=msg["id"]).delete()
                    db.commit()
                except Exception as e:
                    db.rollback()
                    print(f"Delete failed: {e}")
                finally:
                    db.close()
                await broadcast_projects(websocket)
            
            if msg["type"] == "change_model":
                if agent:
                    agent.llm.provider = msg["provider"]
                    await websocket.send_json({"type": "status", "message": f"🤖 Model Switched to: {msg['provider'].upper()}"})
            
            elif msg["type"] == "command":
                if agent is None:
                    await websocket.send_json({
                        "type": "error", 
                        "message": "No project selected. Please click a project in the sidebar first."
                    })
                    continue
                
                db = SessionLocal()
                
                # 1. Create Workflow Record
                # Note: agent.active_project_id assumes you store the DB id when switching projects
                workflow = Workflow(project_id=agent.project_db_id, prompt=msg["prompt"], status="running") # Hardcoded project_id=1 for now if needed
                db.add(workflow)
                db.commit()
                db.refresh(workflow)

                await websocket.send_json({"type": "status", "message": "🧠 Planning workflow..."})
                
                # 2. Get Plan from LLM
                ctx = agent.get_project_context()
                images = msg.get("images", [])
                plan_raw = await run_in_threadpool(
                    agent.llm.plan_task, msg["prompt"], ctx, chat_history, images=images
                )
                
                try:
                    # Parse the JSON response we enforced in Step 2
                    plan_json = json.loads(plan_raw)
                    steps = plan_json.get("steps", [])
                    
                    for s in steps:
                        db_step = WorkflowStep(
                            workflow_id=workflow.id,
                            step_order=s["order"],
                            action_type=s["action_type"],
                            target=s["target"],
                            description=s["description"]
                        )
                        db.add(db_step)
                    db.commit()

                    # Start executing the engine!
                    await execute_workflow(workflow.id, websocket, agent)

                except Exception as e:
                    workflow.status = "failed"
                    db.commit()
                    await websocket.send_json({"type": "error", "message": f"Failed to parse plan: {e}"})
                finally:
                    db.close()

            elif msg["type"] == "terminal_approval":
                if agent is None:
                    await websocket.send_json({
                        "type": "error", 
                        "message": "No project selected. Please click a project in the sidebar first."
                    })
                    continue
                
                step_id = msg.get("step_id") # Get the step ID from the frontend
                db = SessionLocal()
                step = db.query(WorkflowStep).filter(WorkflowStep.id == step_id).first()
                workflow = db.query(Workflow).filter(Workflow.id == step.workflow_id).first()

                if msg.get("approved"):
                    cmd = msg["command"]
                    try:
                        use_shell = True if platform.system() == "Windows" else False
                        result = subprocess.run(
                            cmd, 
                            cwd=agent.root_path, 
                            shell=True, 
                            capture_output=True, 
                            text=True,
                            timeout=30
                        )
                        output = result.stdout if result.returncode == 0 else result.stderr
                        status = "success" if result.returncode == 0 else "error"
                        await websocket.send_json({
                            "type": "terminal_result",
                            "output": output,
                            "status": status
                        })

                        if status == "success":
                            step.status = "completed"
                            db.commit()
                            # It worked! Resume the engine for the next step
                            await execute_workflow(workflow.id, websocket, agent)
                        else:
                            step.status = "failed"
                            step.error_log = output
                            workflow.status = "failed"
                            db.commit()
                    except Exception as e:
                        step.status = "failed"
                        workflow.status = "failed"
                        db.commit()
                        await websocket.send_json({"type": "error", "message": f"Terminal Error: {str(e)}"})
                else:
                    # User clicked Deny
                    step.status = "failed"
                    workflow.status = "paused" # Not failed, just paused by user
                    db.commit()
                    await websocket.send_json({"type": "status", "message": "🚫 Workflow paused because terminal action was denied."})
                
                db.close()

            elif msg["type"] == "stop_workflow":
                db = SessionLocal()
                workflow = db.query(Workflow).filter(Workflow.id == msg["workflow_id"]).first()
                if workflow:
                    workflow.status = "paused" # Effectively stops the execution engine
                    db.commit()
                db.close()
                await websocket.send_json({"type": "status", "message": "⏸️ Workflow stopped and saved."})

            elif msg["type"] == "retry_workflow":
                db = SessionLocal()
                workflow = db.query(Workflow).filter(Workflow.id == msg["workflow_id"]).first()
                if workflow:
                    # Find the first failed step and reset it to pending
                    failed_step = db.query(WorkflowStep).filter(
                        WorkflowStep.workflow_id == workflow.id, 
                        WorkflowStep.status == "failed"
                    ).first()
                    
                    if failed_step:
                        failed_step.status = "pending"
                        workflow.status = "running"
                        db.commit()
                        await websocket.send_json({"type": "status", "message": "🔄 Retrying failed step..."})
                        # Re-kick the engine
                        await execute_workflow(workflow.id, websocket, agent)
                db.close()

            # --- NEW: RESUME / FETCH ACTIVE WORKFLOW ---
            elif msg["type"] == "get_active_workflow":
                db = SessionLocal()
                # Find the most recent unfinished workflow for this project
                wf = db.query(Workflow).filter(
                    Workflow.project_id == msg["project_id"],
                    Workflow.status != "completed"
                ).order_by(Workflow.created_at.desc()).first()

                if wf:
                    steps = [{"id": s.id, "order": s.step_order, "status": s.status, "description": s.description, "action_type": s.action_type} for s in wf.steps]
                    await websocket.send_json({
                        "type": "workflow_update",
                        "workflow": {"id": wf.id, "status": wf.status, "steps": steps}
                    })
                db.close()

    except Exception as e:
        await websocket.send_json({"type": "error", "message": str(e)})
    except Exception as e:
        # Only try to send an error if the websocket is still open
        print(f"🔥 Server Error: {e}")
        try:
            await websocket.send_json({"type": "error", "message": str(e)})
        except:
            pass # Socket is already closed


async def execute_workflow(workflow_id: int, websocket: WebSocket, agent):
    db = SessionLocal()
    workflow = db.query(Workflow).filter(Workflow.id == workflow_id).first()

    if not workflow or workflow.status != "running":
        db.close()
        return

    # Find the next pending step
    next_step = db.query(WorkflowStep).filter(
        WorkflowStep.workflow_id == workflow_id,
        WorkflowStep.status == "pending"
    ).order_by(WorkflowStep.step_order.asc()).first()

    if not next_step:
        # No more steps! We are done.
        workflow.status = "completed"
        db.commit()
        steps_data = [{"id": s.id, "status": s.status, "description": s.description, "action_type": s.action_type} for s in workflow.steps]
        await websocket.send_json({
            "type": "workflow_update",
            "workflow": {"id": workflow.id, "status": workflow.status, "steps": steps_data}
        })
        await websocket.send_json({"type": "status", "message": "✅ Workflow completed successfully!"})
        db.close()
        return

    # ---------------------------------------------
    # EXECUTE THE STEP
    # ---------------------------------------------
    next_step.status = "running"
    db.commit()
    steps_data = [{"id": s.id, "status": s.status, "description": s.description, "action_type": s.action_type} for s in workflow.steps]
    await websocket.send_json({
        "type": "workflow_update",
        "workflow": {"id": workflow.id, "status": workflow.status, "steps": steps_data}
    })
    await websocket.send_json({"type": "status", "message": f"⚙️ Executing Step {next_step.step_order}: {next_step.description}"})

    try:
        if next_step.action_type == "terminal":
            # For terminal, we STOP the engine and ask for human approval.
            # The workflow remains "running", but this function exits.
            # It will be restarted by the 'terminal_approval' websocket message.
            os_type = platform.system()
            await websocket.send_json({
                "type": "terminal_approval", 
                "command": next_step.target, 
                "description": next_step.description,
                "os": os_type,
                "step_id": next_step.id # Track which step this is for
            })
            db.close()
            return 

        elif next_step.action_type == "edit":
            # For code edits, do it automatically
            ctx = agent.get_project_context()
            file_updates_raw = await run_in_threadpool(
                agent.llm.generate_code, 
                next_step.description, # Use the step description as the task
                ctx
            )

            print(file_updates_raw)
            
            # 3. FIX: Parse and apply the changes to disk
            try:
                updates = json.loads(file_updates_raw)
                # This uses your existing agent method to write to file
                await run_in_threadpool(agent._apply_changes_to_disk, updates)
                
                next_step.status = "completed"
                db.commit()
            except Exception as e:
                raise Exception(f"Failed to apply code edits: {str(e)}")
            
            # 4. Refresh UI and move to next step
            steps_data = [{"id": s.id, "status": s.status, "description": s.description, "action_type": s.action_type} for s in workflow.steps]
            await websocket.send_json({
                "type": "workflow_update",
                "workflow": {"id": workflow.id, "status": workflow.status, "steps": steps_data}
            })
            await execute_workflow(workflow_id, websocket, agent)
        
        elif next_step.action_type == "chat":
            # This is used for providing info or reporting errors directly in the chat
            await websocket.send_json({
                "type": "chat_response", 
                "message": next_step.description
            })
            
            next_step.status = "completed"
            db.commit()
            
            # Continue to next step
            await execute_workflow(workflow_id, websocket, agent)

    except Exception as e:
        next_step.status = "failed"
        next_step.error_log = str(e)
        workflow.status = "failed" # Halt the whole workflow
        db.commit()
        steps_data = [{"id": s.id, "status": s.status, "description": s.description, "action_type": s.action_type} for s in workflow.steps]
        await websocket.send_json({
            "type": "workflow_update",
            "workflow": {"id": workflow.id, "status": workflow.status, "steps": steps_data}
        })
        await websocket.send_json({"type": "error", "message": f"Step {next_step.step_order} failed: {str(e)}"})
    
    finally:
        db.close()