from sentence_transformers import SentenceTransformer
import torch

class Reranker:
    def __init__(self):
        self.model_name="multi-qa-mpnet-base-dot-v1"
        self.model = SentenceTransformer(self.model_name)
    
    def find_most_similar(self, docs, query, top_k):
        # Encode documents
        document_embeddings = self.model.encode(docs, convert_to_tensor=True)
    
        # Encode query
        query_embedding = self.model.encode(str(query), convert_to_tensor=True)
    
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
