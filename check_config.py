from src.config import get_config
config = get_config()
print(f"LITELLM_MODEL: {config.litellm_model}")
print(f"OPENAI_BASE_URL: {config.openai_base_url}")
print(f"OPENAI_API_KEY: {config.openai_api_key[:10]}...")
