import os
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from app.core.state import AgentState
from app.core.nodes import intent_node, product_node, llm_node

# Definimos la ruta de la base de datos
base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
db_path = os.path.join(base_dir, "database.sqlite")

# Configuramos el flujo
workflow = StateGraph(AgentState)

# Usamos los nombres que coinciden con la lógica de tus funciones
workflow.add_node("intent", intent_node)
workflow.add_node("product", product_node)
workflow.add_node("llm", llm_node)

# Establecemos las conexiones
workflow.set_entry_point("intent")
workflow.add_edge("intent", "product")
workflow.add_edge("product", "llm")
workflow.add_edge("llm", END)

# Exportamos para el event_api
app_workflow = workflow