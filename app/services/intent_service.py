from enum import Enum
from app.services.factory import get_llm_provider

class IntentType(str, Enum):
    GREETING = "GREETING"
    TECHNICAL = "TECHNICAL"
    OFF_TOPIC = "OFF_TOPIC"

class IntentService:
    def __init__(self):
        self.llm = get_llm_provider()

    def classify(self, query: str) -> IntentType:
        system_prompt = (
            "You are a Semantic Router. Your job is to classify the user's input into one of three categories:\n"
            "1. GREETING: Hello, Hi, Good morning, simple pleasantries.\n"
            "2. TECHNICAL: Any question regarding software, rules, project sprints, HUs, code, or documentation.\n"
            "3. OFF_TOPIC: Requests unrelated to the software project (e.g., jokes, cooking, weather).\n\n"
            "IMPORTANT: Reply ONLY with the category name. Do not add punctuation or explanation."
        )
        
        # We use a distinct context for classification to keep it lightweight
        try:
            response = self.llm.generate(prompt=f"Input: {query}", context=system_prompt)
            cleaned_response = response.strip().upper().replace(".", "")
            
            # Simple keyword safeguard if LLM is verbose
            if "GREETING" in cleaned_response: return IntentType.GREETING
            if "TECHNICAL" in cleaned_response: return IntentType.TECHNICAL
            if "OFF_TOPIC" in cleaned_response: return IntentType.OFF_TOPIC
            
            return IntentType.TECHNICAL # Default fallback
        except:
            return IntentType.TECHNICAL # Fail-safe
