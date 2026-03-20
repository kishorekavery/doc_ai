from nemoguardrails import LLMRails, RailsConfig
import os
import asyncio
from typing import List, Dict, Any

class GuardrailsManager:
    """
    A wrapper for NeMo Guardrails to manage LLM interactions with safety rails.
    """
    def __init__(self, config_path: str = None):
        if config_path is None:
            # Default to the config directory in the same folder as this file
            config_path = os.path.join(os.path.dirname(__file__), "config")
        
        self.config = RailsConfig.from_path(config_path)
        self.rails = LLMRails(self.config)

    async def generate_response(self, messages: List[Dict[str, str]]) -> str:
        """
        Generates a response using the configured guardrails.
        
        Args:
            messages: A list of message dictionaries (e.g., [{"role": "user", "content": "..."}])
            
        Returns:
            The response string from the guardrails/LLM.
        """
        response = await self.rails.generate_async(messages=messages)
        return response["content"]

# Example usage (uncomment to test locally)
# if __name__ == "__main__":
#     manager = GuardrailsManager()
#     async def test():
#         res = await manager.generate_response([{"role": "user", "content": "Hello!"}])
#         print(res)
#     asyncio.run(test())
