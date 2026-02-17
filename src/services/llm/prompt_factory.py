import re
import json
from typing import Dict, Any
from langchain.prompts import PromptTemplate

from src.utils.prompt_registry import PromptRegistry
from src.utils.yaml_loader import load_yaml
from pydantic import BaseModel


class IntentClassification(BaseModel):
    type: str
    content: str

    @staticmethod
    def extract_json(text: str) -> str:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            return match.group(0)
        return text
    
    @classmethod
    def parse(cls, text: str) -> "IntentClassification":
        try:
            json_str = cls.extract_json(text)
            data = json.loads(json_str)
            return cls(**data)
        except (json.JSONDecodeError, ValueError, KeyError) as e:
            # Fallback to a safe default if LLM output is malformed
            return cls(type="non_domain", content=text)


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
            inputs=["context", "question", "history"],
            partials={"history": ""},
        )

    def build_query_rephrase_prompt(self, tag: str) -> PromptTemplate:
        """
        tag: 'troubleshooting'
        """

        version = self.active["query_rephrase"]
        template = self.config["query_rephrase"][tag][version]

        return self._build_prompt(template, ["query"])

    def build_intent_prompt(self) -> PromptTemplate:
        version = self.active["intent_classification"]
        template = self.config["intent_classification"][version]["system"]

        return self._build_prompt(template, ["query", "history"])
    

