import React, { useState, useEffect } from 'react';
import { Trash2, Copy, Settings, Plus } from 'lucide-react';
import WorkflowPanel from './components/WorkflowPanel';
import TerminalPermissionModal from './components/TerminalPermissionModal'
import ProjectSidebar from './components/ProjectSidebar'
import ChatInterface from './components/ChatInterface'
import WorkflowManager from './components/WorkflowManager'
import FileApprovalModal from './components/FileApprovalModal'; // <--- NEW
import * as actions from './services/socketActions';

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
  const [activeTab, setActiveTab] = useState('current');
  const [allWorkflows, setAllWorkflows] = useState([]);
  const [AIModel, setAIModel] = useState('gemini');
  const [visionModel, setVisionModel] = useState('gemma_3_27b'); // <--- New state
  const [fileTask, setFileTask] = useState(null); // <--- NEW

  
  useEffect(() => {
    logsEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [logs]);

  useEffect(() => {
    const ws = new WebSocket("ws://localhost:8001/ws/agent");
    ws.onmessage = (e) => {
      const data = JSON.parse(e.data);
      if (data.type === "project_list") setProjects(data.projects);
      if (data.type === "status" && data.message) {
        setLogs(prev => [...prev, { 
          role: 'system', 
          content: data.message, 
          timestamp: new Date().toLocaleTimeString() 
        }]);
        if (data.model !== undefined) {
          setAIModel(data.model)
        }
      }
      if (data.type === "project_workflows"){
        setAllWorkflows(data.workflows);
      }
      if (data.type === "workflow_update") {
        setActiveWorkflow(data.workflow);
        setAllWorkflows(prev => 
          prev.map(wf => wf.id === data.workflow.id ? data.workflow : wf)
        );
      }
      if (data.type === "plan_approval") setActiveWorkflow(data.plan);
      if (data.type === "success" || data.type === "error") {
        // setLogs(p => [...p, {text: data.message, type: 'bot'}]);
        alert(data.message)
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
      if (data.type === "terminal_output") {
        setLogs(prev => [...prev, {
          type: 'bot',
          text: data.data
        }]);
      }
      if (data.type === "step_completed") {
        setActiveWorkflow(prev => ({
          ...prev,
          steps: prev.steps.map(s => s.id === data.step_id ? { ...s, status: 'completed' } : s)
        }));
      }
      if (data.type === "file_approval") {
        setFileTask(data); // Trigger the multi-file modal
      }
    };
    setSocket(ws);
    return () => ws.close();
  }, []);


  useEffect(() => {
    if (activeProject?.id && socket?.readyState === WebSocket.OPEN) {
      // Send the request to the backend
      socket.send(JSON.stringify({
        type: 'get_project_workflows',
        project_id: activeProject.id
      }));
    }
  }, [activeProject?.id, socket?.readyState, socket]);

  const handleWorkflowAction = (type, payload) => {
    if (socket?.readyState === WebSocket.OPEN) {
      socket.send(JSON.stringify({ type, ...payload }));
    }
  };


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
    if (!prompt.trim() || !socket) return;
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
      , vision_model: visionModel 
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

        {/* Right Panel Model Selection Area */}
        <div className="flex flex-col gap-2 mb-4">
          {/* Main AI Model Selector (Existing) */}
          <div className="flex items-center gap-2 px-4 py-2 bg-slate-800/50 rounded-lg border border-slate-700">
            <select 
              value={AIModel}
              onChange={(e) => changeModel(e.target.value)}
              className="bg-transparent text-sm font-medium text-blue-400 focus:outline-none cursor-pointer flex-1"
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
          {/* NEW: Vision Tool Selector (Fallback) */}
          <div className="flex items-center justify-between px-4 py-2 bg-slate-800/30 rounded-lg border border-slate-800/50">
            <span className="text-[10px] text-slate-500 uppercase font-bold tracking-wider">Vision Tool:</span>
            <select 
              value={visionModel}
              onChange={(e) => setVisionModel(e.target.value)}
              className="bg-transparent text-xs font-semibold text-amber-500 focus:outline-none cursor-pointer"
            >
              <option value="gemma_3_27b">Gemma 3 27B</option>
              <option value="qwen_3_vl_30b">Qwen VL Plus</option>
              <option value="mistral_small_24b">Mistral Small</option>
              <option value="gemini_flash">Gemini Flash</option>
            </select>
          </div>
        </div>


        {activeTab === 'current' ? (
          <WorkflowPanel 
            workflow={activeWorkflow} 
            onRetry={handleRetry}
            onApprove={handleApprove}
            onStop={handleStop} 
            onUpdateStep={handleUpdateStep}
            onDeleteStep={handleDeleteStep}
          />) : (
          <WorkflowManager 
            workflows={allWorkflows} 
            onAction={handleWorkflowAction} 
            activeProject={activeProject} 
          />
        )}
        {/* Tab Switcher */}
        <div className="flex mt-2 p-2 bg-slate-900 border-t border-slate-800">
          <button 
            onClick={() => setActiveTab('current')}
            className={`flex-1 py-2 text-xs rounded ${activeTab === 'current' ? 'bg-slate-800 text-amber-400' : 'text-slate-500'}`}
          >
            Active Plan
          </button>
          <button 
            onClick={() => setActiveTab('history')}
            className={`flex-1 py-2 text-xs rounded ${activeTab === 'history' ? 'bg-slate-800 text-amber-400' : 'text-slate-500'}`}
          >
            History
          </button>
        </div>
      </aside>

      {/* RENDER THE NEW MODAL */}
      {fileTask && (
        <FileApprovalModal 
          task={fileTask}
          onDeny={() => { 
            actions.approveFileEdits(socket, fileTask, false);
            setFileTask(null);
          }}
          onApprove={() => {
            actions.approveFileEdits(socket, fileTask, true);
            setFileTask(null);
          }}
        />
      )}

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