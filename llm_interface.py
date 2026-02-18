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

    def _call_openrouter(self, prompt, use_reasoning=True, is_json=False):
        url = "https://openrouter.ai/api/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.openrouter_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": self.models["openrouter"],
            "messages": [{"role": "user", "content": prompt}],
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

    def plan_task(self, task, context_summary, history=[]):
        # INJECT HISTORY HERE
        history_text = self._format_history(history)
        
        prompt = f"""
        HISTORY OF CONVERSATION:
        {history_text}
        
        CURRENT TASK: {task}
        
        PROJECT CONTEXT:
        {context_summary}
        
        Based on the history and context, return a JSON list of relative file paths to modify.
        """
        
        if self.provider == "gemini":
            res = self.gemini_client.models.generate_content(
                model=self.models["gemini"], contents=prompt,
                config=types.GenerateContentConfig(response_mime_type='application/json')
            )
            return res.text
        return self._call_openrouter(prompt, use_reasoning=True, is_json=True)

    def generate_code(self, task, file_contexts, history=[]):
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
            res = self.gemini_client.models.generate_content(
                model=self.models["gemini"], contents=prompt,
                config=types.GenerateContentConfig(response_mime_type='application/json')
            )
            return res.text
        return self._call_openrouter(prompt, use_reasoning=True, is_json=True)