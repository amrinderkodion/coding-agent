
import os
import requests
from .base import LLMProvider
from dotenv import load_dotenv
from .models import MODEL_CONFIG # Import our new registry

load_dotenv()

class OpenRouterProvider(LLMProvider):
    def __init__(self):
        self.api_key = os.getenv("OPENROUTER_API_KEY")
        self.current_model_key = "trinity" # Default key

    def generate(self, prompt: str, images: list = None, is_json: bool = False) -> str:
        url = "https://openrouter.ai/api/v1/chat/completions"
        headers = {"Authorization": f"Bearer {self.api_key}"}
        
        # Use provided override or the current model ID
        model_id = MODEL_CONFIG[self.current_model_key]["id"]

        print(model_id)
        
        content_parts = [{"type": "text", "text": prompt}]
        
        # If the model supports vision and images are provided, add them natively
        if images:
            for img_base64 in images:
                content_parts.append({
                    "type": "image_url", 
                    "image_url": {"url": f"data:image/png;base64,{img_base64}"}
                })

        payload = {
            "model": model_id,
            "messages": [{"role": "user", "content": content_parts}],
            "response_format": {"type": "json_object"} if is_json else None
        }
        
        response = requests.post(url, headers=headers, json=payload)
        response.raise_for_status()
        return response.json()['choices'][0]['message']['content']