# models.py

MODEL_CONFIG = {
    # Text-Only Models (Fast/Reasoning)
    "trinity": {
        "id": "arcee-ai/trinity-large-preview:free",
        "supports_vision": False
    },
    
    # Native Vision Models (The ones you requested)
    "gemma_3_27b": {
        "id": "google/gemma-3-27b-it:free",
        "supports_vision": True
    },
    "qwen_3_vl_30b": {
        "id": "qwen/qwen3-vl-30b-a3b-thinking",
        "supports_vision": True
    },
    "mistral_small_24b": {
        "id": "mistralai/mistral-small-3.1-24b-instruct:free",
        "supports_vision": True
    },
    
    # Gemini (Native Vision)
    "default": {
        "id": "google/gemini-2.0-flash-001",
        "supports_vision": True
    },

    "gemini": {
        "id": "google/gemini-2.0-flash-001",
        "supports_vision": True
    }
}

def can_handle_vision(model_key):
    return MODEL_CONFIG.get(model_key, {}).get("supports_vision", False)