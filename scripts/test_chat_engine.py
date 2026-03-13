from dotenv import load_dotenv

from app.core.llm_client import LLMClient
from app.core.prompt_loader import PromptLoader
from app.core.chat_engine import ChatEngine

load_dotenv()

# cargar identidad
prompt_loader = PromptLoader()
identity = prompt_loader.load("identity.txt")

# crear cliente LLM
llm = LLMClient()

# crear engine
engine = ChatEngine(llm, identity)

print("\nOsvi está listo. Escribí 'salir' para terminar.\n")

while True:

    user_input = input("Cliente: ")

    if user_input.lower() == "salir":
        break

    response = engine.ask(user_input)

    print("\nOsvi:", response)
    print()