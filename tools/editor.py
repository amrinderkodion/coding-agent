# tools/editor.py
import os

async def apply_code_edits(root_path, solution_data):
    """
    Takes the data from the LLM or Database and writes files to disk.
    Handles both:
    1. Direct list: [{"path": "...", "code": "..."}]
    2. Legacy dict: {"files": [{"filename": "...", "content": "..."}]}
    """
    results = []
    
    # 1. Identify the list of files
    if isinstance(solution_data, list):
        files = solution_data
    elif isinstance(solution_data, dict):
        files = solution_data.get("files", [])
    else:
        return "❌ Error: Invalid data format passed to editor."

    for file_info in files:
        # 2. Support both key naming conventions
        filename = file_info.get("path") or file_info.get("filename")
        content = file_info.get("code") or file_info.get("content")
        
        if not filename or content is None:
            continue
            
        # Join root path with filename safely
        file_path = os.path.join(root_path, filename)
        
        # Create directories if they don't exist
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(content)
            results.append(f"✅ {filename}")
        except Exception as e:
            results.append(f"❌ {filename}: {str(e)}")
            
    return "Applied: " + ", ".join(results) if results else "No changes applied."