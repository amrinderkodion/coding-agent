from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from agent import Orchestrator
from database import init_db, CodeFile, Project, SessionLocal, Workflow, WorkflowStep
import json
import asyncio
from starlette.concurrency import run_in_threadpool # <--- CRITICAL for sync tasks
from workflow_engine import execute_workflow
from llm.models import  can_handle_vision
from tools.terminal import TerminalSession


init_db()

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

agent = None
chat_history = []

# Inside websocket_endpoint
@app.websocket("/ws/agent")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    global agent
    await broadcast_projects(websocket)

    handler = SocketHandler(websocket, agent, chat_history)
    
    try:
        while True:
            data = await websocket.receive_text()
            msg = json.loads(data)
            msg_type = msg.get("type")

            if msg_type in HANDLERS:
                method_name = HANDLERS[msg_type]
                method = getattr(handler, method_name)
                await method(msg)
            else:
                await websocket.send_json({"type": "error", "message": f"Unknown action: {msg_type}"})
    
    except Exception as e:
        await websocket.send_json({"type": "error", "message": str(e)})
    except Exception as e:
        # Only try to send an error if the websocket is still open
        print(f"🔥 Server Error: {e}")
        try:
            await websocket.send_json({"type": "error", "message": str(e)})
        except:
            pass # Socket is already closed


class SocketHandler:
    
    def __init__(self, websocket, agent, chat_history):
        self.websocket = websocket
        self.agent = agent
        self.chat_history = chat_history

    async def handle_switch_project(self, msg):
        name = msg.get("name")
        path = msg.get("path")
        
        db = SessionLocal() #
        try:
            # 1. Check if project already exists
            project = db.query(Project).filter(Project.name == name).first()
            
            if not project:
                # 2. Create and Save if new
                project = Project(name=name, root_path=path)
                db.add(project)
                db.commit() # <--- CRITICAL: Data is only saved after commit
                db.refresh(project) # Gets the auto-generated ID
                
            # 3. Initialize the Orchestrator for this project
            self.agent = Orchestrator(project.name, project.root_path, project.id)
            self.agent.project_db_id = msg.get("project_id")
            self.chat_history = []
            # 4. Notify Frontend and broadcast the new project list
            await broadcast_projects(self.websocket) # Ensure UI list updates
            await self.websocket.send_json({
                "type": "project_switched", 
                "project_id": project.id,
                "name": project.name
            })
            
        except Exception as e:
            db.rollback() # Undo changes if error occurs
            await self.websocket.send_json({"type": "error", "message": f"Save failed: {str(e)}"})
        finally:
            db.close()
    
    async def handle_delete_project(self, msg):
        websocket=self.websocket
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
        
    async def handle_change_model(self, msg):
        # Match the frontend key 'model'
        provider = msg.get("model") 
        if self.agent is None:
            await self.websocket.send_json({
                "type": "error", 
                "message": f"Please select project first",
                "model": "gemini"
            })
        if self.agent and provider:
            self.agent.llm.provider_name = provider
            await self.websocket.send_json({
                "type": "status", 
                "message": f"🤖 Model Switched to: {provider.upper()}",
                "model": provider
            })

    async def handle_command(self, msg):
        prompt = msg.get("prompt")
        images = msg.get("images", []) # <--- Catch the images here
        attached_files = msg.get("attached_files", [])
        
        if not self.agent:
            await self.websocket.send_json({"type": "error", "message": "No active project."})
            return

        preferred_vision_tool = msg.get("vision_model", "gemma_3_27b") 
        
        vision_analysis = ""
        current_key = self.agent.llm.current_model_key

        if images:
            if not can_handle_vision(current_key):
                # 1. Inform the user on frontend
                await self.websocket.send_json({
                    "type": "status", 
                    "message": f"🔄 {current_key} is text-only. Analyzing images with {preferred_vision_tool}..."
                })
                self.agent.llm.providers["openrouter"].current_model_key = preferred_vision_tool
                # 2. Get the description using the vision provider
                from llm import prompts
                vision_analysis = await run_in_threadpool(
                    self.agent.llm.providers["openrouter"].generate,
                    prompts.IMAGE_DESCRIPTION_PROMPT,
                    images=images,
                    # Here we temporarily set the model for just this description call
                    # Note: You'll need a small helper in openrouter.py to handle this 
                    # or temporarily set self.agent.llm.providers["openrouter"].current_model_key
                )
                
                # 3. Clear images so the main model (Trinity) doesn't see them
                images = [] 
                vision_analysis = f"--- VISUAL ANALYSIS ---\n{vision_analysis}\n--- END ---"
            else:
                await self.websocket.send_json({"type": "status", "message": "👁️ Using native vision..."})
        
        self.agent.llm.providers["openrouter"].current_model_key = current_key
        self.chat_history.append({"role": "user", "content": prompt})
        
        try:
            await self.websocket.send_json({"type": "status", "message": "Analyzing request (with vision)..."})
            
            # Pass images to the agent
            workflow_id = await run_in_threadpool(
                self.agent.create_workflow_plan, 
                prompt, 
                self.chat_history,
                images, # <--- Pass them along
                attached_files=attached_files,
                vision_analysis=vision_analysis
            )
            db = SessionLocal()
            workflow = db.query(Workflow).filter(Workflow.id == workflow_id).first()
            if workflow:
                steps_data = [
                    {"id": s.id, "status": s.status, "description": s.description, "action_type": s.action_type} 
                    for s in workflow.steps
                ]
                await self.websocket.send_json({
                    "type": "workflow_update",
                    "workflow": {
                        "id": workflow.id, 
                        "status": workflow.status, # This should be 'needs_approval'
                        "steps": steps_data
                    }
                })
            
            db.close()
            
            # from workflow_engine import execute_workflow
            # await execute_workflow(workflow_id, self.websocket, self.agent, self.chat_history)
            
        except Exception as e:
            await self.websocket.send_json({"type": "error", "message": f"Planning failed: {str(e)}"})

    async def handle_terminal_approval(self, msg):
        approved = msg.get("approved")
        command = msg.get("command")
        step_id = msg.get("step_id")
        
        # CRITICAL: Ensure we have an agent and path
        if not self.agent or not self.agent.root_path:
            await self.websocket.send_json({
                "type": "error", 
                "message": "Agent not initialized. Please select a project first."
            })
            return

        db = SessionLocal()
        try:
            step = db.query(WorkflowStep).filter(WorkflowStep.id == step_id).first()
            if not step:
                await self.websocket.send_json({"type": "error", "message": "Step not found"})
                return

            if approved:
                await self.websocket.send_json({"type": "status", "message": f"🚀 Executing..."})
                
                terminal = TerminalSession()
                # Execute and capture result
                result_output = await terminal.run_command_stream(
                    command, 
                    self.agent.root_path, 
                    self.websocket
                )

                # Update database
                step.status = "completed"
                step.output = result_output # This is the 'output' column we added
                db.commit()

                # Retrigger the engine to find the next step
                from workflow_engine import execute_workflow
                asyncio.create_task(execute_workflow(
                    step.workflow_id, 
                    self.websocket, 
                    self.agent, 
                    self.chat_history
                ))
            else:
                step.status = "failed"
                step.output = "User denied execution."
                db.commit()
                await self.websocket.send_json({"type": "status", "message": "Command cancelled."})
                
        except Exception as e:
            print(f"Error in terminal approval: {e}")
            await self.websocket.send_json({"type": "error", "message": str(e)})
        finally:
            db.close()
            await broadcast_project_workflows(self.websocket, self.agent.project_id)
        
    async def handle_approve_workflow(self, msg):
        db = SessionLocal()
        workflow = db.query(Workflow).filter(Workflow.id == msg["workflow_id"]).first()
        if workflow:
            workflow.status = "running"
            db.commit()
            # Start the engine
            await self.websocket.send_json({"type": "status", "message": "🚀 Execution started..."})
            await execute_workflow(workflow.id, self.websocket, self.agent, self.chat_history)
            await broadcast_project_workflows(self.websocket, self.agent.project_id)
        db.close()

    async def handle_stop_workflow(self, msg):
        db = SessionLocal()
        workflow = db.query(Workflow).filter(Workflow.id == msg["workflow_id"]).first()
        if workflow:
            workflow.status = "stopped" # Engine checks status before each step
            db.commit()
            await self.websocket.send_json({
                "type": "status", 
                "message": "🛑 Workflow stopped by user."
            })
        db.close()

    async def handle_retry_workflow(self, msg):
        db = SessionLocal()
        workflow = db.query(Workflow).filter(Workflow.id == msg["workflow_id"]).first()
        if workflow:
            # Find the first failed step and reset it
            failed_step = db.query(WorkflowStep).filter(
                WorkflowStep.workflow_id == workflow.id, 
                WorkflowStep.status == "failed"
            ).first()
            
            if failed_step:
                failed_step.status = "pending"
                workflow.status = "running"
                db.commit()
                await execute_workflow(workflow.id, self.websocket, self.agent, self.chat_history)
        db.close()

    async def handle_get_active_workflow(self, msg):
        websocket=self.websocket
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

    async def handle_update_step(self, msg):
        db = SessionLocal()
        step_id = msg.get("step_id")
        new_description = msg.get("description")
        
        step = db.query(WorkflowStep).filter(WorkflowStep.id == step_id).first()
        if step:
            step.description = new_description
            db.commit()
            
            # Broadcast the updated workflow to all listeners
            workflow = db.query(Workflow).filter(Workflow.id == step.workflow_id).first()
            steps_data = [{"id": s.id, "status": s.status, "description": s.description, "action_type": s.action_type} for s in workflow.steps]
            await self.websocket.send_json({
                "type": "workflow_update",
                "workflow": {"id": workflow.id, "status": workflow.status, "steps": steps_data}
            })
        db.close()

    async def handle_delete_step(self, msg):
        db = SessionLocal()
        step = db.query(WorkflowStep).filter(WorkflowStep.id == msg["step_id"]).first()
        if step:
            workflow_id = step.workflow_id
            db.delete(step)
            db.commit()
            
            # Refresh the UI
            workflow = db.query(Workflow).filter(Workflow.id == workflow_id).first()
            steps = [{"id": s.id, "status": s.status, "description": s.description, "action_type": s.action_type} for s in workflow.steps]
            await self.websocket.send_json({
                "type": "workflow_update",
                "workflow": {"id": workflow.id, "status": workflow.status, "steps": steps}
            })
        db.close()

    async def handle_clear_chat(self, msg):
        global chat_history
        chat_history.clear()
        await self.websocket.send_json({
            "type": "status", 
            "message": "🧹 Chat history cleared."
        })


    async def handle_get_project_workflows(self, msg):
        """Fetches all workflows associated with a specific project."""
        project_id = msg.get("project_id")
        db = SessionLocal()
        try:
            workflows = (
                db.query(Workflow)
                .filter(Workflow.project_id == project_id)
                .order_by(Workflow.created_at.desc())
                .all()
            )
            
            results = []
            for wf in workflows:
                steps = [
                    {
                        "id": s.id, 
                        "order": s.step_order, 
                        "status": s.status, 
                        "description": s.description, 
                        "action_type": s.action_type
                    } for s in wf.steps
                ]
                results.append({
                    "id": wf.id,
                    "status": wf.status,
                    "created_at": wf.created_at.isoformat() if hasattr(wf, 'created_at') and wf.created_at else None,
                    "steps": steps
                })
                
            await self.websocket.send_json({
                "type": "project_workflows",
                "workflows": results
            })
        finally:
            db.close()

    async def handle_restart_workflow(self, msg):
        """Resets all steps in a workflow to 'pending' and starts execution from the beginning."""
        workflow_id = msg.get("workflow_id")
        db = SessionLocal()
        try:
            workflow = db.query(Workflow).filter(Workflow.id == workflow_id).first()
            if workflow:
                # Reset all steps to pending and clear errors
                for step in workflow.steps:
                    step.status = "pending"
                    step.error_log = None
                
                workflow.status = "running"
                db.commit()
                
                await self.websocket.send_json({"type": "status", "message": "🔄 Workflow restarted from Step 1."})
                
                # Start the engine
                from workflow_engine import execute_workflow
                await execute_workflow(workflow.id, self.websocket, self.agent, self.chat_history)
        finally:
            db.close()

    async def handle_delete_workflow(self, msg):
        """Removes a workflow and all its steps from the database."""
        workflow_id = msg.get("workflow_id")
        db = SessionLocal()
        try:
            workflow = db.query(Workflow).filter(Workflow.id == workflow_id).first()
            if workflow:
                project_id = workflow.project_id
                # Steps are typically deleted via cascade, but we'll be explicit
                db.query(WorkflowStep).filter(WorkflowStep.workflow_id == workflow_id).delete()
                db.delete(workflow)
                db.commit()
                
                await self.websocket.send_json({"type": "status", "message": "🗑️ Workflow deleted successfully."})
                # Refresh the list for the frontend
                await self.handle_get_project_workflows({"project_id": project_id})
        finally:
            db.close()

    async def handle_file_approval(self, msg):
        step_id = msg.get("step_id")
        approved = msg.get("approved")
        
        db = SessionLocal()
        try:
            step = db.query(WorkflowStep).filter(WorkflowStep.id == step_id).first()
            if not step or not self.agent: return

            if approved:
                await self.websocket.send_json({"type": "status", "message": "💾 Applying changes to project..."})
                
                # Parse the staged JSON from the DB
                file_updates = json.loads(step.target)
                if isinstance(file_updates, str): # Double-encoded check
                    file_updates = json.loads(file_updates)
                    
                # Apply to physical file system
                from tools.editor import apply_code_edits
                summary = await apply_code_edits(self.agent.root_path, file_updates)

                step.status = "completed"
                step.output = f"✅ Applied edits to: {summary}"
                db.commit()

                # Resume workflow
                asyncio.create_task(execute_workflow(
                    step.workflow_id, self.websocket, self.agent, self.chat_history
                ))
            else:
                # Handle Denial
                step.status = "failed"
                step.output = "REJECTED: User denied these file changes."
                db.commit()
                
                await self.websocket.send_json({
                    "type": "status", 
                    "message": "❌ Changes discarded. Workflow stopped."
                })
                
        except Exception as e:
            await self.websocket.send_json({"type": "error", "message": str(e)})
        finally:
            db.close()


# The "Registry" - Easy to add new features here!
HANDLERS = {
    "file_approval": "handle_file_approval",
    "switch_project": "handle_switch_project",
    "delete_project": "handle_delete_project",
    "change_model": "handle_change_model",
    "command": "handle_command",
    "terminal_approval": "handle_terminal_approval",
    "retry_workflow": "handle_retry_workflow",
    "stop_workflow": "handle_stop_workflow",
    "approve_workflow": "handle_approve_workflow",
    "get_active_workflow": "handle_get_active_workflow",
    "update_step": "handle_update_step",
    "delete_step": "handle_delete_step",
    "clear_chat": "handle_clear_chat",
    "get_project_workflows": "handle_get_project_workflows",
    "restart_workflow": "handle_restart_workflow",
    "delete_workflow": "handle_delete_workflow",
}

async def broadcast_projects(ws: WebSocket):
    db = SessionLocal()
    projs = db.query(Project).all()
    await ws.send_json({
        "type": "project_list", 
        "projects": [{"name": p.name, "path": p.root_path, "id": p.id} for p in projs]
    })
    db.close()

async def broadcast_project_workflows(ws: WebSocket, project_id):
    """Fetches all workflows associated with a specific project."""
    db = SessionLocal()
    try:
        workflows = (
            db.query(Workflow)
            .filter(Workflow.project_id == project_id)
            .order_by(Workflow.created_at.desc())
            .all()
        )
        
        results = []
        for wf in workflows:
            steps = [
                {
                    "id": s.id, 
                    "order": s.step_order, 
                    "status": s.status, 
                    "description": s.description, 
                    "action_type": s.action_type
                } for s in wf.steps
            ]
            results.append({
                "id": wf.id,
                "status": wf.status,
                "created_at": wf.created_at.isoformat() if hasattr(wf, 'created_at') and wf.created_at else None,
                "steps": steps
            })
            
        await ws.send_json({
            "type": "project_workflows",
            "workflows": results
        })
    finally:
        db.close()

