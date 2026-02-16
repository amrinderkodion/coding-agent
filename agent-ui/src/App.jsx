// App.js
import React, { useState, useEffect, useRef } from 'react';
import { Terminal, Cpu, Check, X, Code2, Database } from 'lucide-react';
import ReactDiffViewer from 'react-diff-viewer-continued';

export default function AgentDashboard() {
  const [socket, setSocket] = useState(null);
  const [logs, setLogs] = useState([]);
  const [input, setInput] = useState("");
  const [currentPlan, setCurrentPlan] = useState(null);
  
  // Connect to WebSocket on load
  // App.jsx (Inside your useEffect)
  useEffect(() => {
    const ws = new WebSocket("ws://localhost:8000/ws/agent");

    ws.onmessage = (event) => {
      const data = JSON.parse(event.data);

      // 1. Handle Status Logs
      if (data.type === "status") {
        setLogs((prev) => [...prev, { type: 'bot', text: data.message }]);
      }

      // 2. Handle the "Plan Approval" (This is what you're missing!)
      if (data.type === "plan_approval") {
        setCurrentPlan({
          files: data.files,
          message: data.message,
          oldCode: "// Original code will appear here", 
          newCode: "// AI's suggested code will appear here"
        });
        setLogs((prev) => [...prev, { type: 'bot', text: "✋ Waiting for your approval..." }]);
      }

      // 3. Handle Success
      if (data.type === "success") {
        setLogs((prev) => [...prev, { type: 'bot', text: data.message }]);
        setCurrentPlan(null); // Clear the diff view
      }
    };

    setSocket(ws);
    return () => ws.close();
  }, []);

  const sendCommand = () => {
    if (!socket || !input) return;
    setLogs(prev => [...prev, { type: 'user', text: input }]);
    socket.send(JSON.stringify({ type: 'command', prompt: input }));
    setInput("");
  };

  const approvePlan = (confirmed) => {
    if (socket && socket.readyState === WebSocket.OPEN) {
      // This MUST match the json.loads(approval_msg).get("approved") in server.py
      socket.send(JSON.stringify({ approved: confirmed }));
      
      if (confirmed) {
        setLogs(prev => [...prev, { type: 'user', text: "🚀 Applying changes..." }]);
      } else {
        setLogs(prev => [...prev, { type: 'user', text: "❌ Plan rejected." }]);
        setCurrentPlan(null);
      }
    }
  };

  return (
    <div className="h-screen bg-slate-950 text-slate-200 flex flex-col font-sans">
      {/* Top Header */}
      <header className="p-4 border-b border-slate-800 flex justify-between bg-slate-900/50 backdrop-blur-md">
        <div className="flex items-center gap-3">
          <div className="p-2 bg-blue-600 rounded-lg"><Cpu size={20} color="white"/></div>
          <h1 className="font-bold text-xl tracking-tight">Gemini Orchestrator</h1>
        </div>
        <div className="flex gap-2">
            <span className="text-xs border border-slate-700 px-2 py-1 rounded text-slate-400 flex items-center gap-1">
                <Database size={12}/> Postgres: Active
            </span>
        </div>
      </header>

      <main className="flex-1 flex overflow-hidden">
        {/* Left: Chat & Logs */}
        <section className="w-1/3 border-r border-slate-800 flex flex-col bg-slate-900/20">
          <div className="flex-1 overflow-y-auto p-4 space-y-3">
            {/* Add this to your logs mapping logic */}
            {logs.map((log, i) => (
                <div key={i} className={`p-2 ${log.type === 'bot' ? 'text-blue-400' : 'text-slate-300'}`}>
                    {log.type === 'bot' && <span className="animate-pulse mr-2">●</span>}
                    {log.text}
                </div>
            ))}
          </div>

          <div className="p-4 bg-slate-900 border-t border-slate-800">
            <div className="flex gap-2 bg-slate-950 border border-slate-700 rounded-xl p-2 focus-within:border-blue-500 transition-all">
              <input 
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && sendCommand()}
                placeholder="Ask your agent to code..."
                className="flex-1 bg-transparent p-2 outline-none text-sm"
              />
              <button onClick={sendCommand} className="bg-blue-600 hover:bg-blue-500 px-4 py-2 rounded-lg font-bold text-xs transition-colors">
                SEND
              </button>
            </div>
          </div>
        </section>

        {/* Right: Plan Approval & Diff View */}
        <section className="flex-1 flex flex-col bg-[#0d1117]">
          {currentPlan ? (
            <div className="flex flex-col h-full">
              <div className="p-4 bg-blue-900/10 border-b border-blue-500/20 flex justify-between items-center">
                <div>
                    <h2 className="text-blue-400 font-bold flex items-center gap-2 italic">
                        <Terminal size={16}/> Execution Plan Generated
                    </h2>
                    <p className="text-xs text-slate-500 mt-1">Files to modify: {currentPlan.files.join(", ")}</p>
                </div>
                <div className="flex gap-3">
                  <button onClick={() => approvePlan(false)} className="flex items-center gap-2 px-4 py-2 rounded-lg bg-red-900/20 border border-red-500/50 text-red-400 hover:bg-red-900/40 transition-all text-xs">
                    <X size={14}/> Reject
                  </button>
                  <button onClick={() => approvePlan(true)} className="flex items-center gap-2 px-4 py-2 rounded-lg bg-green-600 hover:bg-green-500 text-white shadow-lg shadow-green-900/20 transition-all text-xs font-bold">
                    <Check size={14}/> Apply Changes
                  </button>
                </div>
              </div>
              <div className="flex-1 overflow-auto bg-[#0d1117] diff-container">
                <ReactDiffViewer 
                    oldValue={currentPlan.oldCode} 
                    newValue={currentPlan.newCode} 
                    splitView={true} 
                    useDarkTheme={true}
                />
              </div>
            </div>
          ) : (
            <div className="flex-1 flex flex-col items-center justify-center text-slate-600 opacity-50">
                <Code2 size={64} className="mb-4 stroke-1"/>
                <p className="font-mono text-sm">Idle - Waiting for Task</p>
            </div>
          )}
        </section>
      </main>
    </div>
  );
}