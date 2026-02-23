# tools/terminal_tool.py
import subprocess
import platform

async def run_command(command: str):
    """Executes a shell command and returns the output/error."""
    try:
        # Use shell=True for complex commands, but be careful with sanitization
        result = subprocess.run(
            command, 
            shell=True, 
            capture_output=True, 
            text=True, 
            timeout=300
        )
        if result.returncode == 0:
            return {"success": True, "output": result.stdout}
        else:
            return {"success": False, "output": result.stderr}
    except Exception as e:
        return {"success": False, "output": str(e)}