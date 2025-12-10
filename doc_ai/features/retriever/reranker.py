from sentence_transformers import SentenceTransformer
import torch

def find_most_similar(docs, query, top_k):
    model_name="multi-qa-mpnet-base-dot-v1"
    model = SentenceTransformer(model_name)

    # Encode documents
    document_embeddings = model.encode(docs, convert_to_tensor=True)
    
    # Encode query
    query_embedding = model.encode(str(query), convert_to_tensor=True)
    
    # Compute similarity scores
    similarity_scores = torch.nn.functional.cosine_similarity(query_embedding.unsqueeze(0), document_embeddings)
    
    # Get top_k most similar documents
    scores, indices = torch.topk(similarity_scores, k=top_k)

    # Print results
    print("\nQuery:", query)
    print(f"Top {top_k} most similar sentences in corpus:")

    ranked_text = ""
    for score, idx in zip(scores, indices):
        print(docs[idx], f"(Score: {score:.4f})")  
        ranked_text += f"\n{str(docs[idx])} \n{'-'*80}\n  " 

    return ranked_text
