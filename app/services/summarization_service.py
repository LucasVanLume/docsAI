from app.services.factory import get_llm_provider

class SummarizationService:
    def __init__(self):
        self.llm = get_llm_provider()

    def generate_summary(self, text: str) -> str:
        # Limit text to avoid context overflow during summarization
        safe_text = text[:12000] 
        
        system_instruction = (
            "You are a Technical Writer. Summarize the following software documentation "
            "in 3 to 5 concise sentences. Focus on: \n"
            "1. The main feature or goal.\n"
            "2. Key validation rules or entities involved.\n"
            "3. Any specific Sprint mention.\n"
            "Do NOT add preamble like 'Here is the summary'. Just output the summary."
        )
        
        prompt = f"DOCUMENT CONTENT:\n{safe_text}"
        
        try:
            return self.llm.generate(prompt=prompt, context=system_instruction)
        except Exception as e:
            print(f"Summarization failed: {e}")
            return "Summary unavailable."
