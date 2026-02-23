import { Terminal } from 'lucide-react';

export default function TerminalPermissionModal({ task, onApprove, onDeny }) {
  if (!task) return null;

  return (
    <div className="fixed inset-0 bg-black/80 backdrop-blur-sm flex items-center justify-center z-50 p-4">
      <div className="bg-slate-900 border border-slate-700 p-6 rounded-xl w-full max-w-lg shadow-2xl">
        <div className="flex items-center gap-2 mb-4 text-amber-400">
          <Terminal size={20} />
          <h3 className="text-lg font-bold">Terminal Permission</h3>
        </div>
        
        <p className="text-slate-300 mb-2 text-sm italic">{task.description}</p>
        
        <div className="bg-black p-4 rounded font-mono text-sm text-green-400 mb-6 border border-slate-800 overflow-x-auto">
          <span className="text-slate-500 mr-2">{task.os === 'Windows' ? 'PS >' : '$'}</span>
          {task.command}
        </div>

        <div className="flex gap-3">
          <button 
            onClick={onDeny}
            className="flex-1 p-2 bg-slate-800 text-white rounded hover:bg-slate-700 transition-colors"
          >
            Deny
          </button>
          <button 
            onClick={onApprove}
            className="flex-1 p-2 bg-amber-600 text-white rounded font-bold hover:bg-amber-500 transition-colors"
          >
            Execute Command
          </button>
        </div>
      </div>
    </div>
  );
}