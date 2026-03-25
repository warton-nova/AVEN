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

let lastCategoryClicked = "";


// --- 2. COMUNICACIÓN Y CHAT ---
// Nota: Usar "/chat" es correcto. El navegador completará la URL de Render automáticamente.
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
            
            // --- LA LÍNEA MÁGICA ---
            // Le pasamos 'data' (que ahora incluirá el nuevo 'action' con productos)
            // Usamos un tipo de evento inventado como 'chat_msg' para que handleAction sepa qué hacer
            handleAction(data, "chat_msg"); 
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
    
    setTimeout(() => {
        chat.scrollTop = chat.scrollHeight;
    }, 50);
}

window.viewCart = function() {
    if (!customerData.nombre || !customerData.telefono || !customerData.email || !customerData.localidad) {
        document.getElementById("modalSummaryView").style.display = "none";
        document.getElementById("modalFormView").style.display = "block";
        document.getElementById("customerModal").style.display = "flex";
        return;
    }

    sendEvent({
        user_id: userId,
        type: "view_cart",
        customer_data: customerData
    });
};

window.saveCustomerModal = function() {
    const name = document.getElementById("modalName").value.trim();
    const phone = document.getElementById("modalPhone").value.trim();
    const email = document.getElementById("modalEmail").value.trim();
    const address = document.getElementById("modalAddress").value.trim();

    if (!name || !phone || !email || !address) {
        alert("Por favor, completá los 4 campos.");
        return;
    }

    customerData = { nombre: name, telefono: phone, email: email, localidad: address };
    saveCustomerData();

    sendEvent({
        user_id: userId,
        type: "view_cart",
        customer_data: customerData
    });
};

window.editCustomerData = function() {
    document.getElementById("modalName").value = customerData.nombre || "";
    document.getElementById("modalPhone").value = customerData.telefono || "";
    document.getElementById("modalEmail").value = customerData.email || "";
    document.getElementById("modalAddress").value = customerData.localidad || "";
    
    document.getElementById("modalSummaryView").style.display = "none";
    document.getElementById("modalFormView").style.display = "block";
};

function handleAction(result, eventType) {
    const action = result.action || {};
    const btnClear = document.getElementById("btnClearCart");
    const btnViewCart = document.getElementById("btnViewCart");

    if (eventType === "view_cart" || eventType === "add_to_cart") {
        // Si es ver carrito, mostramos el modal
        if (eventType === "view_cart") {
            document.getElementById("modalFormView").style.display = "none";
            document.getElementById("modalSummaryView").style.display = "block";
            document.getElementById("customerModal").style.display = "flex";
        }

        const summaryBox = document.getElementById("summaryContent");
        
        // --- NUEVA LÓGICA PARA DIBUJAR EL PEDIDO ---
        if (summaryBox && action.products) {
            let tablaHTML = `<h4>Resumen de tu Pedido:</h4>
                             <table style="width:100%; border-collapse: collapse; font-size: 14px;">
                             <tr style="border-bottom: 1px solid #ddd; text-align: left;">
                                <th style="padding: 8px;">Prod.</th>
                                <th style="padding: 8px;">Cant.</th>
                                <th style="padding: 8px;">Subt.</th>
                             </tr>`;
            
            action.products.forEach(p => {
                tablaHTML += `
                    <tr style="border-bottom: 1px dotted #eee;">
                        <td style="padding: 8px;">${p.name}</td>
                        <td style="padding: 8px;">x${p.qty}</td>
                        <td style="padding: 8px;">$${p.subtotal.toLocaleString()}</td>
                    </tr>`;
            });

            tablaHTML += `</table>
                          <p style="text-align: right; font-weight: bold; margin-top: 10px; font-size: 16px;">
                            TOTAL: $${result.total.toLocaleString()}
                          </p>`;
            
            summaryBox.innerHTML = tablaHTML;
        }

        const btnFinalWA = document.getElementById("btnFinalWhatsApp");
        if (btnFinalWA && action.url) {
            btnFinalWA.href = action.url;
        }
    }

    // Lógica de visibilidad de botones
    if (eventType === "add_to_cart" || action.type === "open_whatsapp" || result.cart_count > 0) {
        if (btnClear) btnClear.style.display = "block";
        if (btnViewCart) btnViewCart.style.display = "block";
    }

    if (action.type === "clear_cart") {
        if (btnClear) btnClear.style.display = "none";
        if (btnViewCart) btnViewCart.style.display = "none";
    }
}

window.addToCart = function(id, name) {
    // Feedback visual instantáneo
    document.getElementById("btnViewCart").style.display = "block";
    document.getElementById("btnClearCart").style.display = "block";

    sendEvent({
        user_id: userId,
        type: "add_to_cart",
        product_id: id,
        product_name: name,
        customer_data: customerData
    });
};

// --- BORRA EL PEDIDO ---
async function clearCartRequest() {
    if (!confirm("¿Estás seguro de que quieres borrar todo el pedido?")) return;
    try {
        const response = await fetch("/clear_cart", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ user_id: userId, message: "clear_action" })
        });
        
        if (response.ok) {
            // 1. GENERAMOS UN NUEVO ID (Esto mata el historial anterior para siempre)
            userId = "u_" + Date.now(); 
            localStorage.setItem("osvi_user_id", userId);
            
            // 2. LIMPIEZA VISUAL
            const chatBox = document.getElementById("chatBox");
            if (chatBox) chatBox.innerHTML = ""; // Limpiamos la pantalla de chats viejos
            
            handleAction({action: {type: "clear_cart"}});
            
            // 3. MENSAJE DE REINICIO
            showMessage("¡Carrito vaciado! He reiniciado mi memoria. ¿Qué necesitás?", 'bot');
        }
    } catch (error) { console.error("Error al vaciar:", error); }
}


// --- 4. PRODUCTOS Y CATEGORÍAS ---

function renderProducts(products) {
    const productsDiv = document.getElementById("products");
    if (!productsDiv) return;
    productsDiv.innerHTML = ""; 

    products.forEach(p => {
        const nombre = p.nombre || "Producto";
        const precio = p.precio || "0";
        
        // Ajuste para asegurar que las imágenes siempre lleven el prefijo /web/
        let imgSrc = p.imagen || p.image || p.img || "product.jpg";
        if (!imgSrc.startsWith('http')) {
            // Limpiamos la ruta y forzamos que pase por la carpeta montada /web/
            const cleanPath = imgSrc.replace('images/', '').replace('/web/', '');
            imgSrc = `/web/images/${cleanPath}`;
        }

        const card = document.createElement("div");
        card.className = "product-card";
        card.innerHTML = `
            <div style="width:100%; height:110px; background:#f9f9f9; display:flex; align-items:center; justify-content:center;">
                <img src="${imgSrc}" onerror="this.src='/web/images/product.jpg'" style="max-width:100%; max-height:100%; object-fit:contain;">
            </div>
            <h4>${nombre}</h4>
            <p><strong>$${precio}</strong></p>
            <button class="btn-action btn-blue" style="padding: 8px; font-size: 11px; border-radius: 8px;" onclick="window.addToCart('${p.id}', '${nombre}')">Agregar +</button>
        `;
        productsDiv.appendChild(card);
    });
}


function renderCategories(products) {
    const categoriesDiv = document.getElementById("categories");
    if (!categoriesDiv) return;
    const categories = [...new Set(products.map(p => p.categoria))].filter(Boolean);
    categoriesDiv.innerHTML = categories.map(cat => {
        return `
            <div class="category-card" onclick="loadProductsByCategory('${cat}')">
                <img src="/web/images/${cat.toLowerCase()}.jpg" onerror="this.style.display='none'">
                <span>${cat.charAt(0).toUpperCase() + cat.slice(1)}</span>
            </div>
        `;
    }).join('');
}

window.loadProductsByCategory = async function(cat) {
    const res = await fetch("/products/category/" + cat);
    const data = await res.json();
    renderProducts(data.products);
    if (cat !== lastCategoryClicked) {
        sendEvent({ user_id: userId, type: "category_click", category: cat });
        lastCategoryClicked = cat;
    }
};

// --- 5. INICIALIZACIÓN ---

document.addEventListener("DOMContentLoaded", () => {
    fetch("/products")
        .then(res => res.json())
        .then(data => renderCategories(data.products));

    // REVISIÓN DE PERSISTENCIA: Si el usuario ya tiene ítems, mostramos botones
    fetch(`/cart_status/${userId}`)
        .then(res => res.json())
        .then(data => {
            if (data.status === "has_items" || (data.count && data.count > 0)) {
                document.getElementById("btnClearCart").style.display = "block";
                document.getElementById("btnViewCart").style.display = "block";
            }
        })
        .catch(err => console.log("Iniciando con carrito vacío."));

    const input = document.getElementById("messageInput");
    if (input) {
        input.addEventListener("keypress", (e) => { if (e.key === "Enter") sendChat(); });
    }

    const btnClear = document.getElementById("btnClearCart");
    if (btnClear) { btnClear.addEventListener("click", clearCartRequest); }
});