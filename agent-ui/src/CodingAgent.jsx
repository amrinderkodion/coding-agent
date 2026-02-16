import React, { useState } from 'react';
import { Terminal, FileCode, Play, ShieldCheck, Database, Zap } from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';

const CodingAgentUI = () => {
  const [messages, setMessages] = useState([]);
  const [isThinking, setIsThinking] = useState(false);

  // Mock task execution
  const handleSendCommand = (e) => {
    e.preventDefault();
    setIsThinking(true);
    // Add logic to call your Python backend here
  };

  return (
    <div className="flex h-screen bg-[#0d1117] text-slate-300 font-sans selection:bg-blue-500/30">
      
      {/* SIDEBAR: File Explorer & Database Status */}
      <aside className="w-64 border-r border-slate-800 bg-[#161b22] flex flex-col">
        <div className="p-4 border-b border-slate-800 flex items-center gap-2 font-bold text-white">
          <Database size={18} className="text-blue-400" />
          <span>Postgres Context</span>
        </div>
        <div className="flex-1 overflow-y-auto p-2 space-y-1">
          <FileItem name="agent.py" status="Summarized" color="bg-green-500" />
          <FileItem name="llm_interface.py" status="Summarized" color="bg-green-500" />
          <FileItem name="database.py" status="Dirty" color="bg-yellow-500" />
        </div>
      </aside>

      {/* MAIN WORKSPACE: Code & Chat */}
      <main className="flex-1 flex flex-col">
        
        {/* TOP NAV: Model Control */}
        <header className="h-14 border-b border-slate-800 flex items-center justify-between px-6 bg-[#0d1117]">
          <div className="flex items-center gap-4">
            <span className="flex items-center gap-2 text-xs font-mono bg-blue-500/10 text-blue-400 px-2 py-1 rounded border border-blue-500/20">
              <Zap size={14} /> Gemini 2.5 Flash
            </span>
            <span className="flex items-center gap-2 text-xs font-mono bg-purple-500/10 text-purple-400 px-2 py-1 rounded border border-purple-500/20">
              <ShieldCheck size={14} /> Gemini 2.5 Pro
            </span>
          </div>
          <button className="bg-blue-600 hover:bg-blue-500 text-white px-4 py-1.5 rounded-md text-sm font-medium flex items-center gap-2 transition-all">
            <Play size={14} /> Run Sync
          </button>
        </header>

        {/* CHAT / COMMAND AREA */}
        <div className="flex-1 overflow-y-auto p-6 space-y-4">
          <AnimatePresence>
            {isThinking && (
              <motion.div 
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                className="bg-slate-800/40 p-4 rounded-lg border border-slate-700 flex items-center gap-3"
              >
                <div className="animate-spin text-blue-400"><Terminal size={20} /></div>
                <p className="text-sm">Architect is planning file modifications...</p>
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        {/* INPUT BAR */}
        <footer className="p-4 bg-[#161b22] border-t border-slate-800">
          <form onSubmit={handleSendCommand} className="max-w-4xl mx-auto flex gap-3">
            <input 
              type="text" 
              placeholder="E.g., 'Refactor database.py to use async connection pools'"
              className="flex-1 bg-[#0d1117] border border-slate-700 rounded-lg px-4 py-3 focus:outline-none focus:ring-2 focus:ring-blue-500/50 transition-all text-sm"
            />
            <button className="bg-white text-black px-6 py-2 rounded-lg font-bold hover:bg-slate-200 transition-colors">
              Execute
            </button>
          </form>
        </footer>
      </main>
    </div>
  );
};

const FileItem = ({ name, status, color }) => (
  <div className="flex items-center justify-between p-2 hover:bg-slate-800 rounded group cursor-pointer">
    <div className="flex items-center gap-2 truncate">
      <FileCode size={16} className="text-slate-500" />
      <span className="text-sm truncate">{name}</span>
    </div>
    <div className={`w-2 h-2 rounded-full ${color} opacity-80`} title={status} />
  </div>
);

export default CodingAgentUI;