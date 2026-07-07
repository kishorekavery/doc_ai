from nemoguardrails import LLMRails, RailsConfig
import os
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
        
        # Override the main model if GUARDRAILS_MODEL is set in settings
        try:
            from src.config import settings
            if hasattr(settings, "GUARDRAILS_MODEL") and settings.GUARDRAILS_MODEL:
                for model_cfg in self.config.models:
                    if model_cfg.type == "main":
                        model_cfg.model = settings.GUARDRAILS_MODEL
                        # If it is a Bedrock/Llama model, update the engine as well
                        if "llama" in settings.GUARDRAILS_MODEL.lower() or "amazon" in settings.GUARDRAILS_MODEL.lower() or "us.meta" in settings.GUARDRAILS_MODEL.lower():
                            model_cfg.engine = "bedrock"
        except Exception as e:
            pass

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
