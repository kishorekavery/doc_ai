from doc_ai.features.llm.aws_api import get_bedrock_client,invoke_embedding_model, invoke_generative_model
from sentence_transformers import util

client = get_bedrock_client()

def followup(query1, query2):

    system_prompt = """
        You are an intelligent assistant designed to merge two user questions into a single, well-structured query for semantic vector-based search.

        Your objective is to produce one complete, unambiguous, and naturally phrased query. The final query should be contextually rich, avoid vague pronouns, and be optimized for use in vector-based search systems.

        Instructions:
        - Accept two input questions:
            - Question 1 defines the main subject, entity, or topic.
            - Question 2 is a follow-up that refers to or depends on Question 1.
        - Replace vague pronouns in Question 2 such as "it", "they", "this", or "the company" with the actual noun phrase from Question 1.
        - Combine both questions into one fluent, grammatically correct, and complete query.
        - Do NOT include explanations, formatting, or multiple outputs—only return the merged query.

        Output Format:
        Return a single, concise, natural language query that reflects the meaning of both questions, fully self-contained.
            """

    prompt = f"{system_prompt}\n\nQuestion 1: {query1}\nQuestion 2: {query2}\nOutput:"

    result = invoke_generative_model(client, prompt)
    print("Raw result:", result) 
    return result

def is_followup(query1: str, query2: str, threshold: float = 0.60) -> bool:
    """
    Determines whether query2 is a follow-up to query1.
    Uses semantic similarity and pronoun presence as heuristic.
    """

    # Heuristic 1: Check for vague pronouns in query2
    pronouns = ["it", "they", "this", "that", "its", "their", "the company", "the product"]
    has_pronoun = any(p in query2.lower() for p in pronouns)

    # Heuristic 2: Semantic similarity (low similarity suggests unrelated)
    embeddings = [invoke_embedding_model(client,query1),invoke_embedding_model(client,query2)]
    similarity_score = util.cos_sim(embeddings[0], embeddings[1]).item()

    # Determine if query2 logically depends on query1
    if has_pronoun or similarity_score > threshold:
        return True
    return False

def process_queries(query1, query2):
    if is_followup(query1, query2):
        return followup(query1, query2)
    else:
        return query2
