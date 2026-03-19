import asyncio
import os
from dotenv import load_dotenv

# Cargamos variables de entorno
load_dotenv()

from app.core.graph_builder import app_workflow, db_path
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

async def simular_chat():
    print(f"--- 🚀 TEST DE MEMORIA ASÍNCRONA (DB: {db_path}) ---")
    
    # 1. Abrimos la conexión a la DB correctamente usando el context manager
    async with AsyncSqliteSaver.from_conn_string(db_path) as memory:
        
        # 2. Compilamos el bot DENTRO del contexto de la memoria
        app_bot = app_workflow.compile(checkpointer=memory)
        
        # ID de sesión único para este test
        config = {"configurable": {"thread_id": "cliente_test_999"}}

        # --- MENSAJE 1 ---
        pregunta1 = "¿Precio de la resina filtek?"
        inputs1 = {"messages": [{"role": "user", "content": pregunta1}]}
        print(f"\n👤 USUARIO: {pregunta1}")
        
        async for output in app_bot.astream(inputs1, config=config):
            for node, update in output.items():
                if "messages" in update:
                    # Obtenemos el último mensaje del nodo
                    msg = update["messages"][-1]
                    
                    # Extracción segura: intenta .content (objeto) o .get('content') (dict)
                    content = msg.content if hasattr(msg, 'content') else msg.get('content')
                    
                    # Solo imprimimos si es un mensaje de la IA (asistente)
                    is_ai = (hasattr(msg, 'type') and msg.type == 'ai') or (isinstance(msg, dict) and msg.get('role') == 'assistant')
                    
                    if content and is_ai:
                        print(f"🤖 BOT ({node}): {content}")

        # --- MENSAJE 2 (Probando la memoria) ---
        await asyncio.sleep(1)
        pregunta2 = "¿Y tenés stock?"
        inputs2 = {"messages": [{"role": "user", "content": pregunta2}]}
        print(f"\n👤 USUARIO: {pregunta2}")
        
        async for output in app_bot.astream(inputs2, config=config):
            for node, update in output.items():
                if "messages" in update:
                    msg = update["messages"][-1]
                    
                    # Misma extracción segura para el segundo mensaje
                    content = msg.content if hasattr(msg, 'content') else msg.get('content')
                    
                    is_ai = (hasattr(msg, 'type') and msg.type == 'ai') or (isinstance(msg, dict) and msg.get('role') == 'assistant')
                    
                    if content and is_ai:
                        print(f"🤖 BOT ({node}): {content}")

    print("\n--- ✅ TEST FINALIZADO Y DB CERRADA ---")

if __name__ == "__main__":
    # Ejecutamos el loop de asyncio
    asyncio.run(simular_chat())