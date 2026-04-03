# AVEN: Ecosistema de Ventas Híbrido (Dental AI) 🦷🚀

**AVEN (Asistente Virtual Especializado en Odontología)** es un MVP diseñado para transformar la compra de insumos dentales en Córdoba.  
Integra la potencia de **LangGraph** y **OpenAI** para ofrecer una experiencia de compra dual: conversacional y tradicional.

---

## 🔗 Demo en Vivo
👉 [Probar la App en Render](https://tu-link-render.com)  
*(Nota: el backend puede tardar unos segundos en "despertar" en la versión gratuita de Render).*

---

## 🌟 Diferencial Tecnológico: Flujo Dual
A diferencia de un chatbot estático, **AVEN** permite:

- **Checkout Asistido (Wartie):**  
  Un agente inteligente que gestiona el carrito mediante *Function Calling*, validando productos en Supabase y confirmando pedidos en lenguaje natural (Cordobés profesional).

- **Checkout Directo (UI):**  
  Una interfaz reactiva que permite al usuario gestionar su pedido con botones, manteniendo sincronía total con el asistente.

---

## 🛠️ Stack Tecnológico
- **Core:** Python 3.10+ & FastAPI  
- **IA & Agentes:** LangGraph (gestión de estados), LangChain, OpenAI GPT-4o / Gemini  
- **Base de Datos:** Supabase (PostgreSQL) para catálogo, carritos y órdenes  
- **Frontend:** JavaScript moderno (ES6+), CSS3 dinámico y HTML5  
- **Infraestructura:** Render (Hosting & CI/CD)

---

## 🏗️ Arquitectura de la Solución
El proyecto utiliza un enfoque de **Agente de Estado (Stateful Agent)**.  
La inteligencia no está en el cliente, sino en el servidor, lo que permite que el mismo “cerebro” (Wartie) se conecte próximamente a **Telegram o WhatsApp** sin duplicar lógica de negocio.

---

## ⚙️ Instalación (Para Desarrolladores)

Si querés correr AVEN localmente o contribuir al proyecto:

```bash
# Clonar el repositorio
git clone https://github.com/warton-nova/AVEN.git
cd AVEN

# Configurar entorno
mv .env.example .env
# Completar credenciales (OpenAI, Supabase)

# Instalar dependencias
pip install -r requirements.txt

# Lanzar servidor
uvicorn main:app --reload
