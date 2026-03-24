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
                showMessage("🤖 " + result.response);
            }
            handleAction(result, payload.type);
        }
    } catch (error) {
        console.error("❌ Error en el evento:", error);
    }
}

// --- 3. UI, MODAL Y CARRITO ---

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
    
    const btn = document.getElementById("btnModalSave");
    if (btn) btn.innerText = "Actualizar Datos 💾";
};

function handleAction(result, eventType) {
    const action = result.action || {};

    // CASO A: Resumen en el Modal (Aquí es donde el usuario confirma y envía)
    if (eventType === "view_cart") {
        document.getElementById("modalFormView").style.display = "none";
        document.getElementById("modalSummaryView").style.display = "block";
        document.getElementById("customerModal").style.display = "flex";

        const summaryBox = document.getElementById("summaryContent");
        if (summaryBox && result.response) {
            summaryBox.innerHTML = result.response.replace(/\n/g, "<br>");
        }

        // Este es el ÚNICO botón de WhatsApp que ahora importa
        const btnFinalWA = document.getElementById("btnFinalWhatsApp");
        if (btnFinalWA && action.url) {
            btnFinalWA.href = action.url;
        }
        return; 
    }

    // CASO B: Al agregar productos, solo mostramos los botones de control
    if (action.type === "open_whatsapp") {
        const btnClear = document.getElementById("btnClearCart");
        const btnBlue = document.getElementById("btnViewCart");

        if (btnClear) btnClear.style.display = "block";
        if (btnBlue) btnBlue.style.display = "block";
    }

    // CASO C: Limpieza
    if (action.type === "clear_cart") {
        if(document.getElementById("btnClearCart")) document.getElementById("btnClearCart").style.display = "none";
        if(document.getElementById("btnViewCart")) document.getElementById("btnViewCart").style.display = "none";
    }
}

function showMessage(text) {
    const chat = document.getElementById("chatBox");
    if (!chat) return;
    const p = document.createElement("p");
    p.innerHTML = text.replace(/\n/g, '<br>');
    chat.appendChild(p);
    chat.scrollTop = chat.scrollHeight;
}

window.addToCart = function(id, name) {
    // Feedback visual inmediato: mostrar botones de gestión
    const btnBlue = document.getElementById("btnViewCart");
    const btnClear = document.getElementById("btnClearCart");
    
    if (btnBlue) btnBlue.style.display = "block";
    if (btnClear) btnClear.style.display = "block";

    sendEvent({
        user_id: userId,
        type: "add_to_cart",
        product_id: id,
        product_name: name,
        customer_data: customerData // Enviamos esto para que el servidor calcule el link preventivamente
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
            handleAction({action: {type: "clear_cart"}});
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
        
        // CORRECCIÓN DE IMAGEN: Evitamos duplicar /web/ o /images/
        let imgSrc = p.imagen || p.image || p.img || "product.jpg";
        if (!imgSrc.startsWith('http')) {
            const cleanPath = imgSrc.replace('images/', '').replace('/web/', '');
            imgSrc = `/web/images/${cleanPath}`;
        }

        const card = document.createElement("div");
        card.className = "product-card";
        card.innerHTML = `
            <div style="width:100%; height:150px; background:#f9f9f9; display:flex; align-items:center; justify-content:center;">
                <img src="${imgSrc}" onerror="this.src='/web/images/product.jpg'" style="max-width:100%; max-height:100%; object-fit:contain;">
            </div>
            <h4>${nombre}</h4>
            <p><strong>$${precio}</strong></p>
            <button class="btn-add" onclick="window.addToCart('${p.id}', '${nombre}')">Agregar +</button>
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
    // A. Cargar Categorías
    fetch("/products")
        .then(res => res.json())
        .then(data => renderCategories(data.products));

    // B. CHEQUEAR CARRITO EXISTENTE AL ENTRAR
    fetch(`/cart_status/${userId}`)
        .then(res => res.json())
        .then(data => {
            if (data.status === "has_items") {
                // Si el servidor dice que hay items, mostramos los botones
                const btnWA = document.getElementById("btnSendWhatsApp");
                const btnClear = document.getElementById("btnClearCart");
                const btnBlue = document.getElementById("btnViewCart");

                if (btnWA) {
                    btnWA.style.display = "block";
                    btnWA.innerText = `🚀 Enviar Pedido (${data.count})`;
                }
                if (btnClear) btnClear.style.display = "block";
                if (btnBlue) btnBlue.style.display = "block";
            }
        });

    // C. Listeners de teclado y botones
    const input = document.getElementById("messageInput");
    if (input) {
        input.addEventListener("keypress", (e) => { if (e.key === "Enter") sendChat(); });
    }

    const btnClear = document.getElementById("btnClearCart");
    if (btnClear) { btnClear.addEventListener("click", clearCartRequest); }
});