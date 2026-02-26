/**
 * socketActions.js
 * Centralized service to handle all outgoing WebSocket messages.
 */

export const switchProject = (socket, project) => {
  if (!socket) return;
  socket.send(JSON.stringify({ 
    type: "switch_project", 
    ...project, 
    project_id: project.id 
  }));
};

export const sendCommand = (socket, prompt, attachments = [], visionModel = 'gemma_3_27b') => {
  if (!socket || !prompt) return;
  socket.send(JSON.stringify({
    type: "command",
    prompt,
    images: attachments,
    vision_model: visionModel
  }));
};

export const approveTerminal = (socket, task, approved = true) => {
  if (!socket) return;
  socket.send(JSON.stringify({
    type: 'terminal_approval', 
    approved, 
    command: task.command,
    step_id: task.step_id,
    description: task.description,
    os: task.os
  }));
};

export const deleteProject = (socket, projectId) => {
  if (!socket) return;
  socket.send(JSON.stringify({ 
    type: "delete_project", 
    project_id: projectId 
  }));
};

export const stopWorkflow = (socket, workflowId) => {
  if (!socket) return;
  socket.send(JSON.stringify({ 
    type: "stop_workflow", 
    workflow_id: workflowId 
  }));
};

export const retryWorkflow = (socket, workflowId) => {
  if (!socket) return;
  socket.send(JSON.stringify({ 
    type: "retry_workflow", 
    workflow_id: workflowId 
  }));
};

export const approveFileEdits = (socket, task, approved) => {
  if (!socket) return;
  socket.send(JSON.stringify({
    type: 'file_approval',
    approved: approved,
    step_id: task.step_id
  }));
};