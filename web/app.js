// --- 1. LÓGICA DE IDENTIDAD AUTOMÁTICA ---
let userId = localStorage.getItem("osvi_user_id");

if (!userId) {
    // Generamos un ID único para este navegador
    userId = "u_" + Math.floor(Date.now() / 1000) + "_" + Math.random().toString(36).substring(2, 7);
    localStorage.setItem("osvi_user_id", userId);
    console.log("✨ Nueva sesión creada:", userId);
} else {
    console.log("👋 Sesión recuperada:", userId);
}

// Variables de control
let lastCategoryClicked = "";
let lastProductClicked = "";

// -------------------------
// LÓGICA DE ACCIONES (Botones Dinámicos)
// -------------------------

function handleAction(result) {
    const btnWA = document.getElementById("btnSendWhatsApp");
    const btnClear = document.getElementById("btnClearCart");
    if (!btnWA || !btnClear) return;

    const action = result.action || {};

    // 1. Si la acción es borrar o no hay productos: Ocultar ambos
    if (!action.type || action.type === "clear_cart") {
        btnWA.style.display = "none";
        btnClear.style.display = "none";
        return;
    }

    // 2. Si hay productos: Mostrar WhatsApp y Vaciar
    if (action.type === "open_whatsapp") {
        const count = action.count || 0;
        
        btnWA.href = action.url;
        btnWA.innerText = `🚀 Enviar Pedido (${count} ${count === 1 ? 'item' : 'items'})`;
        btnWA.style.display = "block";
        btnClear.style.display = "block";
        
        // Efecto visual
        [btnWA, btnClear].forEach(btn => {
            btn.style.transform = "scale(1.05)";
            setTimeout(() => btn.style.transform = "scale(1)", 150);
        });
    }
}

// -------------------------
// BOTÓN VACIAR
// -------------------------

async function clearCartRequest() {
    if (!confirm("¿Estás seguro de que quieres borrar todo el pedido?")) return;

    try {
        const response = await fetch("/clear_cart", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ user_id: userId, message: "clear_action" })
        });

        if (response.ok) {
            document.getElementById("btnSendWhatsApp").style.display = "none";
            document.getElementById("btnClearCart").style.display = "none";
            showMessage("🤖 Pedido vaciado. ¡Limpio y listo para empezar de nuevo!");
        }
    } catch (error) {
        console.error("Error al vaciar:", error);
    }
}

// -------------------------
// COMUNICACIÓN API
// -------------------------

async function sendChat() {
    const input = document.getElementById("messageInput");
    if (!input || !input.value.trim()) return;
    
    const message = input.value;
    showMessage("👤 " + message);
    input.value = "";

    try {
        const response = await fetch("/chat", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ user_id: userId, message: message })
        });
        const result = await response.json();
        showMessage("🤖 " + result.response);
        handleAction(result);
    } catch (error) {
        console.error("Error en chat:", error);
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
        console.log("Respuesta de Osvi al evento:", result);

        // Si el servidor trae una respuesta de texto, la mostramos
        if (result.response) {
            showMessage("🤖 " + result.response);
        }

        // Si el servidor trae una acción (mostrar/ocultar botones), la ejecutamos
        if (result.action) {
            handleAction(result);
        }
    } catch (error) {
        console.error("❌ Error en el evento:", error);
    }
}

// -------------------------
// UI & RENDER
// -------------------------

function showMessage(text) {
    const chat = document.getElementById("chatBox");
    if (!chat) return;
    const p = document.createElement("p");
    p.innerHTML = text.replace(/\n/g, '<br>');
    chat.appendChild(p);
    chat.scrollTop = chat.scrollHeight;
}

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
                <img src="${imgSrc}" 
                     onerror="this.src='/web/images/product.jpg'" 
                     style="max-width:100%; max-height:100%; object-fit:contain;">
            </div>
            <h4>${nombre}</h4>
            <p><strong>$${precio}</strong></p>
            <button class="btn-add" onclick="addToCart('${p.id}', '${nombre}')">Agregar +</button>
        `;
        productsDiv.appendChild(card);
    });
}

// -------------------------
// FUNCIONES GLOBALES (Window)
// -------------------------

window.addToCart = function(id, name) {
    sendEvent({
        user_id: userId,
        type: "add_to_cart",
        product_id: id,
        product_name: name
    });
};

// ESTA ES LA FUNCIÓN QUE FALTABA
window.viewCart = async function() {
    console.log("🛒 Ejecutando viewCart para el usuario:", userId);
    
    // Feedback visual opcional
    const chat = document.getElementById("chatBox");
    if (chat) {
        const p = document.createElement("p");
        p.style.fontStyle = "italic";
        p.style.color = "#888";
        p.innerHTML = "🤖 <i>Osvi está revisando tu pedido...</i>";
        chat.appendChild(p);
        chat.scrollTop = chat.scrollHeight;
    }

    await sendEvent({
        user_id: userId,
        type: "view_cart"
    });
};

window.loadProductsByCategory = async function(cat) {
    const res = await fetch("/products/category/" + cat);
    const data = await res.json();
    renderProducts(data.products);
    
    if (cat !== lastCategoryClicked) {
        sendEvent({ user_id: userId, type: "category_click", category: cat });
        lastCategoryClicked = cat;
    }
};

function renderCategories(products) {
    const categoriesDiv = document.getElementById("categories");
    if (!categoriesDiv) return;
    
    const categories = [...new Set(products.map(p => p.categoria))].filter(Boolean);
    categoriesDiv.innerHTML = categories.map(cat => {
        const catImg = `/web/images/${cat.toLowerCase()}.jpg`;
        return `
            <div class="category-card" onclick="loadProductsByCategory('${cat}')">
                <img src="${catImg}" onerror="this.style.display='none'">
                <span>${cat.charAt(0).toUpperCase() + cat.slice(1)}</span>
            </div>
        `;
    }).join('');
}

// -------------------------
// INIT
// -------------------------

document.addEventListener("DOMContentLoaded", () => {
    fetch("/products")
        .then(res => res.json())
        .then(data => renderCategories(data.products));

    const input = document.getElementById("messageInput");
    if (input) {
        input.addEventListener("keypress", (e) => { if (e.key === "Enter") sendChat(); });
    }

    const btnClear = document.getElementById("btnClearCart");
    if (btnClear) {
        btnClear.addEventListener("click", clearCartRequest);
    }
});