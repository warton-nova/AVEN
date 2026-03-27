// --- 1. IDENTIDAD Y MEMORIA (Blindado para Incógnito) ---
let userId;
try {
    userId = localStorage.getItem("osvi_user_id");
} catch (e) {
    userId = null;
}

if (!userId) {
    userId = "u_" + Math.floor(Date.now() / 1000) + "_" + Math.random().toString(36).substring(2, 7);
    try {
        localStorage.setItem("osvi_user_id", userId);
    } catch (e) {
        console.warn("LocalStorage bloqueado, usando ID en memoria");
    }
}

let customerData = { nombre: "", telefono: "", localidad: "", email: "" };
try {
    const savedData = localStorage.getItem("osvi_customer_data");
    if (savedData) customerData = JSON.parse(savedData);
} catch (e) {
    console.warn("No se pudo cargar customerData");
}

const saveCustomerData = () => {
    try {
        localStorage.setItem("osvi_customer_data", JSON.stringify(customerData));
    } catch (e) {
        console.warn("No se pudo guardar customerData");
    }
};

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
    
    if (sender === 'bot' && typeof marked !== 'undefined') {
        p.innerHTML = marked.parse(cleanText);
    } else {
        p.innerHTML = cleanText.replace(/\n/g, '<br>');
    }
    
    p.className = (sender === 'user') ? 'user-msg' : 'bot-msg';
    chat.appendChild(p);
    setTimeout(() => { chat.scrollTop = chat.scrollHeight; }, 50);
}

function handleAction(result, eventType) {
    const action = result.action || {};
    const btnClear = document.getElementById("btnClearCart");
    const btnViewCart = document.getElementById("btnViewCart");
    const summaryBox = document.getElementById("summaryContent");

    if (action.products && summaryBox) {
        // Usar nro_pedido del servidor o generar uno basado en el userId actual
        const nroPedidoGuardado = (action.products[0] && action.products[0].nro_pedido) 
                                  ? action.products[0].nro_pedido 
                                  : (userId ? userId.slice(-4).toUpperCase() : "TEMP");

        let html = `<div style="font-family: sans-serif; font-size: 14px;">`;
        
        html += `<div style="background: #f8f9fa; padding: 12px; border-radius: 8px; margin-bottom: 15px; border: 1px solid #eee;">
                    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px;">
                        <span style="font-weight: bold; color: #007bff;">Pedido #ORD-${nroPedidoGuardado}</span>
                        <span onclick="window.editCustomerData()" style="color:#007bff; cursor:pointer; font-size:11px; text-decoration:underline;">Editar datos</span>
                    </div>
                    <div style="font-size: 12px; color: #666;">
                        <strong>Cliente:</strong> ${customerData.nombre || 'Invitado'}<br>
                        <strong>Entrega:</strong> ${customerData.localidad || 'A convenir'}
                    </div>
                 </div>`;

        html += `<table style="width: 100%; border-collapse: collapse; margin-bottom: 15px;">
                    <thead>
                        <tr style="border-bottom: 2px solid #eee; text-align: left; font-size: 12px; color: #888;">
                            <th style="padding: 8px 0;">PRODUCTO</th>
                            <th style="padding: 8px 0; text-align: center;">CANT.</th>
                            <th style="padding: 8px 0; text-align: right;">SUBTOTAL</th>
                        </tr>
                    </thead>
                    <tbody>`;

        action.products.forEach(p => {
            const subtotalNum = Number(p.subtotal) || 0;
            html += `<tr style="border-bottom: 1px solid #f9f9f9;">
                        <td style="padding: 10px 0;"><strong>${p.name}</strong></td>
                        <td style="padding: 10px 0; text-align: center;">${p.qty}</td>
                        <td style="padding: 10px 0; text-align: right; font-family: monospace;">$${subtotalNum.toLocaleString()}</td>
                    </tr>`;
        });

        html += `</tbody></table>`;

        const totalNum = Number(result.total) || 0;
        html += `<div style="display: flex; justify-content: space-between; align-items: center; background: #2c3e50; color: white; padding: 12px; border-radius: 6px;">
                    <span style="font-weight: bold; letter-spacing: 1px;">TOTAL ESTIMADO</span>
                    <span style="font-size: 20px; font-weight: bold;">$${totalNum.toLocaleString()}</span>
                 </div></div>`;
        
        summaryBox.innerHTML = html;

        const btnFinalWA = document.getElementById("btnFinalWhatsApp");
        if (btnFinalWA && action.url) btnFinalWA.href = action.url;
    }

    if (eventType === "view_cart") {
        const hasData = (customerData.nombre && customerData.telefono && customerData.localidad);
        document.getElementById("modalFormView").style.display = hasData ? "none" : "block";
        document.getElementById("modalSummaryView").style.display = hasData ? "block" : "none";
        document.getElementById("customerModal").style.display = "flex";
    }

    const hasItems = (result.cart_count > 0 || (action.products && action.products.length > 0));
    if (btnClear) btnClear.style.display = hasItems ? "block" : "none";
    if (btnViewCart) btnViewCart.style.display = hasItems ? "block" : "none";
}

// --- 4. RENDERIZADO DE CATÁLOGO ---
function renderCategories(products) {
    const categoriesDiv = document.getElementById("categories");
    if (!categoriesDiv) return;
    const categories = [...new Set(products.map(p => p.categoria))].filter(Boolean);
    categoriesDiv.innerHTML = categories.map(cat => `
        <div class="category-card" onclick="window.loadProductsByCategory('${cat}')" style="cursor:pointer; display:inline-block; margin-right:15px; text-align:center;">
            <div style="width:60px; height:60px; border-radius:50%; overflow:hidden; border:2px solid #eee; margin-bottom:5px;">
                <img src="/web/images/${cat.toLowerCase()}.jpg" onerror="this.src='/web/images/product.jpg'" style="width:100%; height:100%; object-fit:cover;">
            </div>
            <span style="font-size:12px; font-weight:bold;">${cat}</span>
        </div>
    `).join('');
}

function renderProducts(products) {
    const productsDiv = document.getElementById("products");
    if (!productsDiv) return;
    productsDiv.innerHTML = ""; 

    products.forEach(p => {
        const nombre = p.nombre || "Producto";
        const precio = Number(p.precio) || 0;
        let imgSrc = p.imagen || "/web/images/product.jpg";
        
        if (!imgSrc.startsWith('http') && !imgSrc.startsWith('/web/')) {
            imgSrc = `/web/images/${imgSrc.split('/').pop()}`;
        }

        const card = document.createElement("div");
        card.className = "product-card";
        card.innerHTML = `
            <div style="width:100%; height:120px; background:#fff; display:flex; align-items:center; justify-content:center; margin-bottom:10px;">
                <img src="${imgSrc}" onerror="this.src='/web/images/product.jpg'" style="max-width:100%; max-height:100%; object-fit:contain;">
            </div>
            <h4 style="font-size:14px; margin:5px 0;">${nombre}</h4>
            <p style="color:#2c3e50; font-weight:bold;">$${precio.toLocaleString()}</p>
            <button class="btn-action btn-blue" onclick="window.addToCart('${p.id}', '${nombre}')" style="width:100%; padding:8px; font-size:12px;">Agregar +</button>
        `;
        productsDiv.appendChild(card);
    });
}

window.loadProductsByCategory = async function(cat) {
    const res = await fetch("/products/category/" + cat);
    const data = await res.json();
    renderProducts(data.products);
};

// --- 5. ACCIONES GLOBALES ---
window.viewCart = function() {
    sendEvent({ user_id: userId, type: "view_cart", customer_data: customerData });
};

window.saveCustomerModal = async function() {
    const name = document.getElementById("modalName").value.trim();
    const phoneInput = document.getElementById("modalPhone").value.trim();
    const phone = phoneInput.replace(/\D/g, ''); 
    const address = document.getElementById("modalAddress").value.trim();
    const email = document.getElementById("modalEmail").value.trim();

    if (!name || !phone || !address) {
        alert("Por favor, completá los datos mínimos (Nombre, Teléfono y Localidad).");
        return;
    }

    const ahora = new Date();
    const nroUnico = `${ahora.getDate()}${ahora.getMinutes()}${Math.random().toString(36).substring(2, 4).toUpperCase()}`;

    const oldId = userId; 
    const newId = "cel_" + phone;

    // Migrar carrito al nuevo ID (celular)
    try {
        await fetch("/migrate_cart", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ 
                old_id: oldId, 
                new_id: newId, 
                nro_pedido: nroUnico
            })
        });
        
        userId = newId;
        localStorage.setItem("osvi_user_id", userId);
    } catch (err) {
        console.error("❌ Error migrando identidad:", err);
    }

    customerData = { nombre: name, telefono: phone, email: email, localidad: address };
    saveCustomerData();
    
    // Llamamos a viewCart para que handleAction actualice la vista al resumen
    window.viewCart(); 
};

window.editCustomerData = function() {
    document.getElementById("modalName").value = customerData.nombre || "";
    document.getElementById("modalPhone").value = customerData.telefono || "";
    document.getElementById("modalEmail").value = customerData.email || "";
    document.getElementById("modalAddress").value = customerData.localidad || "";
    document.getElementById("modalSummaryView").style.display = "none";
    document.getElementById("modalFormView").style.display = "block";
    document.getElementById("customerModal").style.display = "flex";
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

window.vaciarPedido = async function() {
    if (!confirm("¿Estás seguro de que querés borrar todo tu pedido?")) return;
    try {
        const response = await fetch("/clear_cart", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ user_id: userId, message: "vaciado_manual" })
        });
        const result = await response.json();
        if (result.status === "success") {
            alert("Pedido vaciado.");
            location.reload(); 
        }
    } catch (error) {
        console.error("❌ Error vaciando pedido:", error);
    }
};

// --- 6. INICIALIZACIÓN ---
document.addEventListener("DOMContentLoaded", () => {
    // Carga inicial de productos
    fetch("/products").then(res => res.json()).then(data => {
        if(data.products) {
            renderCategories(data.products);
            renderProducts(data.products);
        }
    });

    // Sincronización inicial del estado del carrito
    const checkCartStatus = async () => {
        try {
            const res = await fetch(`/cart_status/${userId}`);
            const data = await res.json();
            if (data.count > 0) {
                // Si ya tiene items, pedimos el resumen al servidor
                sendEvent({ user_id: userId, type: "view_cart", customer_data: customerData });
            }
        } catch (err) { console.error("❌ Error en sync inicial:", err); }
    };

    checkCartStatus();

    const input = document.getElementById("messageInput");
    if (input) {
        input.addEventListener("keypress", (e) => { if (e.key === "Enter") sendChat(); });
    }
});