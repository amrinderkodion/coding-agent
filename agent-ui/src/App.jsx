import React, { useState, useEffect } from 'react';
import ReactDiffViewer from 'react-diff-viewer-continued';
import { Folder, Settings, Play, Trash2, Check, X, Terminal, Paperclip, Image as ImageIcon } from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';

export default function App() {
  const [socket, setSocket] = useState(null);
  const [projects, setProjects] = useState([]);
  const [currentPlan, setCurrentPlan] = useState(null);
  const [logs, setLogs] = useState([]);
  const [prompt, setPrompt] = useState("");
  const [showSettings, setShowSettings] = useState(false);
  const [config, setConfig] = useState({ name: "", path: "" });
  const [selectedFileIndex, setSelectedFileIndex] = useState(0);
  const logsEndRef = React.useRef(null);
  const [terminalTask, setTerminalTask] = useState(null);
  const [activeProject, setActiveProject] = useState(null);
  const fileInputRef = React.useRef(null);
  const [attachments, setAttachments] = useState([]); 
  const [activeWorkflow, setActiveWorkflow] = useState(null); // { id, prompt, status, steps: [] }
  const [isPaused, setIsPaused] = useState(false);

  useEffect(() => {
    logsEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [logs]);

  useEffect(() => {
    const ws = new WebSocket("ws://localhost:8000/ws/agent");
    ws.onmessage = (e) => {
      const data = JSON.parse(e.data);
      if (data.type === "project_list") setProjects(data.projects);
      if (data.type === "status") setLogs(p => [...p, {text: data.message, type: 'bot'}]);
      if (data.type === "plan_approval") setCurrentPlan(data);
      if (data.type === "success" || data.type === "error") {
        setLogs(p => [...p, {text: data.message, type: 'bot'}]);
        setCurrentPlan(null);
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
      if (data.type === "workflow_update") {
        setActiveWorkflow(data.workflow);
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

  const sendCommand = () => {
    if (!activeProject) {
      alert("Please select or add a project first!");
      return;
    }
    const images = attachments.filter(a => a.type === 'image').map(a => a.data);
    const textFiles = attachments.filter(a => a.type === 'text');
    
    let finalPrompt = prompt;
    textFiles.forEach(tf => {
      finalPrompt += `\n\n--- File: ${tf.name} ---\n${tf.data}\n---`;
    });

    // Send images in the payload
    socket.send(JSON.stringify({ 
      type: "command", 
      prompt: finalPrompt,
      images: images 
    }));

    setLogs(p => [...p, { text: prompt + (images.length ? " (with images)" : ""), type: 'user' }]);
    setPrompt("");
    setAttachments([]);
  };

  const handleSwitchProject = (name, path, id) => {
    if (socket && socket.readyState === WebSocket.OPEN) {
      socket.send(JSON.stringify({
        type: 'switch_project',
        name: name,
        path: path,
        project_id: id
      }));
      socket.send(JSON.stringify({
        type: 'get_active_workflow',
        project_id: id
      }));
      setActiveProject({ name, path, id });
      setLogs(prev => [...prev, { type: 'bot', text: `📁 Switching to ${name}...` }]);
    }
  };

  const handleAction = (type, payload) => socket.send(JSON.stringify({ type, ...payload }));

  const handleKeyDown = (e) => {
    // Send on Enter, but allow Shift+Enter for new lines
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendCommand();
    }
  };

  const handleFileSelection = async (e) => {
    const file = e.target.files[0];
    if (!file) return;

    if (file.type.startsWith('image/')) {
      // Convert image to Base64 for Vision
      const reader = new FileReader();
      reader.onload = (event) => {
        setAttachments(prev => [...prev, { 
          name: file.name, 
          type: 'image', 
          data: event.target.result.split(',')[1] // Just the base64 part
        }]);
      };
      reader.readAsDataURL(file);
    } else {
      // Handle as text file attachment (previous logic)
      const text = await file.text();
      setAttachments(prev => [...prev, { name: file.name, type: 'text', data: text }]);
    }
  };

  return (
    <div className="flex h-screen bg-slate-950 text-slate-200 font-sans">
      {/* SIDEBAR */}
      <aside className="w-64 border-r border-slate-800 flex flex-col p-4">
        <div className="mt-6  mb-2  pt-2">
          <label className="text-xs text-slate-500 uppercase font-bold">LLM Provider</label>
          <select 
            onChange={(e) => handleAction("change_model", { provider: e.target.value })}
            className="w-full bg-slate-900 border border-slate-700 p-2 mt-1 rounded text-sm focus:outline-none"
          >
            <option value="gemini">Google Gemini (Fast)</option>
            <option value="openrouter">Arcee Trinity (Reasoning)</option>
          </select>
        </div>
        <div className="flex border-t border-slate-800 pt-2 justify-between items-center mb-1">
          <h2 className="font-bold text-white flex items-center gap-2"><Folder size={18}/> Projects</h2>
          <button onClick={() => setShowSettings(true)} className="p-1 hover:bg-slate-800 rounded text-slate-400"><Settings size={18}/></button>
        </div>
        <div className="flex-1 space-y-2">
          {projects.map(p => (
            <div key={p.id} className="group flex justify-between items-center bg-slate-900/50 p-2 rounded border border-slate-800 hover:border-blue-500 transition-colors">
              <button onClick={() => handleSwitchProject(p.name,p.path,p.id)} className="text-sm truncate flex-1 text-left">{p.name}</button>
              <button onClick={() => handleAction("delete_project", { id: p.id })} className="text-red-500 opacity-0 group-hover:opacity-100 p-1"><Trash2 size={14}/></button>
            </div>
          ))}
        </div>
      </aside>

      {/* MAIN CONTENT */}
      <main className="flex-1 flex flex-col relative">
        {currentPlan ? (
          <div className="flex-1 flex flex-col bg-slate-900">
            {/* FILE TABS HEADER */}
            <div className="flex bg-slate-950 border-b border-slate-800 overflow-x-auto">
              {currentPlan.solution_data.files.map((file, index) => (
                <button
                  key={file.filename}
                  onClick={() => setSelectedFileIndex(index)}
                  className={`px-4 py-2 text-xs font-mono border-r border-slate-800 transition-colors ${
                    selectedFileIndex === index 
                      ? 'bg-slate-900 text-blue-400 border-b-2 border-b-blue-500' 
                      : 'text-slate-500 hover:bg-slate-900'
                  }`}
                >
                  {file.filename}
                </button>
              ))}
            </div>

            {/* TOOLBAR */}
            <div className="p-4 border-b border-slate-800 flex justify-between items-center bg-slate-950/50">
              <span className="text-sm font-mono text-slate-400">
                Reviewing: <span className="text-blue-400">{currentPlan.solution_data.files[selectedFileIndex].filename}</span>
              </span>
              <div className="flex gap-2">
                <button 
                  onClick={() => { handleAction("approval", { approved: false }); setCurrentPlan(null); }} 
                  className="bg-slate-800 hover:bg-slate-700 px-4 py-1 rounded text-sm flex items-center gap-1 transition-colors"
                >
                  <X size={14}/> Reject All
                </button>
                <button 
                  onClick={() => handleAction("approval", { approved: true })} 
                  className="bg-blue-600 hover:bg-blue-500 px-4 py-1 rounded text-sm font-bold flex items-center gap-1 transition-colors"
                >
                  <Check size={14}/> Apply All Changes
                </button>
              </div>
            </div>

            {/* DIFF VIEWER */}
            <div className="flex-1 overflow-auto text-xs">
              <ReactDiffViewer 
                oldValue={currentPlan.original_codes[currentPlan.solution_data.files[selectedFileIndex].filename] || ""}
                newValue={currentPlan.solution_data.files[selectedFileIndex].content}
                splitView={true} 
                useDarkTheme={true} 
              />
            </div>
          </div>
        ) : (
          <>
            {/* App.jsx - Log Rendering Section */}
            <div className="flex-1 p-6 overflow-y-auto space-y-4">
              {logs.map((log, i) => (
                <div key={i} className={`p-2 rounded-lg text-sm ${
                  log.type === 'bot' ? 'text-slate-400 italic' : 
                  log.type === 'ai_chat' ? 'bg-slate-800 text-blue-300 border border-slate-700 p-4' : 
                  'bg-blue-600/10 text-blue-400 border border-blue-500/20 px-4' // Better styling for User
                }`}>
                  {/* 1. Bot Status Messages */}
                  {log.type === 'bot' && <span>{log.text}</span>}
                  
                  {/* 2. User Prompts (The missing piece) */}
                  {log.type === 'user' && (
                    <div className="flex flex-col">
                      <span className="text-[10px] uppercase font-bold text-blue-500 mb-1">You</span>
                      <span>{log.text}</span>
                    </div>
                  )}
                  
                  {/* 3. AI Chat Responses */}
                  {log.type === 'ai_chat' && (
                    <div className="prose prose-invert prose-sm max-w-none">
                      <div className="text-[10px] uppercase font-bold text-blue-400 mb-2">Assistant</div>
                      <ReactMarkdown remarkPlugins={[remarkGfm]}>
                        {log.text}
                      </ReactMarkdown>
                    </div>
                  )}
                </div>
              ))}
              <div ref={logsEndRef} />
            </div>
            {activeWorkflow && (
              <div className="mb-4 bg-slate-900 border border-blue-500/30 rounded-lg p-4 shadow-lg">
                <div className="flex justify-between items-center mb-3">
                  <h3 className="text-sm font-bold text-blue-400 uppercase tracking-widest">Active Workflow</h3>
                  <div className="flex gap-2">
                    {activeWorkflow.status === "failed" && (
                      <button 
                        onClick={() => handleAction("retry_workflow", { workflow_id: activeWorkflow.id })}
                        className="text-xs bg-amber-600 px-2 py-1 rounded hover:bg-amber-500"
                      >
                        Retry Failed Step
                      </button>
                    )}
                    <button 
                      onClick={() => handleAction("stop_workflow", { workflow_id: activeWorkflow.id })}
                      className="text-xs bg-red-600/20 text-red-400 border border-red-500/50 px-2 py-1 rounded hover:bg-red-600/40"
                    >
                      Stop & Save
                    </button>
                  </div>
                </div>

                <div className="space-y-2">
                  {activeWorkflow.steps.map((step) => (
                    <div key={step.id} className="flex items-center gap-3 text-sm">
                      {step.status === 'completed' ? <Check size={14} className="text-green-500" /> : 
                      step.status === 'running' ? <div className="w-3 h-3 border-2 border-blue-500 border-t-transparent rounded-full animate-spin" /> :
                      step.status === 'failed' ? <X size={14} className="text-red-500" /> :
                      <div className="w-3 h-3 rounded-full bg-slate-700" />}
                      
                      <span className={`flex-1 ${step.status === 'pending' ? 'text-slate-500' : 'text-slate-200'}`}>
                        {step.description}
                      </span>
                      
                      <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-slate-800 text-slate-400 border border-slate-700">
                        {step.action_type}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}
            <div className="p-4 bg-slate-950 border-t border-slate-800 shrink-0">
              <div className="mx-auto flex flex-col gap-2">
                
                {/* App.jsx - Updated Attachment Preview */}
                {attachments.length > 0 && (
                  <div className="flex flex-wrap gap-2 mb-2">
                    {attachments.map((file, index) => (
                      <div 
                        key={index} 
                        className="flex items-center gap-2 bg-slate-800 text-blue-300 text-xs px-3 py-1.5 rounded-lg border border-slate-700 shadow-sm animate-in fade-in slide-in-from-bottom-1"
                      >
                        {file.type === 'image' ? <ImageIcon size={12} /> : <Paperclip size={12} />}
                        <span className="font-mono truncate max-w-[150px]">{file.name}</span>
                        <button 
                          onClick={() => setAttachments(prev => prev.filter((_, i) => i !== index))} 
                          className="text-slate-400 hover:text-red-400 transition-colors ml-1"
                          title="Remove attachment"
                        >
                          <X size={14}/>
                        </button>
                      </div>
                    ))}
                  </div>
                )}

                {/* INPUT AREA */}
                <div className="flex gap-2 items-end">
                  
                  {/* Hidden File Input */}
                  <input 
                    type="file" 
                    ref={fileInputRef} 
                    onChange={handleFileSelection}
                    className="hidden" 
                  />
                  
                  {/* Attachment Button */}
                  <button 
                    onClick={() => fileInputRef.current?.click()} 
                    className="p-3 text-slate-400 hover:text-blue-400 transition-colors bg-slate-900 border border-slate-700 rounded-lg shrink-0 mb-1"
                  >
                    <Paperclip size={20} />
                  </button>

                  {/* Multiline Textarea */}
                  <textarea 
                    value={prompt} 
                    onChange={e => setPrompt(e.target.value)} 
                    onKeyDown={handleKeyDown} 
                    className="flex-1 bg-slate-900 border border-slate-700 p-3 rounded-lg focus:outline-none focus:border-blue-500 min-h-[50px] max-h-48 resize-y text-sm leading-relaxed" 
                    placeholder="Ask a question or type a task (Shift+Enter for new line)..." 
                    rows={1}
                  />
                  
                  {/* Send Button */}
                  <button 
                    onClick={sendCommand} 
                    className="bg-blue-600 p-3 rounded-lg hover:bg-blue-500 transition-colors shrink-0 mb-1"
                  >
                    <Play size={20}/>
                  </button>

                </div>
              </div>
            </div>
          </>
        )}
      </main>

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

      {terminalTask && (
        <div className="fixed inset-0 bg-black/80 flex items-center justify-center z-50 p-4">
          <div className="bg-slate-900 border border-slate-700 p-6 rounded-xl w-full max-w-lg shadow-2xl">
            <div className="flex items-center gap-2 mb-4 text-amber-400">
              <Terminal size={20} />
              <h3 className="text-lg font-bold">Terminal Permission Required</h3>
            </div>
            
            <p className="text-slate-300 mb-2 text-sm">{terminalTask.description}</p>
            
            <div className="bg-black p-4 rounded font-mono text-sm text-green-400 mb-6 border border-slate-800">
              <span className="text-slate-500 mr-2">{terminalTask.os === 'Windows' ? 'PS >' : '$'}</span>
              {terminalTask.command}
            </div>

            <div className="flex gap-3">
              <button 
                onClick={() => { setTerminalTask(null); socket.send(JSON.stringify({type: 'terminal_approval', approved: false})); }}
                className="flex-1 p-2 bg-slate-800 text-white rounded hover:bg-slate-700 transition-colors"
              >
                Deny
              </button>
              <button 
                onClick={() => socket.send(JSON.stringify({type: 'terminal_approval', approved: true, command: terminalTask.command, step_id: terminalTask.step_id, description: terminalTask.description, os: terminalTask.os }))}
                className="flex-1 p-2 bg-amber-600 text-white rounded font-bold hover:bg-amber-500 transition-colors"
              >
                Execute Command
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}