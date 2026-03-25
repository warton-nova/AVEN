import os
from langgraph.graph import StateGraph, END
from app.core.state import AgentState
from app.core.nodes import llm_node, tool_node

# --- 1. CONFIGURACIÓN DE RUTAS (SOLUCIÓN AL IMPORT ERROR) ---
# Definimos db_path aquí para que chat_api.py pueda importarlo sin fallar
base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
db_path = os.path.join(base_dir, "database.sqlite")

# --- 2. CONFIGURACIÓN DEL FLUJO (AGENT REACT) ---
workflow = StateGraph(AgentState)

# Añadimos los nodos: el Cerebro (agent) y el Ejecutor de Supabase (tools)
workflow.add_node("agent", llm_node)
workflow.add_node("tools", tool_node)

# El punto de entrada siempre es el agente
workflow.set_entry_point("agent")

# --- 3. LÓGICA DE DECISIÓN (CONDITIONAL EDGES) ---
def should_continue(state):
    last_message = state["messages"][-1]
    # Si el LLM generó llamadas a herramientas, vamos al nodo de herramientas
    if hasattr(last_message, "tool_calls") and last_message.tool_calls:
        return "tools"
    # Si no, terminamos la respuesta
    return END

workflow.add_conditional_edges(
    "agent",
    should_continue,
    {
        "tools": "tools",
        END: END
    }
)

# Después de usar la herramienta, SIEMPRE volvemos al agente para que procese los datos
workflow.add_edge("tools", "agent")

# --- 4. EXPORTACIÓN FINAL ---
app_workflow = workflow.compile()

# Exportamos db_path explícitamente para chat_api.py
__all__ = ["app_workflow", "db_path"]