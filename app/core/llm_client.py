import os
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

load_dotenv()

class LLMClient:
    def __init__(self, model="gpt-4o-mini"):
        # Temperatura 0 = Precisión máxima (Ahorrativo y no inventa)
        self.llm = ChatOpenAI(
            model=model,
            temperature=0,
            api_key=os.getenv("OPENAI_API_KEY")
        )

    def get_model(self):
        return self.llm