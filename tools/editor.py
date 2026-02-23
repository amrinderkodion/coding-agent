# tools/editor_tool.py
import os

async def apply_code_edits(root_path, solution_data):
    """
    Takes the JSON from the LLM and writes the files to disk.
    solution_data format: {"files": [{"filename": "...", "content": "..."}]}
    """
    results = []
    files = solution_data.get("files", [])
    
    for file_info in files:
        filename = file_info.get("filename")
        content = file_info.get("content")
        
        if not filename or content is None:
            continue
            
        # Join root path with filename safely
        file_path = os.path.join(root_path, filename)
        
        # Create directories if they don't exist
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(content)
            results.append(f"✅ Updated {filename}")
        except Exception as e:
            results.append(f"❌ Failed to update {filename}: {str(e)}")
            
    return "\n".join(results)