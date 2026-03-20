from sentence_transformers import util
from src.services.llm.llm_service import LLMService
llm = LLMService()


# def followup(query1, query2):

#     system_prompt = """
#         You are an intelligent assistant designed to merge two user questions into a single, well-structured query for semantic vector-based search.

#         Your objective is to produce one complete, unambiguous, and naturally phrased query. The final query should be contextually rich, avoid vague pronouns, and be optimized for use in vector-based search systems.

#         Instructions:
#         - Accept two input questions:
#             - Question 1 defines the main subject, entity, or topic.
#             - Question 2 is a follow-up that refers to or depends on Question 1.
#         - Replace vague pronouns in Question 2 such as "it", "they", "this", or "the company" with the actual noun phrase from Question 1.
#         - Combine both questions into one fluent, grammatically correct, and complete query.
#         - Do NOT include explanations, formatting, or multiple outputs—only return the merged query.

#         Output Format:
#         Return a single, concise, natural language query that reflects the meaning of both questions, fully self-contained.
#             """

#     prompt = f"{system_prompt}\n\nQuestion 1: {query1}\nQuestion 2: {query2}\nOutput:"

#     result = invoke_generative_model(client, prompt)
#     print("Raw result:", result) 
#     return result

# def is_followup(query1: str, query2: str, threshold: float = 0.60) -> bool:
#     """
#     Determines whether query2 is a follow-up to query1.
#     Uses semantic similarity and pronoun presence as heuristic.
#     """

#     # Heuristic 1: Check for vague pronouns in query2
#     pronouns = ["it", "they", "this", "that", "its", "their", "the company", "the product"]
#     has_pronoun = any(p in query2.lower() for p in pronouns)

#     # Heuristic 2: Semantic similarity (low similarity suggests unrelated)
#     embeddings = [invoke_embedding_model(client,query1),invoke_embedding_model(client,query2)]
#     similarity_score = util.cos_sim(embeddings[0], embeddings[1]).item()

#     # Determine if query2 logically depends on query1
#     if has_pronoun or similarity_score > threshold:
#         return True
#     return False

# def process_queries(query1, query2):
#     if is_followup(query1, query2):
#         return followup(query1, query2)
#     else:
#         return query2

import re
import json
from src.services.llm.llm_service import LLMService
llm = LLMService()

def is_followup(prev_msg, current_query):
    """
    Determines if current_query is a follow-up to prev_msg and merges context if so.
    """
    # Extract content if message is a dictionary
    prev_query = prev_msg.get("content", str(prev_msg)) if isinstance(prev_msg, dict) else str(prev_msg)

    system_prompt = """
    ### Role
    You are an advanced Query Rewriting and Context Resolution Engine. Your goal is to determine if a user's `current_query` is a conversational follow-up to their `previous_query`.

    ### Task
    1. **Analyze Context:** Determine if the `current_query` contains pronouns (it, he, they, that), implicit references, or refinements that rely on the `previous_query` to make sense.
    2. **Classification:**
       - **True:** If the current query is ambiguous on its own but clear when combined with the previous query.
       - **False:** If the current query is a standalone topic, a complete topic switch, or a comparison that doesn't strictly rely on the previous context.
    3. **Merge:** If `is_followup` is True, rewrite the `current_query` to include the necessary context from `previous_query` so it is a standalone statement. If False, return the `current_query` as is.
    4. **Scoring:** Assign a `similarity_score` (0.0 to 1.0) representing how structurally or conceptually dependent the current query is on the previous one.

    ### Output Format
    You must output a single valid JSON object. Do not include markdown formatting.

    {
        "is_followup": boolean,
        "merged_query": "string",
        "similarity_score": float
    }

    ### Few-Shot Examples (Omitted for brevity in system prompt construct)

    ### Current Input
    previous_query: "{prev_query}"
    current_query: "{current_query}"
    Output:
    """
    
    # Safe multi-shot prompts often use few-shots. For brevity here, we just use the instructions.
    # Using replace to avoid KeyError from existing braces in system_prompt if any
    final_prompt = system_prompt.replace("{prev_query}", prev_query).replace("{current_query}", current_query)
    
    try:
        response_text = llm.openai_invoke(final_prompt)
        # Handle cases where LLM might wrap in markdown blocks
        json_match = re.search(r"\{.*\}", response_text, re.DOTALL)
        if json_match:
            data = json.loads(json_match.group(0))
            if data.get("is_followup"):
                return data.get("merged_query", current_query)
        return current_query
    except Exception as e:
        print(f"Error in follow-up detection: {e}")
        return current_query

   