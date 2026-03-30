from typing import Annotated, TypedDict, List, Optional, Union
from langgraph.graph.message import add_messages

class AgentState(TypedDict):
    # 1. Memoria de Conversación
    # Usamos Annotated con add_messages para que LangGraph maneje el historial solo.
    messages: Annotated[List[Union[dict, any]], add_messages]

    # --- IDENTIDAD TÉCNICA (VITAL PARA SYNC) ---
    user_id: str                     # El ID técnico u_177... que viene del Frontend
    customer_info: dict              # Informacion del cliente, los 4 Fantasticos

    # --- CANAL DE ORIGEN ---
    channel: str                     # Valores posibles: "web" o "telegram"

    # 2. Información de Negocio (Estado del motor de búsqueda)
    intent: str                      # Ejemplo: "search", "add_to_cart", "greet"
    found_products: List[dict]       # Lista de productos encontrados en el catálogo
    last_category: Optional[str]     # Categoría actual para mantener el contexto
    
    # 3. Gestión de Pedido (Carrito de Compras)
    # Guardamos los nombres exactos de los productos para luego buscar su precio real
    cart: List[str]                  
    total_price: float               # Suma total acumulada del pedido actual
    
    # 4. Control Lógico y Banderas
    is_price_query: bool             # Indica si el usuario consultó específicamente precios
    needs_llm: bool                  # Define si la respuesta la genera el LLM o es directa
    
    # 5. Datos de Cliente (Preparado para CRM/Airtable)
    customer_info: Optional[dict]    # Datos del perfil del usuario (nombre, zona, etc.)