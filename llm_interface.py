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
    
    def _clean_json(self, text):
        """Removes markdown code blocks (```json ... ```) if the LLM includes them."""
        text = text.strip()
        if text.startswith("```"):
            # Remove start backticks
            text = text.split("```", 1)[-1]
            if text.startswith("json"):
                text = text[4:]
            # Remove end backticks
            text = text.rsplit("```", 1)[0]
        return text.strip()

    def plan_task(self, task, context_summary, history=[], images=[]):
        history_text = self._format_history(history)
        
        prompt = f"""
        HISTORY OF CONVERSATION:
        {history_text}
        
        CURRENT TASK: {task}
        
        PROJECT CONTEXT:
        {context_summary}
        
        You are an autonomous AI developer. Your job is to break the CURRENT TASK down into a sequential list of concrete steps.
        
        RULES:
        1. 'action_type' MUST be either "edit" (to modify/create code) or "terminal" (to run commands).
        2. 'target' MUST be the file path (for 'edit') or the shell command (for 'terminal').
        3. Do NOT provide the actual code yet. Just the plan.
        
        Return ONLY valid JSON matching this exact structure:
        {{
            "plan": "A brief summary of your overall strategy.",
            "steps": [
                {{
                    "order": 1,
                    "action_type": "terminal",
                    "target": "npm install axios",
                    "description": "Install HTTP client library"
                }},
                {{
                    "order": 2,
                    "action_type": "edit",
                    "target": "src/App.jsx",
                    "description": "Import axios and create the fetch function"
                }}
            ]
        }}
        """
        try:
            if self.provider == "gemini":
                contents = [prompt]
                for img in images:
                    contents.append(types.Part.from_bytes(data=img, mime_type='image/png'))
                
                res = self.gemini_client.models.generate_content(
                    model=self.models["gemini"], 
                    contents=contents,
                    config=types.GenerateContentConfig(response_mime_type='application/json')
                )
                raw_text = res.text
            else:
                # OpenRouter Logic
                content_parts = [{"type": "text", "text": prompt}]
                for img in images:
                    content_parts.append({"type": "image_url", "image_url": {"url": f"data:image/png;base64,{img}"}})
                raw_text = self._call_openrouter(content_parts, use_reasoning=True, is_json=True)

            return self._clean_json(raw_text)
        except Exception as e:
            print(f"❌ LLM Planning Error: {e}")
            # Return a 'safe' failure plan so server.py doesn't crash on json.loads()
            return json.dumps({
                "plan": "Error generating plan",
                "steps": [{"order": 1, "action_type": "chat", "target": "error", "description": f"Failed to plan: {str(e)}"}]
            })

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
        try:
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
                raw_text = res.text
            else:
                content_parts = [{"type": "text", "text": prompt}]
                for img_base64 in images:
                    content_parts.append({
                        "type": "image_url",
                        "image_url": {"url": f"data:image/png;base64,{img_base64}"}
                    })
                raw_text = self._call_openrouter(content_parts, use_reasoning=True, is_json=True)
            return self._clean_json(raw_text)
        except Exception as e:
            print(f"❌ LLM Code Gen Error: {e}")
            return json.dumps({"files": [], "error": str(e)})