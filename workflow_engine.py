import platform
from starlette.concurrency import run_in_threadpool
from database import SessionLocal, Workflow, WorkflowStep
from tools.editor import apply_code_edits
import os
import json
from starlette.concurrency import run_in_threadpool

async def execute_workflow(workflow_id: int, websocket, agent, chat_history, images=[], vision_analysis=""):
    """
    Production-safe workflow executor:
    - No recursion
    - Single DB session
    - Loop-based execution
    - Clean lifecycle management
    """

    db = SessionLocal()

    try:
        workflow = db.query(Workflow).filter(Workflow.id == workflow_id).first()
        if not workflow or workflow.status != "running":
            return

        while True:
            # Always refresh to avoid stale relationship data
            db.refresh(workflow)

            # Send current workflow state
            await _send_workflow_update(db, workflow, websocket)

            # Fetch next pending step
            next_step = (
                db.query(WorkflowStep)
                .filter(
                    WorkflowStep.workflow_id == workflow_id,
                    WorkflowStep.status == "pending"
                )
                .order_by(WorkflowStep.step_order.asc())
                .first()
            )

            # No more steps → finish workflow
            if not next_step:
                await _finish_workflow(db, workflow, websocket, chat_history)
                break

            # Mark step as running
            next_step.status = "running"
            db.commit()
            db.refresh(next_step)

            await _send_workflow_update(db, workflow, websocket)

            await websocket.send_json({
                "type": "status",
                "message": f"⚙️ Executing Step {next_step.step_order}: {next_step.description}"
            })

            try:
                # ===============================
                # TERMINAL STEP
                # ===============================
                if next_step.action_type == "cmd":
                    os_type = platform.system()

                    await websocket.send_json({
                        "type": "terminal_approval",
                        "command": next_step.target,
                        "description": next_step.description,
                        "os": os_type,
                        "step_id": next_step.id
                    })

                    # Exit loop — wait for external approval trigger
                    break

                # ===============================
                # EDIT STEP
                # ===============================
                if next_step.action_type == "edit":
                    await websocket.send_json({"type": "status", "message": "🧠 Generating proposed changes..."})
                    
                    raw_edits = await run_in_threadpool(
                        agent.llm.generate_code,
                        next_step.description,
                        agent.get_project_context(),
                        chat_history,
                        images=images,
                        vision_analysis=vision_analysis
                    )

                    if isinstance(raw_edits, str):
                        try:
                            raw_edits = json.loads(raw_edits)
                        except:
                            raw_edits = []
                    
                    items_to_process = []
                    if isinstance(raw_edits, dict):
                        items_to_process = raw_edits.get("files", [])
                    elif isinstance(raw_edits, list):
                        items_to_process = raw_edits

                    # 3. STEP THREE: Clean and Normalize each item
                    final_edits = []
                    for item in items_to_process:
                        # This is where 'list object has no attribute get' usually happens 
                        # if 'item' isn't a dictionary. We skip if it's garbage.
                        if not isinstance(item, dict):
                            continue

                        normalized = {
                            "path": item.get("path") or item.get("filename") or "unknown_file.py",
                            "code": item.get("code") or item.get("content") or "",
                            "summary": item.get("summary") or "AI generated update."
                        }
                        
                        # Fetch original code for the Diff
                        full_path = os.path.join(agent.root_path, normalized["path"])
                        if os.path.exists(full_path) and os.path.isfile(full_path):
                            with open(full_path, 'r') as f:
                                normalized['original_code'] = f.read()
                        else:
                            normalized['original_code'] = ""

                        final_edits.append(normalized)

                    # 3. Save the CLEAN list to the DB
                    next_step.target = json.dumps(final_edits)
                    next_step.status = "awaiting_approval"
                    db.commit()

                    await websocket.send_json({
                        "type": "file_approval",
                        "step_id": next_step.id,
                        "description": next_step.description,
                        "files": final_edits 
                    })
                    return

                # ===============================
                # CHAT STEP
                # ===============================
                elif next_step.action_type == "chat":
                    await websocket.send_json({
                        "type": "chat_response",
                        "message": next_step.description
                    })

                    next_step.status = "completed"
                    db.commit()

                else:
                    raise Exception(f"Unknown action_type: {next_step.action_type}")

            except Exception as e:
                # Step failure handling
                next_step.status = "failed"
                next_step.error_log = str(e)
                workflow.status = "failed"
                db.commit()

                await _send_workflow_update(db, workflow, websocket)

                await websocket.send_json({
                    "type": "error",
                    "message": f"Step {next_step.step_order} failed: {str(e)}"
                })

                break  # Stop workflow on failure

    finally:
        db.close()


# ==========================================================
# Helpers
# ==========================================================

async def _send_workflow_update(db, workflow, websocket):
    db.refresh(workflow)

    steps = (
        db.query(WorkflowStep)
        .filter(WorkflowStep.workflow_id == workflow.id)
        .order_by(WorkflowStep.step_order.asc())
        .all()
    )

    steps_data = [
        {
            "id": s.id,
            "status": s.status,
            "description": s.description,
            "action_type": s.action_type
        }
        for s in steps
    ]

    await websocket.send_json({
        "type": "workflow_update",
        "workflow": {
            "id": workflow.id,
            "status": workflow.status,
            "steps": steps_data
        }
    })


async def _finish_workflow(db, workflow, websocket, chat_history):
    workflow.status = "completed"
    db.commit()

    await _send_workflow_update(db, workflow, websocket)

    await websocket.send_json({
        "type": "status",
        "message": "✅ Workflow completed successfully!"
    })

    if chat_history is not None:
        summary = "I have successfully completed the following steps:\n"
        summary += "\n".join(
            [f"- {s.description}" for s in workflow.steps]
        )
        chat_history.append({
            "role": "assistant",
            "content": summary
        })