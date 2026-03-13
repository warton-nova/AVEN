import sys
import os
from dotenv import load_dotenv

# Verificación de identidad de desarrollador

# Importamos los cargadores de recursos
from app.core.llm_client import LLMClient
from app.core.prompt_loader import PromptLoader

def iniciar_asistente():
    # 1. Cargar configuración y recursos una sola vez
    load_dotenv()
    loader = PromptLoader()
    llm = LLMClient()
    
    # Intentamos cargar la identidad base
    try:
        identity = loader.load("identity.txt")
    except Exception as e:
        print(f"⚠️ Alerta: No se pudo cargar identity.txt: {e}")
        identity = "Eres un asistente amable."

    # 2. Capturar la versión deseada (por defecto 'estable')
    # Uso: python main.py [alfa | beta | estable]
    version = sys.argv[1].lower() if len(sys.argv) > 1 else "estable"

    print(f"\n--- 🤖 SISTEMA AVEN: Iniciando modo [{version.upper()}] ---")

    # 3. Selección Dinámica de Motor
    # Aquí importamos la clase ChatEngine según la versión elegida
    try:
        if version == "alfa":
            from app.core.chat_engine_alfa import ChatEngine
        elif version == "beta":
            from app.core.chat_engine_beta import ChatEngine
        elif version == "estable":
            from app.core.chat_engine import ChatEngine
        else:
            print(f"❌ Error: La versión '{version}' no es válida.")
            print("Opciones: alfa, beta, estable")
            return

        # 4. Instanciar y ejecutar el motor seleccionado
        engine = ChatEngine(llm, identity)
        
        print(f"Osvi ({version}) está listo. Escribí 'salir' para terminar.\n")

        while True:
            user_input = input("Cliente: ")
            if user_input.lower() in ["salir", "exit", "quit"]:
                break
            
            response = engine.ask(user_input)
            print(f"\nOsvi: {response}\n")

    except ImportError as e:
        print(f"❌ Error crítico: No se encontró el archivo para la versión '{version}'.")
        print(f"Detalle: {e}")
    except Exception as e:
        print(f"❌ Ocurrió un error inesperado: {e}")

if __name__ == "__main__":
    try:
        iniciar_asistente()
    except KeyboardInterrupt:
        print("\n\n👋 Saliendo de AVEN... ¡Hasta luego!")