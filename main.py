import sys
import os
import asyncio
from dotenv import load_dotenv

# Importamos el workflow y la ruta de la DB desde tu builder
from app.core.graph_builder import app_workflow, db_path
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

async def iniciar_asistente():
    # 1. Cargar configuración
    load_dotenv()
    
    # 2. Capturar la versión (Podés usar esto para cargar diferentes grafos en el futuro)
    version = sys.argv[1].lower() if len(sys.argv) > 1 else "estable"
    print(f"\n--- 🤖 SISTEMA AVEN: Iniciando modo [{version.upper()}] ---")
    print(f"--- 💾 Memoria activa en: {os.path.basename(db_path)} ---")

    # 3. Abrimos la conexión a la base de datos persistente
    async with AsyncSqliteSaver.from_conn_string(db_path) as memory:
        
        # 4. Compilamos el bot con la memoria
        app_bot = app_workflow.compile(checkpointer=memory)
        
        '''# ID de sesión fijo para la consola (podrías cambiarlo para probar chats nuevos)
        config = {"configurable": {"thread_id": "usuario_consola_01"}}
        print(f"\nOsvi ({version}) está listo. Escribí 'salir' para terminar.\n")'''

        # En lugar de un ID fijo, pedimos un nombre o ID
        cliente_id = input("Introduce ID de Cliente (ej: Juan o 1234): ")
        config = {"configurable": {"thread_id": cliente_id}}
        print(f"\nOsvi ({version}) hablando con {cliente_id}. 'salir' para terminar.\n")

        while True:
            # El input de Python es sincrónico, lo usamos normal
            user_input = input("Cliente: ")
            
            if user_input.lower() in ["salir", "exit", "quit"]:
                break

            # Preparamos la entrada para el grafo
            inputs = {"messages": [{"role": "user", "content": user_input}]}
            
            print("\nOsvi pensando...", end="\r")

            # 5. Ejecutamos el grafo de forma asíncrona
            # Usamos astream para poder capturar la respuesta final
            async for output in app_bot.astream(inputs, config=config):
                for node_name, state_update in output.items():
                    # Solo nos interesa mostrar el mensaje final del redactor/llm
                    if "messages" in state_update:
                        msg = state_update["messages"][-1]
                        
                        # Extraemos el contenido (robusto: dict o objeto)
                        content = msg.content if hasattr(msg, 'content') else msg.get('content')
                        
                        # Verificamos que sea el Asistente el que habla
                        is_ai = (hasattr(msg, 'type') and msg.type == 'ai') or \
                                (isinstance(msg, dict) and msg.get('role') == 'assistant')
                        
                        if content and is_ai:
                            # Imprimimos la respuesta final
                            print(f"\nOsvi: {content}\n")

    print("\n👋 Memoria guardada. ¡Hasta luego!")

if __name__ == "__main__":
    try:
        # En Python 3.13, asyncio.run es la forma estándar de iniciar
        asyncio.run(iniciar_asistente())
    except KeyboardInterrupt:
        print("\n\n👋 Saliendo de AVEN... ¡Hasta luego!")
    except Exception as e:
        print(f"❌ Error inesperado: {e}")