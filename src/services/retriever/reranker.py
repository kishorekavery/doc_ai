import os
from abc import ABC, abstractmethod
from typing import List, Tuple

class RerankerAdapter(ABC):
    """
    Abstract Base Class for Reranker Adaptors.
    """
    @abstractmethod
    def rerank(self, query: str, documents: List[str], top_k: int = None) -> List[Tuple[int, float]]:
        """
        Rerank a list of documents based on a query.
        Returns a list of tuples: (original_index, score) sorted descending by score.
        """
        pass


class BGERerankerAdapter(RerankerAdapter):
    """
    BGE Reranker Adaptor using sentence-transformers CrossEncoder.
    """
    def __init__(self, model_name: str = "BAAI/bge-reranker-base", device: str = None):
        self.model_name = model_name
        self.device = device
        self._model = None

    @property
    def model(self):
        # Lazy initialization of CrossEncoder model
        if self._model is None:
            from sentence_transformers import CrossEncoder
            import torch
            
            if self.device is None:
                if torch.cuda.is_available():
                    self.device = "cuda"
                elif torch.backends.mps.is_available():
                    self.device = "mps"
                else:
                    self.device = "cpu"
                    
            print(f"Initializing BGE Reranker model '{self.model_name}' on device '{self.device}'...")
            self._model = CrossEncoder(self.model_name, device=self.device)
        return self._model

    def rerank(self, query: str, documents: List[str], top_k: int = None) -> List[Tuple[int, float]]:
        if not documents:
            return []

        # CrossEncoder expects list of [query, text] pairs
        pairs = [[query, doc] for doc in documents]
        scores = self.model.predict(pairs)

        # Convert scalar score to float if returned as numpy type
        ranked_results = [(idx, float(score)) for idx, score in enumerate(scores)]
        
        # Sort descending by similarity score
        ranked_results.sort(key=lambda x: x[1], reverse=True)

        if top_k is not None:
            ranked_results = ranked_results[:top_k]

        return ranked_results
