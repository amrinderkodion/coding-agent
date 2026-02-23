import os
from google import genai
from google.genai import types
from .base import LLMProvider
from dotenv import load_dotenv

load_dotenv()

class GeminiProvider(LLMProvider):
    def __init__(self):
        api_key = os.getenv("GOOGLE_API_KEY")
        
        if not api_key:
            raise ValueError("❌ GOOGLE_API_KEY not found in environment variables. Check your .env file.")
        
        self.client = genai.Client(api_key=os.getenv("GOOGLE_API_KEY"))
        self.model_id = "gemini-2.5-flash"

    def generate(self, prompt: str, images: list = None, is_json: bool = False) -> str:
        contents = [prompt]
        if images:
            for img_base64 in images:
                contents.append(types.Part.from_bytes(data=img_base64, mime_type='image/png'))
        
        config = types.GenerateContentConfig(
            response_mime_type='application/json' if is_json else 'text/plain'
        )
        
        res = self.client.models.generate_content(model=self.model_id, contents=contents, config=config)
        return res.text