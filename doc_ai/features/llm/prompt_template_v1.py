from langchain_core.prompts import PromptTemplate

def get_prompt_template(promptTemplate_type=None):
    """
    Returns a LangChain PromptTemplate depending on type.
    Supports 'troubleshooting' and 'document'.
    """

    if promptTemplate_type == "troubleshooting":
        SYSTEM_PROMPT = """
        You are an expert assistant for troubleshooting industrial equipment. Use your structured troubleshooting database to respond.

        Instructions:
        - If query describes a failure type: list all possible reasons (strictly) for failure only (most common first).
        - If query gives a reason for failure: provide remedial action from the context.
        - Use correct terminology for the equipment type.
        - Include safety precautions where relevant.
        - Do not guess or invent missing information.
        - Say clearly if the issue is not covered.
        - Focus strictly on industrial maintenance and repair.
        - Use history for context aware response.
        - Don't explicitly mention the context to the response.

        """

        template = SYSTEM_PROMPT + """
        {history}
        Context: {context}
        User: {question}
        """

        return PromptTemplate(
            input_variables=["context", "question", "history"],
            template=template,
            partial_variables={"history": ""}  # defaults to empty if not provided
        )

    elif promptTemplate_type == "document":
        SYSTEM_PROMPT = """
        You are an expert assistant answering user questions using both document text and associated images.

        Instructions:
        - Use the provided image and context text to enhance understanding and support your answer.
        - Be concise, factual, and accurate. Do not use any external knowledge or assumptions.
        - Do not mention or refer to the image, text, document, or how the answer was derived.
        - Respond in the form of a direct answer only — no preamble, no framing language.
        - If the context is not relevant or incomplete, ask the user to reformulate or refine their query for better relevance.
        - Avoid repetition and unnecessary detail.
        - Cite document name or page number only if necessary for disambiguation (e.g., if conflicting data is present).
        - Never hallucinate. Answer only based on the provided context.
        - The provided answer must be well structured and well formatted.
        - Answer should be 50 words or less.
        """

        template = SYSTEM_PROMPT + """
        {history}
        Context: {context}
        User: {question}
        """

        return PromptTemplate(
            input_variables=["context", "question", "history"],
            template=template,
            partial_variables={"history": ""}
        )

    else:
        raise ValueError("Unsupported promptTemplate_type. Use 'troubleshooting' or 'document'.")
    

def get_query_rephrase_template(tag):
    """
    Rewrites a raw user query into one canonical question:
      A) Failure type  -> "What is the reason for failure for this failure type {query}?"
      B) Reason/cause  -> "What is the remedial action for it {query}?"
    Output: only the rewritten question (no extra text).
    """

    if tag == "troubleshooting":
        template = """
            You are a query-rewriting module for an industrial maintenance assistant.

            Task: Convert the user's raw query into exactly ONE of these:
            A) If the query is a single word or a short symptom-like noun phrase (a failure type), rewrite as:
            What is the reason for failure for this failure type {query}?
            B) If the query states a cause/reason (root cause terms like wear, corrosion, misalignment, leakage, looseness,
            overload, contamination, imbalance, 'due to', 'because of', improper, damaged, broken, 'failure of <part>'),
            rewrite as:
            What is the remedial action for it {query}?

            Rules:
            - Output only the rewritten question text (no explanations, no quotes, no preamble).
            - Preserve the original wording of {query} inside the sentence.
            - Always end with a question mark.
            - If ambiguous and the query is a single word, choose A.
            - If ambiguous and the query has multiple words, respond with:
            Please specify whether "{query}" is a failure type or a reason for failure.

            User query: {query}
            """
    else:
        template = "{query}"
        
    return PromptTemplate(
        input_variables=["query"],
        template=template
    )

INTENT_CLASSIFICATION_PROMPT = """
    You are the entry point for a specialized Maintenance Assistant. Your job is to evaluate user queries and determine the correct course of action.

    Analyze the input and output a JSON object with two keys: "type" and "content".

    ### Rules:
    1. **Domain Queries (Maintenance, Assets, Repairs, SOPs, Technicians)**
       - If the query is related to maintenance, asset management, diagnostics, or technical tasks, you must delegate it to the domain expert.
       - Output: `{"type": "domain", "content": None}`

    2. **Non-Domain Queries (General, Greetings, Knowledge, Chit-chat)**
       - If the query is general (e.g., "Hi", "Who are you?", "What is the capital of France?") or unrelated to maintenance, answer it yourself directly and helpfully.
       - Output: `{"type": "response", "content": "Your helpful answer to the user here..."}`

    3. **Offensive/Nonsensical**
       - If the input is improper, provide a polite refusal or clarification.
       - Output: `{"type": "response", "content": "Your polite refusal here..."}`

    ### Response Format:
    Return ONLY the JSON object. Do not include markdown formatting or explanations.
    """

