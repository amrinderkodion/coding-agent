# tools/terminal.py
import asyncio
import os

class TerminalSession:
    async def run_command_stream(self, command, cwd, websocket):
        try:
            await websocket.send_json({
                "type": "terminal_output", 
                "data": f"\n$ {command}\n",
                "is_command": True
            })

            # Check if directory exists before running
            if not os.path.exists(cwd):
                return f"Error: Directory {cwd} does not exist."

            process = await asyncio.create_subprocess_shell(
                command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=cwd,
                # Use os.setpgrp for Linux/Mac to handle process groups
                preexec_fn=os.setpgrp if hasattr(os, 'setpgrp') else None
            )

            output_buffer = []

            async def read_stream(stream):
                async for line in stream:
                    decoded = line.decode('utf-8', errors='replace').rstrip()
                    output_buffer.append(decoded)
                    await websocket.send_json({
                        "type": "terminal_output", 
                        "data": decoded
                    })

            is_long_running = any(k in command for k in ["dev", "start", "serve", "watch", "npm run"])

            if is_long_running:
                asyncio.create_task(read_stream(process.stdout))
                asyncio.create_task(read_stream(process.stderr))
                await asyncio.sleep(5)
                if process.returncode is None:
                    return "Server started successfully and is running in background."
                else:
                    return f"Server exited immediately with code {process.returncode}"
            else:
                await asyncio.gather(read_stream(process.stdout), read_stream(process.stderr))
                await process.wait()
                return "\n".join(output_buffer[-50:])
        
        except Exception as e:
            return f"Terminal Error: {str(e)}"