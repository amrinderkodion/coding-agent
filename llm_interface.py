import os
import json
import requests
from google import genai
from google.genai import types
from dotenv import load_dotenv

load_dotenv()

class LLMManager:
    def __init__(self):
        # Clients
        self.gemini_client = genai.Client(api_key=os.getenv("GOOGLE_API_KEY"))
        self.openrouter_key = os.getenv("OPENROUTER_API_KEY")

        # State
        self.provider = "gemini" # Default
        self.models = {
            "gemini": "gemini-2.5-flash",
            "openrouter": "arcee-ai/trinity-large-preview:free"
        }

    def _format_history(self, history):
        """Converts list of messages into a readable text block."""
        if not history:
            return "No previous conversation."
        return "\n".join([f"{msg['role'].upper()}: {msg['content']}" for msg in history])

    def _call_openrouter(self, content_parts, use_reasoning=True, is_json=False):
        if not self.openrouter_key:
            return json.dumps({"type": "error", "message": "OpenRouter API Key is missing from .env"})

        url = "https://openrouter.ai/api/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.openrouter_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "http://localhost:3000", # MANDATORY for OpenRouter
            "X-Title": "Local Code Agent"           # MANDATORY for OpenRouter
        }
        
        # content_parts can now be a string OR a list (for images)
        payload = {
            "model": self.models["openrouter"],
            "messages": [{"role": "user", "content": content_parts}],
            "reasoning": {"enabled": use_reasoning}
        }
        if is_json:
            payload["response_format"] = {"type": "json_object"}

        response = requests.post(url, headers=headers, data=json.dumps(payload))
        res_json = response.json()
        # Return content (OpenRouter usually puts JSON in the 'content' string)
        return res_json['choices'][0]['message'].get('content', "")

    def generate_summary(self, file_content):
        prompt = f"Provide a concise technical summary of this code:\n{file_content}"
        if self.provider == "gemini":
            res = self.gemini_client.models.generate_content(model=self.models["gemini"], contents=prompt)
            return res.text
        return self._call_openrouter(prompt, use_reasoning=False)

    def plan_task(self, task, context_summary, history=[], images=[]):
        history_text = self._format_history(history)
        
        # Updated Prompt: Ask the model to DECIDE between Chat or Edit
        prompt = f"""
        HISTORY:
        {history_text}
        
        TASK: {task}
        
        PROJECT CONTEXT:
        {context_summary}
        
        DECISION TIME:
        1. If the user is asking a question or explanation, return:
           {{ "action": "chat", "response": "Your answer here (markdown supported)" }}
           
        2. If the user wants to modify, create, or delete code, return:
           {{ "action": "edit", "files": ["path/to/file1.py", "path/to/file2.js"] }}

        3. If it requires a terminal command (installing libs, running tests, etc.):
           {{ "action": "terminal", "command": "npm install lucide-react", "description": "Installing icons library" }}
           
        Return ONLY valid JSON.
        """

        if self.provider == "gemini":
            # Google specific Part formatting
            contents = [prompt]
            for img_base64 in images:
                contents.append(types.Part.from_bytes(
                    data=img_base64,
                    mime_type='image/png'
                ))
            
            res = self.gemini_client.models.generate_content(
                model=self.models["gemini"], 
                contents=contents,
                config=types.GenerateContentConfig(response_mime_type='application/json')
            )
            return res.text
        else:
            content_parts = [{"type": "text", "text": prompt}]
            for img_base64 in images:
                content_parts.append({
                    "type": "image_url",
                    "image_url": {"url": f"data:image/png;base64,{img_base64}"}
                })
            return self._call_openrouter(content_parts, use_reasoning=True, is_json=True)

    def generate_code(self, task, file_contexts, history=[], images=[]):
        # INJECT HISTORY HERE
        history_text = self._format_history(history)
        
        prompt = f"""
        HISTORY OF CONVERSATION:
        {history_text}
        
        CURRENT TASK: {task}
        
        FILE CONTEXTS:
        {file_contexts}
        
        Return JSON: {{'files': [{{'filename': '...', 'content': '...'}}]}}
        """
        # print(prompt)
        if self.provider == "gemini":
            contents = [prompt]
            for img_base64 in images:
                contents.append(types.Part.from_bytes(
                    data=img_base64,
                    mime_type='image/png'
                ))
            
            res = self.gemini_client.models.generate_content(
                model=self.models["gemini"], 
                contents=contents,
                config=types.GenerateContentConfig(response_mime_type='application/json')
            )
            return res.text
        content_parts = [{"type": "text", "text": prompt}]
        for img_base64 in images:
            content_parts.append({
                "type": "image_url",
                "image_url": {"url": f"data:image/png;base64,{img_base64}"}
            })
        return self._call_openrouter(content_parts, use_reasoning=True, is_json=True)