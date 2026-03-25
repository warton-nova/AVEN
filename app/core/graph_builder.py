from langgraph.graph import StateGraph, END
from app.core.state import AgentState
from app.core.nodes import llm_node, tool_node

# Configuración del flujo
workflow = StateGraph(AgentState)

# Añadimos los nodos fundamentales
workflow.add_node("agent", llm_node)
workflow.add_node("tools", tool_node)

# Establecemos el punto de entrada
workflow.set_entry_point("agent")

# Lógica condicional: ¿El LLM llamó a una herramienta o terminó?
def should_continue(state):
    last_message = state["messages"][-1]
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

# El resultado de la herramienta vuelve al agente para que responda
workflow.add_edge("tools", "agent")

app_workflow = workflow.compile()