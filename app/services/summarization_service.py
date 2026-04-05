from app.services.factory import get_llm_provider

class SummarizationService:
    def __init__(self):
        self.llm = get_llm_provider()

    def generate_summary(self, text: str) -> str:
        # Limit text to avoid context overflow during summarization
        safe_text = text[:12000] 
        
        system_instruction = (
            "Você é um Redator Técnico. Resuma a documentação de software a seguir "
            "em 3 a 5 frases concisas. Foque em: \n"
            "1. O principal recurso ou objetivo.\n"
            "2. Principais regras de validação ou entidades envolvidas.\n"
            "3. Qualquer menção específica a Sprints.\n"
            "NÃO adicione introduções como 'Aqui está o resumo'. Apenas forneça o resumo."
        )
        
        prompt = f"DOCUMENT CONTENT:\n{safe_text}"
        
        try:
            return self.llm.generate(prompt=prompt, context=system_instruction)
        except Exception as e:
            print(f"Summarization failed: {e}")
            return "Summary unavailable."
