import { useEffect, useState, useRef } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { Paperclip, X, Send, User, Bot, Copy, Check } from 'lucide-react';

export default function ChatInterface({ 
  logs, 
  prompt, 
  setPrompt, 
  attachments, 
  setAttachments, 
  onSend, 
  fileInputRef 
}) {
  const scrollRef = useRef(null);
  const [copiedIndex, setCopiedIndex] = useState(null);
  // Auto-scroll logic
  useEffect(() => {
    scrollRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [logs]);

  const handleCopy = (text, index) => {
    navigator.clipboard.writeText(text);
    setCopiedIndex(index); // Fixed: changed from setCopiedId to setCopiedIndex
    setTimeout(() => setCopiedIndex(null), 2000);
  };

  // ChatInterface.jsx
  const handleFileChange = (e) => {
    const files = Array.from(e.target.files);
    files.forEach(file => {
      const reader = new FileReader();
      const isImage = file.type.startsWith('image/');

      reader.onloadend = () => {
        const fileData = {
          name: file.name,
          type: file.type,
          // If image, use base64. If code, use raw text.
          content: isImage ? reader.result.split(',')[1] : reader.result,
          isImage: isImage
        };
        setAttachments(prev => [...prev, fileData]);
      };

      if (isImage) {
        reader.readAsDataURL(file);
      } else {
        reader.readAsText(file); // This reads the actual code text
      }
    });
  };

  return (
    <div className="flex flex-col h-full bg-slate-950">
      {/* Messages Area */}
      <div className="flex-1 overflow-y-auto p-4 space-y-6">
        {logs.map((log, i) => {
          
          // 1. Get the message text (check both 'content' and 'text' keys)
          const messageContent = log.content || log.text;

          // 2. If it's empty, don't render anything
          if (!messageContent || messageContent.trim() === "") return null;

          return (
            <div key={i} className={`flex gap-4 ${log.role === 'user' ? 'justify-end' : 'justify-start'}`}>
              <div className={`flex max-w-[85%] gap-3 ${log.role === 'user' ? 'flex-row-reverse' : 'flex-row'}`}>
                <div className={`w-8 h-8 rounded-full flex items-center justify-center shrink-0 ${
                  log.role === 'user' ? 'bg-amber-600' : 'bg-slate-800 border border-slate-700'
                }`}>
                  {log.role === 'user' ? <User size={16} /> : <Bot size={16} className="text-amber-400" />}
                </div>
                
                <div className={`relative ps-2 pe-10 py-0.5 rounded-2xl shadow-sm ${
                  log.role === 'user' ? 'bg-amber-600 text-white' : 'bg-slate-900 border border-slate-800 text-slate-200'
                }`}>
                  <button 
                    onClick={() => handleCopy(messageContent, i)}
                    className="absolute right-2 p-1 mt-px rounded-md bg-slate-800 hover:bg-slate-700 text-slate-400 border border-slate-700 transition-colors"
                    title="Copy message"
                  >
                    {copiedIndex === i ? (
                      <Check size={14} className="text-green-400" />
                    ) : (
                      <Copy size={14} />
                    )}
                  </button>
                  <div className="prose prose-invert max-w-none">
                    <ReactMarkdown remarkPlugins={[remarkGfm]}>
                      {messageContent}
                    </ReactMarkdown>
                  </div>
                </div>
              </div>
            </div>
          );
        })}
        <div ref={scrollRef} />
      </div>

      {/* Input Area */}
      <div className="p-4 bg-slate-900 border-t border-slate-800">
        {attachments.length > 0 && (
          <div className="flex gap-2 mb-3 overflow-x-auto pb-2">
            {attachments.map((file, idx) => (
              <div key={idx} className="relative shrink-0">
                {file.isImage ? (
                  <img 
                    src={`data:${file.type};base64,${file.content}`} 
                    className="h-16 w-16 object-cover rounded border border-slate-700" 
                    alt={file.name} 
                  />
                ) : (
                  <div className="h-16 w-16 flex flex-col items-center justify-center bg-slate-800 rounded border border-slate-700 text-[10px] text-slate-400 p-1">
                    <Paperclip size={16} className="mb-1 text-amber-500" />
                    <span className="truncate w-full text-center">{file.name}</span>
                  </div>
                )}
                <button 
                  onClick={() => setAttachments(prev => prev.filter((_, i) => i !== idx))}
                  className="absolute -top-2 -right-2 bg-red-500 rounded-full p-0.5 text-white"
                >
                  <X size={12} />
                </button>
              </div>
            ))}
          </div>
        )}

        <div className="relative flex items-end gap-2 bg-slate-800 rounded-xl border border-slate-700 p-2 focus-within:border-amber-500/50 transition-colors">
          <button 
            onClick={() => fileInputRef.current?.click()}
            className="p-2 text-slate-400 hover:text-amber-400 transition-colors"
          >
            <Paperclip size={20} />
          </button>
          
          <input 
            type="file" 
            ref={fileInputRef} 
            onChange={handleFileChange} 
            multiple 
            accept="*/*" 
            className="hidden" 
          />

          <textarea 
            rows="1"
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); onSend(); }}}
            placeholder="What should we build today?"
            className="flex-1 px-2 bg-transparent border-none focus:ring-0 text-sm py-2 resize-none max-h-32"
          />

          <button 
            onClick={onSend}
            disabled={!prompt.trim()}
            className="p-2 bg-amber-600 text-white rounded-lg hover:bg-amber-500 disabled:opacity-50 disabled:hover:bg-amber-600 transition-colors"
          >
            <Send size={18} />
          </button>
        </div>
      </div>
    </div>
  );
}