import React, { useState, useEffect } from 'react';
import ReactDiffViewer from 'react-diff-viewer-continued';
import { Folder, Settings, Play, Trash2, Check, X } from 'lucide-react';

export default function App() {
  const [socket, setSocket] = useState(null);
  const [projects, setProjects] = useState([]);
  const [currentPlan, setCurrentPlan] = useState(null);
  const [logs, setLogs] = useState([]);
  const [prompt, setPrompt] = useState("");
  const [showSettings, setShowSettings] = useState(false);
  const [config, setConfig] = useState({ name: "", path: "" });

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
    };
    setSocket(ws);
    return () => ws.close();
  }, []);

  const sendCommand = () => {
    socket.send(JSON.stringify({ type: "command", prompt }));
    setLogs(p => [...p, { text: prompt, type: 'user' }]);
    setPrompt("");
  };

  const handleAction = (type, payload) => socket.send(JSON.stringify({ type, ...payload }));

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
              <button onClick={() => handleAction("switch_project", { name: p.name, path: p.path })} className="text-sm truncate flex-1 text-left">{p.name}</button>
              <button onClick={() => handleAction("delete_project", { id: p.id })} className="text-red-500 opacity-0 group-hover:opacity-100 p-1"><Trash2 size={14}/></button>
            </div>
          ))}
        </div>
      </aside>

      {/* MAIN CONTENT */}
      <main className="flex-1 flex flex-col relative">
        {currentPlan ? (
          <div className="flex-1 flex flex-col bg-slate-900">
            <div className="p-4 border-b border-slate-800 flex justify-between items-center bg-slate-950">
              {/* App.jsx - Line 61 area */}
              <span className="text-sm font-mono text-blue-400">
                Reviewing: {typeof currentPlan.files[0] === 'string' ? currentPlan.files[0] : "New File"}
              </span>
              <div className="flex gap-2">
                <button onClick={() => { handleAction("approval", { approved: false }); setCurrentPlan(null); }} className="bg-slate-800 px-4 py-1 rounded text-sm flex items-center gap-1"><X size={14}/> Reject</button>
                <button onClick={() => handleAction("approval", { approved: true })} className="bg-blue-600 px-4 py-1 rounded text-sm font-bold flex items-center gap-1"><Check size={14}/> Apply</button>
              </div>
            </div>
            <div className="flex-1 overflow-auto text-xs">
              <ReactDiffViewer oldValue={currentPlan.oldCode} newValue={currentPlan.newCode} splitView useDarkTheme />
            </div>
          </div>
        ) : (
          <>
            <div className="flex-1 p-6 overflow-y-auto space-y-4">
              {logs.map((log, i) => (
                <div key={i} className={`p-3 rounded-lg max-w-2xl ${log.type === 'user' ? 'bg-blue-600/10 border border-blue-500/20 ml-auto' : 'bg-slate-900 border border-slate-800'}`}>
                  {log.text}
                </div>
              ))}
            </div>
            <div className="p-4 bg-slate-950 border-t border-slate-800">
              <div className="flex gap-2 max-w-4xl mx-auto">
                <input value={prompt} onChange={e => setPrompt(e.target.value)} onKeyDown={e => e.key === 'Enter' && sendCommand()} className="flex-1 bg-slate-900 border border-slate-700 p-3 rounded-lg focus:outline-none focus:border-blue-500" placeholder="Type a task (e.g. 'Add a login route')..." />
                <button onClick={sendCommand} className="bg-blue-600 p-3 rounded-lg hover:bg-blue-500 transition-colors"><Play size={20}/></button>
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
    </div>
  );
}