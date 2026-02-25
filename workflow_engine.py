import platform
from starlette.concurrency import run_in_threadpool
from database import SessionLocal, Workflow, WorkflowStep
from tools.editor import apply_code_edits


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
                elif next_step.action_type == "edit":
                    ctx = agent.get_project_context()

                    file_updates_raw = await run_in_threadpool(
                        agent.llm.generate_code,
                        next_step.description,
                        ctx,
                        chat_history,
                        images=images,
                        vision_analysis=vision_analysis
                    )

                    summary = await apply_code_edits(
                        agent.root_path,
                        file_updates_raw
                    )

                    await websocket.send_json({
                        "type": "status",
                        "message": f"📝 Edits applied:\n{summary}"
                    })

                    next_step.status = "completed"
                    db.commit()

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