from sentence_transformers import util
from src.features.llm.llm_service import LLMService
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

def json_regex(text):
    pattern = r"{\"is_followup\":\s*true,\s*\"merged_query\":\s*\"(.*?)\",\s*\"similarity_score\":\s*([\d.]+)}"
    match = re.search(pattern, text)
    if match:
        return {
            "is_followup": True,
            "merged_query": match.group(1),
            "similarity_score": float(match.group(2))
        }
    else:
        print("followup response",text)
        return None

def is_followup(prev_query, current_query):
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
    You must output a single valid JSON object. Do not include markdown formatting (like ```

    {
        "is_followup": boolean,
        "merged_query": "string",
        "similarity_score": float
    }

    ### Few-Shot Examples

    **Example 1: Direct Pronoun Reference**
    Input:
    previous_query: "Who is the CEO of Tesla?"
    current_query: "How old is he?"
    Output:
    {
        "is_followup": true,
        "merged_query": "How old is the CEO of Tesla?",
        "similarity_score": 0.95
    }

    **Example 2: Implicit Context (Elaboration)**
    Input:
    previous_query: "Explain the concept of recursion in programming."
    current_query: "Give me a Python example."
    Output:
    {
        "is_followup": true,
        "merged_query": "Give me a Python example of recursion.",
        "similarity_score": 0.90
    }

    **Example 3: Complete Topic Switch**
    Input:
    previous_query: "What is the capital of France?"
    current_query: "How to boil an egg?"
    Output:
    {
        "is_followup": false,
        "merged_query": "How to boil an egg?",
        "similarity_score": 0.05
    }

    **Example 4: Related Topic but Not a Follow-up**
    Input:
    previous_query: "Best laptops for coding 2024"
    current_query: "Best gaming monitors 2024"
    Output:
    {
        "is_followup": false,
        "merged_query": "Best gaming monitors 2024",
        "similarity_score": 0.30
    }

    **Example 5: Refinement / Filtering**
    Input:
    previous_query: "Show me distinct red sneakers."
    current_query: "Only Nike ones."
    Output:
    {
        "is_followup": true,
        "merged_query": "Show me distinct red Nike sneakers.",
        "similarity_score": 0.85
    }
    
    **Example 6: Ambiguous Coreference**
    Input:
    previous_query: "How does the LSTM architecture work?"
    current_query: "What about Transformers?"
    Output:
    {
        "is_followup": false,
        "merged_query": "How does the Transformer architecture work?", 
        "similarity_score": 0.40
    }
    *(Note: While related, the user is likely starting a new search comparison, so merging isn't strictly necessary, or the merge should be a specific comparison).*

    ### Current Input
    previous_query: "{prev_query}"
    current_query: "{current_query}"
    Output:
    """
    system_prompt = system_prompt.format(prev_query=prev_query, current_query=current_query)
    response = llm.openai_invoke(system_prompt)
    response = json_regex(response)
    if response["is_followup"]:
        return response["merged_query"]
    return current_query

   