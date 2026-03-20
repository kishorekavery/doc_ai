#import standard library
import os
import boto3
from src.config.settings import AWS_ACCESS_KEY, AWS_SECRET_KEY, AWS_S3_REGION
from src.config.log import get_logger

logger = get_logger(__name__)

#s3 client
def s3client():
    if not all([AWS_ACCESS_KEY, AWS_SECRET_KEY, AWS_S3_REGION]):
        raise EnvironmentError("Missing one or more AWS environment variables: AWS_ACCESS_KEY, AWS_SECRET_KEY, AWS_S3_REGION")
    logger.info("Initializing S3 client")
    session = boto3.Session(
        aws_access_key_id=AWS_ACCESS_KEY,
        aws_secret_access_key=AWS_SECRET_KEY,
        region_name=AWS_S3_REGION,
        aws_session_token=None # Explicitly no token
    )
    return session.client("s3")

#-----------------------------------------------------------------------------------------------------------------------------------------------
# import spacy
# import random
# import re
# from src.features.llm.open_api import invoke_openai

# # Load spaCy model
# nlp = spacy.load("en_core_web_sm")

# class ChatbotResponseHandler:
#     """Handles general chatbot queries more flexibly and conversationally."""

#     def __init__(self):
#         # Keyword sets for intent recognition
#         self.greetings_keywords = {"hello", "hi", "hey", "good morning", "good evening", "greetings", "what's up"}
#         self.farewell_keywords = {"bye", "goodbye", "see you", "take care", "later", "farewell"}
#         self.thank_keywords = {"thanks", "thank you", "appreciate", "grateful", "cheers"}
#         self.identity_keywords = {"your name", "who are you", "introduce yourself"}
#         self.purpose_keywords = {"your purpose", "what can you do", "why are you here"}
#         self.help_keywords = {"help", "assist", "support", "need help", "can you help"}
#         self.status_keywords = {"how are you", "how's it going", "how do you feel"}
        

#     def fallback_responses(self, query:str ,domain:str) -> str:
#         return invoke_openai(
#             prompt= f"You are a friendly and helpful AI assistant. Ask user user to provide domain {domain} related query",
#             query=query 
#         )
    
#     def detect_intent(self, query: str, domain: str) -> str:
#         query_lower = query.lower()
#         doc = nlp(query_lower)

#         # Helper function to match keywords
#         def contains_keywords(keywords):
#             return any(word in query_lower for word in keywords)

#         # Greetings
#         if contains_keywords(self.greetings_keywords):
#             return random.choice([
#                 "Hi there! How can I help you today?",
#                 "Hello! I'm here if you need anything.",
#                 "Hey! What can I assist you with today?"
#             ])

#         # Farewells
#         if contains_keywords(self.farewell_keywords):
#             return random.choice([
#                 "Goodbye! Take care.",
#                 "See you later. Let me know if you need more help.",
#                 "Bye for now! Have a great day!"
#             ])

#         # Appreciation
#         if contains_keywords(self.thank_keywords):
#             return random.choice([
#                 "You're welcome!",
#                 "Always happy to help!",
#                 "Glad I could assist you!"
#             ])

#         # Identity
#         if contains_keywords(self.identity_keywords):
#             return "I'm your AI assistant — your friendly helper for all kinds of questions!"

#         # Purpose
#         if contains_keywords(self.purpose_keywords):
#             return "I'm here to assist you with information, answer questions, or just have a conversation!"

#         # Help request
#         if contains_keywords(self.help_keywords):
#             return "Of course! Just tell me what you're looking for or need help with."

#         # Status
#         if contains_keywords(self.status_keywords):
#             return random.choice([
#                 "I'm just a bunch of code, but I'm doing great! How about you?",
#                 "Feeling helpful as always! What can I do for you?",
#                 "I'm good, thanks for asking! Ready to chat."
#             ])

#         # Default fallback
#         return self.fallback_responses(query, domain)