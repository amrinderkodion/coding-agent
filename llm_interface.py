# llm_interface.py
from google import genai
from google.genai import types
import os
from dotenv import load_dotenv

load_dotenv()

class LLMManager:
    def __init__(self):
        # NEW: Initialize the Client directly with the API Key
        self.client = genai.Client(api_key=os.getenv("GOOGLE_API_KEY"))
        self.pro_model = "gemini-2.5-flash" # or gemini-2.0-pro
        self.flash_model = "gemini-2.5-flash"

    def generate_summary(self, file_content):
        prompt = f"Technical summary of this code:\n{file_content}"
        # NEW: Access models through self.client
        response = self.client.models.generate_content(
            model=self.flash_model,
            contents=prompt
        )
        return response.text

    def plan_task(self, task, context_summary):
        prompt = f"Task: {task}. Context: {context_summary}. Return JSON list of files."
        response = self.client.models.generate_content(
            model=self.pro_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type='application/json'
            )
        )
        return response.text

    def generate_code(self, task, file_contexts):
        prompt = f"""
        TASK: {task}
        CONTEXT: {file_contexts}
        
        Return a JSON object exactly in this format:
        {{
            "files": [
                {{
                    "filename": "name_of_file.py",
                    "content": "full code string here"
                }}
            ]
        }}
        """
        response = self.client.models.generate_content(
            model=self.pro_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type='application/json'
            )
        )
        return response.text