import os
import requests
import json
from dotenv import load_dotenv

# Load environment variables from .env
load_dotenv()

def test_connection():
    api_key = os.getenv("OPENROUTER_API_KEY")
    
    if not api_key:
        print("❌ Error: OPENROUTER_API_KEY not found in .env file.")
        return

    print(f"Checking connection with key: {api_key[:10]}...")

    url = "https://openrouter.ai/api/v1/chat/completions"
    
    # OpenRouter requires these extra headers for many models
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "http://localhost:3000", # Can be any valid URL
        "X-Title": "Local Development Test"      # Name of your app
    }

    payload = {
        "model": "arcee-ai/trinity-large-preview:free",
        "messages": [
            {"role": "user", "content": "Say 'Connection Successful' if you can read this."}
        ]
    }

    try:
        response = requests.post(url, headers=headers, data=json.dumps(payload))
        
        if response.status_code == 200:
            result = response.json()
            answer = result['choices'][0]['message']['content']
            print("✅ Success!")
            print(f"Response: {answer}")
        elif response.status_code == 401:
            print("❌ 401 Unauthorized: Your API key is likely invalid or hasn't been activated yet.")
            print(f"Details: {response.text}")
        else:
            print(f"❌ Error {response.status_code}: {response.text}")
            
    except Exception as e:
        print(f"❌ Connection failed: {str(e)}")

if __name__ == "__main__":
    test_connection()