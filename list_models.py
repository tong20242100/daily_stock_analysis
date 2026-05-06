import os
import requests
from src.config import setup_env

setup_env()

def list_models():
    api_key = os.getenv("OPENAI_API_KEY")
    api_base = os.getenv("OPENAI_BASE_URL")
    
    if not api_base:
        print("No OPENAI_BASE_URL found.")
        return

    url = f"{api_base.rstrip('/')}/models"
    headers = {"Authorization": f"Bearer {api_key}"}
    
    try:
        response = requests.get(url, headers=headers)
        if response.status_code == 200:
            models = response.json().get("data", [])
            print(f"Supported models from {api_base}:")
            mistral_models = [m["id"] for m in models if "mistral" in m["id"].lower()]
            for m in mistral_models:
                print(f"- {m}")
            if not mistral_models:
                print("No Mistral models found in the list.")
        else:
            print(f"Error fetching models: {response.status_code} {response.text}")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    list_models()
