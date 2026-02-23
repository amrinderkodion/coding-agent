import { Folder, Trash2, Plus, Settings } from 'lucide-react';

export default function ProjectSidebar({ 
  projects = [], 
  activeProject, 
  onSwitch, 
  onDelete, 
  onOpenSettings 
}) {
  return (
    <div className="w-64 bg-slate-900 border-r border-slate-800 flex flex-col h-full">
      <div className="p-4 border-b border-slate-800 flex justify-between items-center">
        <h2 className="text-white font-bold flex items-center gap-2">
          <Settings size={18} className="text-slate-400" /> Projects
        </h2>
        <button 
          onClick={onOpenSettings}
          className="p-1 hover:bg-slate-800 rounded text-slate-400 hover:text-white"
        >
          <Plus size={20} />
        </button>
      </div>

      <div className="flex-1 overflow-y-auto p-2 space-y-1">
        {projects.map((proj) => (
          <div 
            key={proj.id}
            onClick={() => onSwitch(proj)}
            className={`group flex items-center justify-between p-2 rounded cursor-pointer transition-colors ${
              activeProject?.id === proj.id ? 'bg-amber-600/20 text-amber-400' : 'text-slate-400 hover:bg-slate-800 hover:text-slate-200'
            }`}
          >
            <div className="flex items-center gap-2 truncate">
              <Folder size={16} />
              <span className="text-sm truncate">{proj.name}</span>
            </div>
            <button 
              onClick={(e) => { e.stopPropagation(); onDelete(proj.id); }}
              className="opacity-0 group-hover:opacity-100 p-1 hover:text-red-400 transition-opacity"
            >
              <Trash2 size={14} />
            </button>
          </div>
        ))}
      </div>
    </div>
  );
}