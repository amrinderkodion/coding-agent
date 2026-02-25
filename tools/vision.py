# tools/vision.py
import os
import requests
from dotenv import load_dotenv

load_dotenv()

# The specific OpenRouter models you identified that support vision
VISION_MODELS = {
    "gemma_4b": "google/gemma-3-4b-it",
    "gemma_12b": "google/gemma-3-12b-it",
    "gemma_27b": "google/gemma-3-27b-it",
    "qwen_30b": "qwen/qwen-vl-plus:free", # Note: Qwen VL models often have specific OR tags
    "mistral_small": "mistralai/mistral-small-24b-instruct-2501" # Mistral 3.1
}

class VisionAnalyzer:
    def __init__(self, model_key="gemma_12b"):
        self.api_key = os.getenv("OPENROUTER_API_KEY")
        self.model_id = VISION_MODELS.get(model_key, "google/gemma-3-12b-it")

    def describe_images(self, images: list, user_prompt: str) -> str:
        """
        Takes base64 images and extracts structural and UI details.
        """
        if not images:
            return ""
            
        url = "https://openrouter.ai/api/v1/chat/completions"
        headers = {"Authorization": f"Bearer {self.api_key}"}
        
        # We give the vision model a specific prompt to act as an extraction tool
        instruction = (
            f"Analyze these images in the context of this user request: '{user_prompt}'.\n"
            "Provide a highly detailed technical description of the layout, UI elements, "
            "text, and any noticeable bugs or architectural requirements."
        )
        
        content_parts = [{"type": "text", "text": instruction}]
        for img_base64 in images:
            content_parts.append({"type": "image_url", "image_url": {"url": f"data:image/png;base64,{img_base64}"}})

        payload = {
            "model": self.model_id,
            "messages": [{"role": "user", "content": content_parts}],
        }
        
        try:
            response = requests.post(url, headers=headers, json=payload)
            response.raise_for_status()
            return response.json()['choices'][0]['message']['content']
        except Exception as e:
            return f"[Vision Analysis Failed: {str(e)}]"

# Instantiate a default analyzer to be imported
image_analyzer = VisionAnalyzer()