import React, { useState, useEffect } from 'react';
import WorkflowPanel from './components/WorkflowPanel';
import TerminalPermissionModal from './components/TerminalPermissionModal'
import ProjectSidebar from './components/ProjectSidebar'
import ChatInterface from './components/ChatInterface'
import * as actions from './services/socketActions';
import { Trash2, Copy, Settings, Plus } from 'lucide-react';

export default function App() {
  const [socket, setSocket] = useState(null);
  const [projects, setProjects] = useState([]);
  const [logs, setLogs] = useState([]);
  const [prompt, setPrompt] = useState("");
  const [showSettings, setShowSettings] = useState(false);
  const [config, setConfig] = useState({ name: "", path: "" });
  const logsEndRef = React.useRef(null);
  const [terminalTask, setTerminalTask] = useState(null);
  const [activeProject, setActiveProject] = useState(null);
  const fileInputRef = React.useRef(null);
  const [attachments, setAttachments] = useState([]); 
  const [activeWorkflow, setActiveWorkflow] = useState(null); // { id, prompt, status, steps: [] }

  useEffect(() => {
    logsEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [logs]);

  useEffect(() => {
    const ws = new WebSocket("ws://localhost:8000/ws/agent");
    ws.onmessage = (e) => {
      const data = JSON.parse(e.data);
      if (data.type === "project_list") setProjects(data.projects);
      if (data.type === "status" && data.message) {
        setLogs(prev => [...prev, { 
          role: 'system', 
          content: data.message, 
          timestamp: new Date().toLocaleTimeString() 
        }]);
      }
      if (data.type === "workflow_update") {
        setActiveWorkflow(data.workflow);
      }
      if (data.type === "plan_approval") setActiveWorkflow(data.plan);
      if (data.type === "success" || data.type === "error") {
        setLogs(p => [...p, {text: data.message, type: 'bot'}]);
      }
      if (data.type === "chat_response") {
            setLogs((prev) => [...prev, { 
                type: 'ai_chat', 
                text: data.message 
            }]);
        }
      if (data.type === "terminal_approval") setTerminalTask(data);
      if (data.type === "terminal_result") {
          setLogs(p => [...p, { text: `Terminal Output: ${data.output}`, type: 'bot' }]);
          setTerminalTask(null);
      }
      if (data.type === "step_completed") {
        setActiveWorkflow(prev => ({
          ...prev,
          steps: prev.steps.map(s => s.id === data.step_id ? { ...s, status: 'completed' } : s)
        }));
      }
    };
    setSocket(ws);
    return () => ws.close();
  }, []);

  const handleProjectSwitch = (proj) => {
    setLogs([]); // Clear old logs
    setActiveWorkflow(null); // Clear old workflow
    setActiveProject(proj);
    actions.switchProject(socket, proj);
  };

  const handleDelete = (id) => {
    actions.deleteProject(socket, id);
  };

  const handleAction = (type, payload) => socket.send(JSON.stringify({ type, ...payload }));

  const handleExecutePrompt = () => {
    // Separate images from code files for the backend
    const imgs = attachments.filter(a => a.isImage).map(a => a.content);
    const codeFiles = attachments.filter(a => !a.isImage).map(a => ({
      name: a.name,
      content: a.content
    }));

    handleAction("command", { 
      prompt: prompt, 
      images: imgs, 
      attached_files: codeFiles 
    });
    
    setPrompt("");
    setAttachments([]);
  };

  const changeModel = (modelName) => {
    handleAction("change_model", { model: modelName });
    setLogs(p => [...p, { role: 'system', content: `Switching to ${modelName}...` }]);
  };

  const handleRetry = (workflowId) => {
    handleAction("retry_workflow", { workflow_id: workflowId });
  };

  const handleApprove = (id) => handleAction("approve_workflow", { workflow_id: id });
  
  const handleStop = (id) => handleAction("stop_workflow", { workflow_id: id });

  const handleUpdateStep = (stepId, description) => {
    handleAction("update_step", { step_id: stepId, description: description });
  };

  const handleDeleteStep = (stepId) => {
    handleAction("delete_step", { step_id: stepId });
  };

  const handleClearChat = () => {
    handleAction("clear_chat", {});
    setLogs([]);
  };

  return (
    <div className="flex h-screen bg-slate-950 text-slate-200 font-sans">
      <ProjectSidebar 
        projects={projects}
        activeProject={activeProject}
        onSwitch={(proj) => {
          setActiveProject(proj);
          socket.send(JSON.stringify({ type: "switch_project", ...proj, project_id: proj.id }));
        }}
        onDelete={(id) => {
          socket.send(JSON.stringify({ type: "delete_project", project_id: id }));
        }}
        onOpenSettings={() => setShowSettings(true)}
      />

      <main className="flex-1 flex flex-col min-w-0 border-r border-slate-800">
        <ChatInterface 
          logs={logs}
          prompt={prompt}
          setPrompt={setPrompt}
          attachments={attachments}
          setAttachments={setAttachments}
          onSend={handleExecutePrompt}
          fileInputRef={fileInputRef}
        />
      </main>

      {/* 3. Right Panel: Workflow Info */}
      <aside className="w-80 bg-slate-950 p-4 hidden lg:block overflow-y-auto">
        <div className="flex mb-4 items-center gap-2 px-4 py-2 bg-slate-800/50 rounded-lg border border-slate-700">
          <select 
            onChange={(e) => changeModel(e.target.value)}
            className="bg-transparent text-sm font-medium text-blue-400 focus:outline-none cursor-pointer"
          >
            <option value="gemini">Gemini 2.5 Flash</option>
            <option value="openrouter">OpenRouter (Claude/Llama)</option>
          </select>
          <button 
            onClick={handleClearChat}
            className="flex items-center gap-2 px-3 py-1.5 bg-slate-800 hover:bg-red-900/30 text-slate-400 hover:text-red-400 border border-slate-700 rounded-md text-xs font-bold transition-all"
            title="Clear chat history"
          >
            <Trash2 size={14} />
          </button>
        </div>
        <WorkflowPanel 
          workflow={activeWorkflow} 
          onRetry={handleRetry}
          onApprove={handleApprove}
          onStop={handleStop} 
          onUpdateStep={handleUpdateStep}
          onDeleteStep={handleDeleteStep}
        />
      </aside>

      <TerminalPermissionModal 
        task={terminalTask}
        onDeny={() => { 
          actions.approveTerminal(socket, terminalTask, false);
          setTerminalTask(null);
        }}
        onApprove={() => {
          actions.approveTerminal(socket, terminalTask, true);
          setTerminalTask(null);
        }}
      />

      {/* MODAL */}
      {showSettings && (
        <div className="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center p-4 z-50">
          <div className="bg-slate-900 border border-slate-800 p-6 rounded-xl w-full max-w-md shadow-2xl">
            <h3 className="text-xl font-bold mb-4 text-white">Add Project</h3>
            <input className="w-full bg-slate-800 border border-slate-700 p-2 rounded mb-3" placeholder="Project Name" value={config.name} onChange={e => setConfig({...config, name: e.target.value})} />
            <input className="w-full bg-slate-800 border border-slate-700 p-2 rounded mb-6" placeholder="Full Root Path" value={config.path} onChange={e => setConfig({...config, path: e.target.value})} />
            <div className="flex gap-3">
              <button onClick={() => setShowSettings(false)} className="flex-1 p-2 bg-slate-800 rounded">Cancel</button>
              <button onClick={() => { handleAction("switch_project", config); setShowSettings(false); }} className="flex-1 p-2 bg-blue-600 rounded font-bold">Save & Open</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}