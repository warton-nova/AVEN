// --- 1. IDENTIDAD Y MEMORIA (Los 4 Fantásticos) ---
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

async function sendChat() {
    const input = document.getElementById("messageInput");
    const text = input.value.trim();
    if (!text) return;

    // CAPTURA DE NOMBRE
    if (!customerData.nombre || customerData.nombre.trim() === "") {
        customerData.nombre = text;
        saveCustomerData();
        showMessage(`**Tú:** ${text}`);
        input.value = "";
        setTimeout(() => {
            showMessage(`🤖 ¡Mucho gusto, **${text}**! Ya te anoté.`);
            setTimeout(() => {
                showMessage("📱 ¿Me podrías pasar un **número de teléfono** para coordinar la entrega?");
                input.placeholder = "Tu WhatsApp...";
            }, 600);
        }, 400);
        return;
    }

    // CAPTURA DE TELÉFONO
    if (!customerData.telefono || customerData.telefono.trim() === "") {
        customerData.telefono = text;
        saveCustomerData();
        showMessage(`**Tú:** ${text}`);
        input.value = "";
        setTimeout(() => {
            showMessage("✅ ¡Perfecto! Ya tengo tus datos.");
            setTimeout(() => {
                showMessage("🛒 Ahora sí, dale clic al botón **Ver mi pedido** para confirmar.");
                input.placeholder = "Pregúntame algo...";
            }, 600);
        }, 400);
        return;
    }

    // ENVÍO NORMAL AL SERVIDOR
    showMessage(`**Tú:** ${text}`);
    input.value = "";
    try {
        const response = await fetch("/chat", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ user_id: userId, message: text, customer_data: customerData })
        });
        const data = await response.json();
        if (data.response) showMessage(data.response);
    } catch (err) {
        console.error("Error en chat:", err);
    }
}

async function sendEvent(data) {
    try {
        const response = await fetch("/event", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(data)
        });
        const result = await response.json();
        if (result.response) showMessage("🤖 " + result.response);
        if (result.action) handleAction(result);
    } catch (error) {
        console.error("❌ Error en el evento:", error);
    }
}

// --- 3. UI, RENDER Y CARRITO ---

// --- FUNCIÓN PARA VER CARRITO (ABRE MODAL O ENVÍA) ---
window.viewCart = function() {
    // Si falta CUALQUIERA de los 4, abrimos modal
    if (!customerData.nombre || !customerData.telefono || !customerData.email || !customerData.localidad) {
        document.getElementById("customerModal").style.display = "flex";
        return;
    }

    // Si ya están, enviamos el evento para ver el resumen
    sendEvent({
        user_id: userId,
        type: "view_cart",
        customer_data: customerData
    });
};

// --- FUNCIÓN PARA GUARDAR DATOS DEL MODAL ---
window.saveCustomerModal = function() {
    const name = document.getElementById("modalName").value.trim();
    const phone = document.getElementById("modalPhone").value.trim();
    const email = document.getElementById("modalEmail").value.trim();
    const address = document.getElementById("modalAddress").value.trim();

    if (!name || !phone || !email || !address) {
        alert("Por favor, completá los 4 campos.");
        return;
    }

    // Actualizamos memoria
    customerData = { nombre: name, telefono: phone, email: email, localidad: address };
    saveCustomerData();

    document.getElementById("customerModal").style.display = "none";

    // Confirmación visual en el chat con el botón de corregir
    showMessage(`🤖 ¡Gracias **${name}**! Ya agendé tu entrega en **${address}**.`);
    showMessage(`💡 _¿Algún dato está mal?_ <button onclick="window.editCustomerData()" style="padding:2px 8px; font-size:11px; cursor:pointer; border-radius:4px; border:1px solid #ccc;">✏️ Corregir mis datos</button>`);

    // Disparamos el resumen del pedido
    sendEvent({
        user_id: userId,
        type: "view_cart",
        customer_data: customerData
    });
};

// --- FUNCIÓN PARA EDITAR (RE-ABRE MODAL CON DATOS) ---
window.editCustomerData = function() {
    document.getElementById("modalName").value = customerData.nombre || "";
    document.getElementById("modalPhone").value = customerData.telefono || "";
    document.getElementById("modalEmail").value = customerData.email || "";
    document.getElementById("modalAddress").value = customerData.localidad || "";
    
    const btn = document.getElementById("btnModalSave");
    if (btn) btn.innerText = "Actualizar Datos 💾";
    
    document.getElementById("customerModal").style.display = "flex";
};

function showMessage(text) {
    const chat = document.getElementById("chatBox");
    if (!chat) return;
    const p = document.createElement("p");
    p.innerHTML = text.replace(/\n/g, '<br>');
    chat.appendChild(p);
    chat.scrollTop = chat.scrollHeight;
}

function handleAction(result) {
    const btnWA = document.getElementById("btnSendWhatsApp");
    const btnClear = document.getElementById("btnClearCart");
    if (!btnWA || !btnClear) return;

    const action = result.action || {};
    if (!action.type || action.type === "clear_cart") {
        btnWA.style.display = "none";
        btnClear.style.display = "none";
        return;
    }

    if (action.type === "open_whatsapp") {
        btnWA.href = action.url;
        btnWA.innerText = `🚀 Enviar Pedido (${action.count} ${action.count === 1 ? 'item' : 'items'})`;
        btnWA.style.display = "block";
        btnClear.style.display = "block";
    }
}


window.addToCart = function(id, name) {
    // 1. Hacemos aparecer el botón azul al primer clic
    const btnBlue = document.getElementById("btnViewCart");
    if (btnBlue) {
        btnBlue.style.display = "block"; 
        // Opcional: un efectito para que se note que apareció
        btnBlue.style.animation = "fadeIn 0.5s"; 
    }

    // 2. Enviamos el evento al servidor como siempre
    sendEvent({
        user_id: userId,
        type: "add_to_cart",
        product_id: id,
        product_name: name
    });
};


async function clearCartRequest() {
    if (!confirm("¿Estás seguro de que quieres borrar todo el pedido?")) return;
    try {
        const response = await fetch("/clear_cart", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ user_id: userId, message: "clear_action" })
        });
        if (response.ok) {
            // OCULTAMOS TODO
            document.getElementById("btnSendWhatsApp").style.display = "none";
            document.getElementById("btnClearCart").style.display = "none";
            document.getElementById("btnViewCart").style.display = "none"; // <--- AGREGÁ ESTA LÍNEA
            
            showMessage("🤖 Pedido vaciado. ¡Limpio y listo para empezar de nuevo!");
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
        let imgSrc = p.imagen || p.image || p.img || "images/product.jpg";
        if (!imgSrc.startsWith('http') && !imgSrc.startsWith('/web/')) {
            imgSrc = "/web/" + (imgSrc.startsWith('images/') ? imgSrc : "images/" + imgSrc);
        }

        const card = document.createElement("div");
        card.className = "product-card";
        card.innerHTML = `
            <div style="width:100%; height:150px; background:#f9f9f9; display:flex; align-items:center; justify-content:center;">
                <img src="${imgSrc}" onerror="this.src='/web/images/product.jpg'" style="max-width:100%; max-height:100%; object-fit:contain;">
            </div>
            <h4>${nombre}</h4>
            <p><strong>$${precio}</strong></p>
            <button class="btn-add" onclick="addToCart('${p.id}', '${nombre}')">Agregar +</button>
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

    const input = document.getElementById("messageInput");
    if (input) {
        input.addEventListener("keypress", (e) => { if (e.key === "Enter") sendChat(); });
    }

    const btnClear = document.getElementById("btnClearCart");
    if (btnClear) { btnClear.addEventListener("click", clearCartRequest); }
});