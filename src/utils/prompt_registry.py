class PromptRegistry:
    def __init__(self, config: dict):
        self.config = config
        self.active = config["active"]

    def get_template(self, template_type: str):
        version = self.active[template_type]
        return self.config["templates"][template_type][version]

    def get_query_rephrase(self, tag: str):
        version = self.active["query_rephrase"]
        return self.config["query_rephrase"][tag][version]

    def get_intent_prompt(self):
        version = self.active["intent_classification"]
        return self.config["intent_classification"][version]["system"]