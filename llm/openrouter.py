import os
import requests
from .base import LLMProvider
from dotenv import load_dotenv

load_dotenv()

class OpenRouterProvider(LLMProvider):
    def __init__(self):
        self.api_key = os.getenv("OPENROUTER_API_KEY")
        self.model_id = "arcee-ai/trinity-large-preview:free"

    def generate(self, prompt: str, images: list = None, is_json: bool = False) -> str:
        url = "https://openrouter.ai/api/v1/chat/completions"
        headers = {"Authorization": f"Bearer {self.api_key}"}
        
        content_parts = [{"type": "text", "text": prompt}]
        if images:
            for img_base64 in images:
                content_parts.append({"type": "image_url", "image_url": {"url": f"data:image/png;base64,{img_base64}"}})

        payload = {
            "model": self.model_id,
            "messages": [{"role": "user", "content": content_parts}],
            "response_format": {"type": "json_object"} if is_json else None
        }
        
        response = requests.post(url, headers=headers, json=payload)
        return response.json()['choices'][0]['message']['content']