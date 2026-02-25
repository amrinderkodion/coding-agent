import React, { useState } from 'react';
import { 
  History, Play, RotateCcw, Trash2, Edit3, 
  Check, X, ChevronDown, ChevronRight, Clock, Search
} from 'lucide-react';

export default function WorkflowManager({ workflows, onAction, activeProject }) {
  const [expandedId, setExpandedId] = useState(null);
  const [editingStep, setEditingStep] = useState(null);
  const [editValue, setEditValue] = useState("");
  const [filter, setFilter] = useState("all");

  const filteredWorkflows = workflows.filter(wf => {
    if (filter === "all") return true;
    return wf.status === filter;
  });

  const handleEditSave = (stepId) => {
    onAction('update_step', { step_id: stepId, description: editValue });
    setEditingStep(null);
  };

  if (!activeProject) {
    return (
      <div className="flex flex-col items-center justify-center min-h-74/100 text-slate-500 p-8 text-center">
        <Search size={32} className="mb-4 opacity-20" />
        <p className="text-sm italic">Select a project to view workflow history</p>
      </div>
    );
  }

  return (
    <div className="flex flex-col min-h-74/100 bg-slate-900 overflow-hidden">
      {/* Header & Filter */}
      <div className="p-4 border-b border-slate-800 space-y-3">
        <div className="flex items-center gap-2">
          <History size={18} className="text-amber-500" />
          <h2 className="font-semibold text-slate-200">Project History</h2>
        </div>
        
        <div className="flex gap-1 bg-slate-800 p-1 rounded-md">
          {['all', 'completed', 'failed', 'running'].map((s) => (
            <button
              key={s}
              onClick={() => setFilter(s)}
              className={`flex-1 text-[10px] py-1 rounded uppercase font-bold transition-colors ${
                filter === s ? 'bg-slate-700 text-amber-400' : 'text-slate-500 hover:text-slate-300'
              }`}
            >
              {s}
            </button>
          ))}
        </div>
      </div>

      {/* Workflow List */}
      <div className="flex-1 overflow-y-auto p-3 space-y-3">
        {filteredWorkflows.map((wf) => (
          <div key={wf.id} className="bg-slate-800/40 rounded-lg border border-slate-700/50 overflow-hidden">
            <div 
              className="p-3 flex items-center justify-between cursor-pointer hover:bg-slate-700/30"
              onClick={() => setExpandedId(expandedId === wf.id ? null : wf.id)}
            >
              <div className="flex items-center gap-2">
                {expandedId === wf.id ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
                <span className={`text-[11px] font-mono ${
                  wf.status === 'completed' ? 'text-emerald-400' : 
                  wf.status === 'failed' ? 'text-rose-400' : 'text-amber-400'
                }`}>
                  ID-{wf.id}
                </span>
              </div>
              
              <div className="flex items-center gap-1">
                <button 
                  onClick={(e) => { e.stopPropagation(); onAction('restart_workflow', { workflow_id: wf.id }); }}
                  className="p-1.5 hover:bg-slate-700 rounded text-slate-400 hover:text-amber-400"
                >
                  <RotateCcw size={14} />
                </button>
                <button 
                  onClick={(e) => { e.stopPropagation(); onAction('delete_workflow', { workflow_id: wf.id }); }}
                  className="p-1.5 hover:bg-slate-700 rounded text-slate-400 hover:text-rose-400"
                >
                  <Trash2 size={14} />
                </button>
              </div>
            </div>

            {expandedId === wf.id && (
              <div className="px-3 pb-3 space-y-2 pt-2 border-t border-slate-700/30">
                {wf.steps.map((step) => (
                  <div key={step.id} className="group flex gap-3 text-xs pl-2 border-l-2 border-slate-700">
                    <div className="flex-1 py-1">
                      {editingStep === step.id ? (
                        <div className="space-y-2">
                          <textarea 
                            className="w-full bg-slate-900 border border-amber-500/50 rounded p-2 text-slate-200 text-xs"
                            value={editValue}
                            onChange={(e) => setEditValue(e.target.value)}
                          />
                          <div className="flex gap-2 justify-end">
                            <button onClick={() => handleEditSave(step.id)} className="text-emerald-400 hover:bg-emerald-400/10 p-1 rounded"><Check size={14}/></button>
                            <button onClick={() => setEditingStep(null)} className="text-slate-400 hover:bg-slate-400/10 p-1 rounded"><X size={14}/></button>
                          </div>
                        </div>
                      ) : (
                        <div className="flex justify-between items-start">
                          <p className="text-slate-400">{step.description}</p>
                          <button 
                            onClick={() => { setEditingStep(step.id); setEditValue(step.description); }}
                            className="opacity-0 group-hover:opacity-100 p-1 text-slate-500 hover:text-amber-400 transition-opacity"
                          >
                            <Edit3 size={12} />
                          </button>
                        </div>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}