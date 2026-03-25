// --- 1. IDENTIDAD Y MEMORIA ---
let userId = localStorage.getItem("osvi_user_id");
if (!userId) {
    userId = "u_" + Math.floor(Date.now() / 1000) + "_" + Math.random().toString(36).substring(2, 7);
    localStorage.setItem("osvi_user_id", userId);
}

let customerData = JSON.parse(localStorage.getItem("osvi_customer_data")) || {
    nombre: "", telefono: "", localidad: "", email: ""
};

const saveCustomerData = () => localStorage.setItem("osvi_customer_data", JSON.stringify(customerData));

// --- 2. COMUNICACIÓN Y CHAT ---
async function sendChat() {
    const input = document.getElementById("messageInput");
    const text = input.value.trim();
    if (!text) return;

    showMessage(text, 'user');
    input.value = "";
    
    try {
        const response = await fetch("/chat", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ user_id: userId, message: text, customer_data: customerData })
        });
        const data = await response.json();
        if (data.response) {
            showMessage(data.response, 'bot');
            // Actualizamos el modal "por detrás" con lo que Osvi procesó
            handleAction(data, "chat_update");
        }
    } catch (err) {
        console.error("Error en chat:", err);
    }
}

async function sendEvent(payload) {
    try {
        const response = await fetch("/event", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });
        const result = await response.json();
        
        if (result.status === "success") {
            if (payload.type !== "view_cart" && result.response) {
                showMessage(result.response, 'bot');
            }
            handleAction(result, payload.type);
        }
    } catch (error) {
        console.error("❌ Error en el evento:", error);
    }
}

// --- 3. UI, MODAL Y CARRITO ---

function showMessage(text, sender = 'bot') {
    const chat = document.getElementById("chatBox");
    if (!chat) return;
    const p = document.createElement("p");
    let cleanText = text.replace("**Tú:** ", "").replace("🤖 ", "");
    p.innerHTML = cleanText.replace(/\n/g, '<br>');
    p.className = (sender === 'user') ? 'user-msg' : 'bot-msg';
    chat.appendChild(p);
    setTimeout(() => { chat.scrollTop = chat.scrollHeight; }, 50);
}

// Función principal para dibujar y controlar el Modal
function handleAction(result, eventType) {
    const action = result.action || {};
    const btnClear = document.getElementById("btnClearCart");
    const btnViewCart = document.getElementById("btnViewCart");
    const summaryBox = document.getElementById("summaryContent");

    // DIBUJAR EL RESUMEN (Si hay productos en la respuesta)
    if (action.products && summaryBox) {
        let html = `<div style="font-family: sans-serif; font-size: 14px; line-height: 1.5;">`;
        
        // Encabezado de Usuario
        html += `<div style="background: #f0f7ff; padding: 10px; border-radius: 8px; margin-bottom: 12px; border: 1px solid #d0e3ff; position: relative;">
                    <strong>📍 Datos de Envío:</strong>
                    <span onclick="window.editCustomerData()" style="position: absolute; right: 10px; top: 10px; color:#007bff; cursor:pointer; font-size:11px; text-decoration:underline;">Editar</span>
                    <div style="font-size: 12px; color: #555; margin-top: 4px;">
                        ${customerData.nombre || 'Sin nombre'} | ${customerData.telefono || ''}<br>
                        ${customerData.localidad || ''}
                    </div>
                 </div>`;

        html += `<h4 style="margin: 0 0 10px 0; border-bottom: 1px solid #eee; padding-bottom: 5px; color: #333;">Detalle del Pedido:</h4>`;

        // Listado de productos (Formato Unificado)
        action.products.forEach(p => {
            html += `<div style="margin-bottom: 6px; display: flex; justify-content: space-between; align-items: baseline;">
                        <span style="flex: 1;"><strong>${p.name}</strong> <small style="color:#777;">x${p.qty}</small></span>
                        <span style="font-family: monospace; font-weight: bold; margin-left: 10px;">$${p.subtotal.toLocaleString()}</span>
                    </div>`;
        });

        html += `<hr style="border: 0; border-top: 1px dashed #ccc; margin: 12px 0;">`;
        html += `<div style="text-align: right; font-size: 18px; color: #2c3e50;">
                    <strong>TOTAL: $${result.total ? result.total.toLocaleString() : '0'}</strong>
                 </div>`;
        html += `</div>`;

        summaryBox.innerHTML = html;

        // Actualizar link de WhatsApp
        const btnFinalWA = document.getElementById("btnFinalWhatsApp");
        if (btnFinalWA && action.url) btnFinalWA.href = action.url;
    }

    // Lógica de apertura del modal
    if (eventType === "view_cart") {
        if (!customerData.nombre || !customerData.telefono || !customerData.localidad) {
            document.getElementById("modalSummaryView").style.display = "none";
            document.getElementById("modalFormView").style.display = "block";
        } else {
            document.getElementById("modalFormView").style.display = "none";
            document.getElementById("modalSummaryView").style.display = "block";
        }
        document.getElementById("customerModal").style.display = "flex";
    }

    // Visibilidad de botones flotantes
    const hasItems = (result.cart_count > 0 || (action.products && action.products.length > 0));
    if (hasItems) {
        if (btnClear) btnClear.style.display = "block";
        if (btnViewCart) btnViewCart.style.display = "block";
    }
}

window.viewCart = function() {
    sendEvent({ user_id: userId, type: "view_cart", customer_data: customerData });
};

window.saveCustomerModal = function() {
    const name = document.getElementById("modalName").value.trim();
    const phone = document.getElementById("modalPhone").value.trim();
    const address = document.getElementById("modalAddress").value.trim();
    const email = document.getElementById("modalEmail").value.trim();

    if (!name || !phone || !address) {
        alert("Por favor, completá los datos mínimos (Nombre, Teléfono y Localidad).");
        return;
    }

    customerData = { nombre: name, telefono: phone, email: email, localidad: address };
    saveCustomerData();
    window.viewCart(); // Re-intentar ver el carrito ahora con datos
};

window.editCustomerData = function() {
    document.getElementById("modalName").value = customerData.nombre || "";
    document.getElementById("modalPhone").value = customerData.telefono || "";
    document.getElementById("modalEmail").value = customerData.email || "";
    document.getElementById("modalAddress").value = customerData.localidad || "";
    document.getElementById("modalSummaryView").style.display = "none";
    document.getElementById("modalFormView").style.display = "block";
};

window.closeCustomerModal = function() {
    document.getElementById("customerModal").style.display = "none";
};

window.addToCart = function(id, name) {
    sendEvent({
        user_id: userId,
        type: "add_to_cart",
        product_id: id,
        product_name: name,
        customer_data: customerData
    });
};

// --- INICIALIZACIÓN ---
document.addEventListener("DOMContentLoaded", () => {
    // Carga de categorías inicial
    fetch("/products").then(res => res.json()).then(data => {
        if (window.renderCategories) renderCategories(data.products);
    });

    // Check status inicial del carrito
    fetch(`/cart_status/${userId}`).then(res => res.json()).then(data => {
        if (data.count > 0) {
            document.getElementById("btnClearCart").style.display = "block";
            document.getElementById("btnViewCart").style.display = "block";
        }
    });

    const input = document.getElementById("messageInput");
    if (input) {
        input.addEventListener("keypress", (e) => { if (e.key === "Enter") sendChat(); });
    }
});