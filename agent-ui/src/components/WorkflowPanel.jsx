// components/WorkflowPanel.jsx
import { useState } from 'react';
import { Play, Square, CheckCircle2, Circle, Edit2, Check, Trash2, Search } from 'lucide-react'; // Add Trash2


export default function WorkflowPanel({ workflow, onRetry, onApprove, onStop, onUpdateStep, onDeleteStep}) {
  const [editingStepId, setEditingStepId] = useState(null);
  const [editValue, setEditValue] = useState("");

  const saveEdit = (stepId) => {
    onUpdateStep(stepId, editValue);
    setEditingStepId(null);
  };

  if (!workflow) return (
    <div className="flex items-center justify-center text-center text-slate-500 flex-col min-h-74/100 space-y-4">
      <Search size={32} className="mb-4 opacity-20" />
      <p className="text-sm italic">Select a workflow to view steps</p>
    </div>
  )

  return (
    <div className="flex flex-col min-h-74/100 space-y-4">
      <div className="flex items-center justify-between border-b border-slate-800 pb-4">
        <h3 className="text-xs font-bold text-slate-400 uppercase tracking-widest">Plan</h3>
        
        {/* ACTION BUTTONS */}
        {workflow.status === 'needs_approval' && (
          <button onClick={() => onApprove(workflow.id)} className="bg-green-600 hover:bg-green-500 text-white px-3 py-1 rounded text-[10px] font-bold">
            APPROVE & START
          </button>
        )}

        {workflow.status === 'running' && (
          <button 
            onClick={() => onStop(workflow.id)}
            className="flex items-center gap-2 bg-red-600/20 hover:bg-red-600 text-red-500 hover:text-white px-3 py-1 rounded-md text-xs font-bold transition-all"
          >
            <Square size={14} /> STOP
          </button>
        )}
      </div>

      {/* STEPS LIST */}
      <div className="space-y-4">
        {workflow.steps.map((step) => (
          <div key={step.id} className="flex gap-3 group">
            <div className="mt-1">
              {step.status === 'completed' ? <CheckCircle2 size={16} className="text-green-500" /> : <Circle size={16} className="text-slate-700" />}
            </div>
            
            <div className="flex-1">
              {editingStepId === step.id ? (
                <div className="flex gap-2">
                  <input 
                    className="flex-1 bg-slate-800 border border-amber-500/50 rounded px-2 py-1 text-xs text-white outline-none"
                    value={editValue}
                    onChange={(e) => setEditValue(e.target.value)}
                    autoFocus
                  />
                  <button onClick={() => saveEdit(step.id)} className="text-green-500"><Check size={16} /></button>
                </div>
              ) : (
                <div className="flex justify-between items-start group">
                  <p className="text-xs text-slate-300 leading-relaxed">{step.description}</p>
                  {workflow.status === 'needs_approval' && (
                    <div className="flex gap-2 opacity-0 group-hover:opacity-100 transition-opacity">
                      <button 
                        onClick={() => { setEditingStepId(step.id); setEditValue(step.description); }}
                        className="opacity-0 group-hover:opacity-100 text-slate-500 hover:text-amber-500 transition-opacity"
                      >
                        <Edit2 size={12} />
                      </button>
                      <button 
                        onClick={() => onDeleteStep(step.id)} // <--- Add this
                        className="text-slate-500 hover:text-red-500"
                      >
                        <Trash2 size={12} />
                      </button>
                    </div>
                  )}
                </div>
              )}
              {step.status === 'failed' && (
                <button 
                  onClick={() => onRetry(workflow.id)}
                  className="mt-2 text-[10px] flex items-center gap-1 text-amber-500 hover:text-amber-400 font-bold"
                >
                  <Play size={10} /> RETRY STEP
                </button>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}