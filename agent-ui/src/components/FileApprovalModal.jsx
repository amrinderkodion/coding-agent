// components/FileApprovalModal.jsx
import React, { useState } from 'react';
import { FileText, Check, X, Code, ArrowRight } from 'lucide-react';

export default function FileApprovalModal({ task, onApprove, onDeny }) {
  const [selectedIndex, setSelectedIndex] = useState(0);

  // DEFENSIVE CHECK: Ensure we have a valid array of files
  // If task.files is the object {"files": [...]}, we extract the inner array
  const filesArray = Array.isArray(task.files) 
    ? task.files 
    : (task.files?.files || []);

  const currentFile = filesArray[selectedIndex];

  if (!currentFile) {
      return (
          <div className="fixed inset-0 bg-black/80 flex items-center justify-center z-[60]">
              <div className="bg-slate-900 p-6 rounded-xl border border-slate-700 text-center">
                  <p className="text-white mb-4">Error loading file preview.</p>
                  <button onClick={onDeny} className="text-blue-400">Close</button>
              </div>
          </div>
      );
  }

  return (
    <div className="fixed inset-0 bg-black/90 backdrop-blur-md flex items-center justify-center p-4 z-[60]">
      <div className="bg-slate-900 border border-slate-700 rounded-2xl w-full max-w-[95vw] h-[90vh] flex flex-col shadow-2xl overflow-hidden">
        
        {/* Header */}
        <div className="p-4 border-b border-slate-800 flex justify-between items-center bg-slate-900">
          <div className="flex items-center gap-4">
            <h3 className="text-xl font-bold text-white flex items-center gap-2">
              <Code className="text-blue-400" /> Review Changes
            </h3>
            <div className="h-6 w-px bg-slate-700" />
            <p className="text-slate-400 text-sm font-mono bg-slate-800 px-2 py-1 rounded">
              {currentFile.path}
            </p>
          </div>
          <div className="flex gap-3">
            <button onClick={onDeny} className="px-4 py-2 text-slate-400 hover:text-white transition-colors">Discard All</button>
            <button onClick={onApprove} className="px-6 py-2 bg-emerald-600 text-white rounded-lg hover:bg-emerald-500 font-bold flex items-center gap-2">
              <Check size={18} /> Apply Edits
            </button>
          </div>
        </div>

        <div className="flex flex-1 overflow-hidden">
          {/* Sidebar */}
          <div className="w-64 border-r border-slate-800 bg-slate-950/50 overflow-y-auto p-2">
            {filesArray.map((file, idx) => (
              <button
                key={idx}
                onClick={() => setSelectedIndex(idx)}
                className={`w-full text-left p-2 rounded mb-1 text-sm truncate ${
                  selectedIndex === idx ? 'bg-blue-600/20 text-blue-400 border border-blue-500/30' : 'text-slate-500 hover:bg-slate-800'
                }`}
              >
                {(file.path || file.filename || 'Unknown').split('/').pop()}
              </button>
            ))}
          </div>

          {/* Diff Content */}
          <div className="flex-1 flex flex-col overflow-hidden">
            {/* AI Summary Section */}
            <div className="p-3 bg-slate-800/50 border-b border-slate-700 text-sm text-slate-300 italic">
              " {currentFile.summary} "
            </div>

            {/* Split View */}
            <div className="flex flex-1 overflow-hidden">
              {/* Original Code */}
              <div className="flex-1 flex flex-col border-r border-slate-800 bg-slate-950">
                <div className="p-2 text-[10px] uppercase tracking-widest text-red-500 font-bold bg-red-500/5 border-b border-red-500/10">Original</div>
                <pre className="flex-1 p-4 text-xs font-mono text-slate-500 overflow-auto whitespace-pre-wrap leading-5 bg-red-950/5">
                  {currentFile.original_code || "// File is new"}
                </pre>
              </div>

              {/* Proposed Code */}
              <div className="flex-1 flex flex-col bg-slate-950">
                <div className="p-2 text-[10px] uppercase tracking-widest text-emerald-500 font-bold bg-emerald-500/5 border-b border-emerald-500/10">Proposed</div>
                <pre className="flex-1 p-4 text-xs font-mono text-emerald-50 text-slate-200 overflow-auto whitespace-pre-wrap leading-5 bg-emerald-950/5">
                  {currentFile.code || currentFile.content}
                </pre>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}