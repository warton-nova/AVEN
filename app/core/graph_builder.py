import os
from langgraph.graph import StateGraph, END
from app.core.state import AgentState
from app.core.nodes import llm_node, tool_node

# --- 1. CONFIGURACIÓN DE RUTAS ---
base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
db_path = os.path.join(base_dir, "database.sqlite")

# --- 2. CONFIGURACIÓN DEL FLUJO (AGENT REACT) ---
workflow = StateGraph(AgentState)

workflow.add_node("agent", llm_node)
workflow.add_node("tools", tool_node)

workflow.set_entry_point("agent")

# --- 3. LÓGICA DE DECISIÓN ---
def should_continue(state):
    last_message = state["messages"][-1]
    # Verificamos si hay llamadas a herramientas (Tool Calls)
    if hasattr(last_message, "tool_calls") and last_message.tool_calls:
        return "tools"
    return END

workflow.add_conditional_edges(
    "agent",
    should_continue,
    {
        "tools": "tools",
        END: END
    }
)

workflow.add_edge("tools", "agent")

# --- 4. EXPORTACIÓN ---
# IMPORTANTE: Exportamos el workflow SIN .compile() 
# para que chat_api pueda compilarlo con su propio checkpointer.
app_workflow = workflow

__all__ = ["app_workflow", "db_path"]