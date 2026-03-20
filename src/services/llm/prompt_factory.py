import re
import json
from typing import Dict, Any, Optional
from langchain.prompts import PromptTemplate

from src.utils.prompt_registry import PromptRegistry
from src.utils.yaml_loader import load_yaml
from pydantic import BaseModel, Field, validator


# class IntentClassification(BaseModel):
#     type: str
#     content: str

#     @staticmethod
#     def extract_json(text: str) -> str:
#         match = re.search(r"\{.*\}", text, re.DOTALL)
#         if match:
#             return match.group(0)
#         return text
    
#     @classmethod
#     def parse(cls, text: str) -> "IntentClassification":
#         try:
#             json_str = cls.extract_json(text)
#             data = json.loads(json_str)
#             return cls(**data)
#         except (json.JSONDecodeError, ValueError, KeyError) as e:
#             # Fallback to a safe default if LLM output is malformed
#             return cls(type="non_domain", content=text)

class IntentClassification(BaseModel):
    type: str
    content: Optional[str] = None
    confidence: float = Field(default=0.0)

    @validator("type")
    def validate_type(cls, v):
        if v not in {"domain", "non_domain"}:
            return "non_domain"
        return v

    @validator("confidence")
    def validate_confidence(cls, v):
        try:
            v = float(v)
        except (TypeError, ValueError):
            return 0.0

        # Clamp between 0 and 1
        return max(0.0, min(1.0, v))

    @staticmethod
    def extract_json(text: str) -> str:
        """
        Extract first valid JSON object from LLM output.
        """
        match = re.search(r"\{.*?\}", text, re.DOTALL)
        if match:
            return match.group(0)
        return text.strip()

    @classmethod
    def parse(cls, text: str) -> "IntentClassification":
        try:
            json_str = cls.extract_json(text)
            data = json.loads(json_str)

            # Ensure required keys exist
            return cls(
                type=data.get("type", "non_domain"),
                content=data.get("content"),
                confidence=data.get("confidence", 0.0),
            )

        except (json.JSONDecodeError, TypeError):
            # Safe fallback
            return cls(
                type="non_domain",
                content="Please ask a maintenance or troubleshooting related question, or rephrase your query accordingly.",
                confidence=0.0,
            )


class PromptFactory:
    """
    Central factory for creating LangChain PromptTemplate objects
    from YAML configuration.
    """

    def __init__(self, config_path: str = "src/config/prompts.yml"):
        self.config: Dict[str, Any] = load_yaml(config_path)
        self.registry = PromptRegistry(self.config)
        self.active = self.config["active"]

    @staticmethod
    def _build_prompt(template: str, inputs: list[str], partials: dict | None = None) -> PromptTemplate:
        return PromptTemplate(
            input_variables=inputs,
            template=template.strip(),
            partial_variables=partials or {},
        )

    @staticmethod
    def _merge_system_user(system: str, user: str) -> str:
        return f"{system.strip()}\n\n{user.strip()}"

    def build_main_prompt(self, template_type: str) -> PromptTemplate:
        """
        template_type: 'document' | 'troubleshooting'
        """

        version = self.active[template_type]
        template_data = self.config["templates"][template_type][version]

        full_template = self._merge_system_user(
            template_data["system"],
            template_data["user"],
        )

        return self._build_prompt(
            template=full_template,
            inputs=["text_context", "table_context", "question", "history"],
            partials={"history": ""},
        )

    def build_query_rephrase_prompt(self, tag: str) -> PromptTemplate:
        """
        tag: 'troubleshooting'
        """

        version = self.active["query_rephrase"]
        template = self.config["templates"]["query_rephrase"][tag][version]

        return self._build_prompt(template, ["query"])

    def build_intent_prompt(self) -> PromptTemplate:
        version = self.active["intent_classification"]
        template_data = self.config["templates"]["intent_classification"][version]

        full_template = self._merge_system_user(
            template_data["system"],
            template_data["user"],
        )

        return self._build_prompt(full_template, ["question", "history"], partials={"history": ""})
    

