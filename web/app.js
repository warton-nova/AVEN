// --- 1. IDENTIDAD Y MEMORIA (Blindado para Incógnito) ---
let userId;
try {
    userId = localStorage.getItem("wartie_user_id");
} catch (e) {
    userId = null;
}

if (!userId) {
    userId = "u_" + Math.floor(Date.now() / 1000) + "_" + Math.random().toString(36).substring(2, 7);
    try {
        localStorage.setItem("wartie_user_id", userId);
    } catch (e) {
        console.warn("LocalStorage bloqueado, usando ID en memoria");
    }
}

let customerData = { nombre: "", telefono: "", localidad: "", email: "" };
try {
    const savedData = localStorage.getItem("wartie_customer_data");
    // Verificamos que exista y que no sea un string vacío antes de parsear
    if (savedData && savedData !== "undefined") {
        customerData = JSON.parse(savedData);
    }
} catch (e) {
    console.warn("Datos de cliente corruptos, reseteando a valores vacíos");
    customerData = { nombre: "", telefono: "", localidad: "", email: "" };
}

const saveCustomerData = () => {
    try {
        localStorage.setItem("wartie_customer_data", JSON.stringify(customerData));
    } catch (e) {
        console.warn("No se pudo guardar customerData");
    }
};

// --- 2. COMUNICACIÓN Y CHAT ---
async function sendChat() {
    const input = document.getElementById("messageInput");
    const text = input.value.trim();
    if (!text) return;

    // 1. REFRESH DE DATOS: Antes de enviar, miramos si el usuario llenó el modal
    try {
        const savedData = localStorage.getItem("wartie_customer_data");
        if (savedData) {
            customerData = JSON.parse(savedData);
            console.log("📤 Enviando datos de cliente actualizados:", customerData);
        }
    } catch (e) {
        console.warn("⚠️ No se pudo refrescar customerData para el envío");
    }

    showMessage(text, 'user');
    input.value = "";
    
    try {
        const response = await fetch("/chat", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            // Enviamos el userId actual y los datos REFRESCADOS
            body: JSON.stringify({ 
                user_id: userId, 
                message: text, 
                customer_data: customerData 
            })
        });

        const data = await response.json();

        // === LÓGICA DE MIGRACIÓN DE IDENTIDAD ===
        // Si el backend nos manda un user_id nuevo, lo actualizamos en caliente
        if (data.user_id && data.user_id !== userId) {
            console.log(`🔄 Migrando identidad local: ${userId} -> ${data.user_id}`);
            // 1. Actualizamos la variable en memoria
            userId = data.user_id;
            // 2. Lo persistimos para que no se pierda al recargar
            localStorage.setItem("wartie_user_id", userId);

            // TIP: Si migró a celular, podrías querer refrescar los datos del cliente  
            // que el backend quizás ya tenía para ese número.
        }

        if (data.response) {
            showMessage(data.response, 'bot');
            // IMPORTANTE: Asegurarnos que data traiga los productos para renderizar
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
    
    // DETECTAMOS SI ES HTML (Si empieza con <div o <table)
    const isHTML = cleanText.trim().startsWith("<div") || cleanText.trim().startsWith("<table");

    if (sender === 'bot') {
        if (isHTML) {
            // Si es HTML puro (nuestro ticket), lo metemos directo
            p.innerHTML = cleanText;
        } else if (typeof marked !== 'undefined') {
            // Si es texto normal, usamos Marked para negritas, listas, etc.
            p.innerHTML = marked.parse(cleanText);
        } else {
            p.innerHTML = cleanText.replace(/\n/g, '<br>');
        }
    } else {
        // Mensajes del usuario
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

    // Si hay productos y tenemos dónde mostrarlos (el summaryContent del Modal)
    if (action.products && summaryBox) {
        // Usar nro_pedido del servidor o generar uno basado en el userId actual
        const nroPedidoGuardado = (action.products[0] && action.products[0].nro_pedido) 
                                  ? action.products[0].nro_pedido 
                                  : (userId ? userId.slice(-4).toUpperCase() : "TEMP");

        let html = `<div style="font-family: sans-serif; font-size: 14px; color: #333;">`;
        
        // --- ENCABEZADO: Datos del Cliente ---
        html += `
            <div style="background: #f8f9fa; padding: 12px; border-radius: 8px; margin-bottom: 15px; border: 1px solid #eee;">
                <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px;">
                    <span style="font-weight: bold; color: #007bff;">Pedido #ORD-${nroPedidoGuardado}</span>
                    <span onclick="window.editCustomerData()" style="color:#007bff; cursor:pointer; font-size:11px; text-decoration:underline;">Editar datos</span>
                </div>
                <div style="font-size: 12px; color: #666; line-height: 1.4;">
                    <strong>Cliente:</strong> ${customerData.nombre || 'Invitado'}<br>
                    <strong>Entrega:</strong> ${customerData.localidad || 'A convenir'}<br>
                    <strong>WhatsApp:</strong> ${customerData.telefono || '-'}
                </div>
            </div>`;

        // --- TABLA DE PRODUCTOS ---
        html += `
            <table style="width: 100%; border-collapse: collapse; margin-bottom: 15px;">
                <thead>
                    <tr style="border-bottom: 2px solid #eee; text-align: left; font-size: 11px; color: #888;">
                        <th style="padding: 8px 0;">PRODUCTO</th>
                        <th style="padding: 8px 0; text-align: center;">CANT.</th>
                        <th style="padding: 8px 0; text-align: right;">SUBTOTAL</th>
                    </tr>
                </thead>
                <tbody>`;

        let totalAcumulado = 0;

                action.products.forEach(p => {
                    // 1. Calculamos el subtotal multiplicando Precio x Cantidad
                    // Usamos los nombres reales de tu tabla: p.price y p.quantity
                    const subtotalNum = (Number(p.price) || 0) * (Number(p.quantity) || 0);
                    
                    // 2. Sumamos este resultado al total general del carrito
                    totalAcumulado += subtotalNum;

                    html += `
                        <tr style="border-bottom: 1px solid #f9f9f9;">
                            <td style="padding: 10px 0; font-size: 13px;"><strong>${p.product_name}</strong></td>
                            <td style="padding: 10px 0; text-align: center; font-size: 13px;">${p.quantity}</td>
                            <td style="padding: 10px 0; text-align: right; font-family: monospace; font-size: 13px;">$${subtotalNum.toLocaleString()}</td>
                        </tr>`;
                });

        html += `</tbody></table>`;

        // --- PIE DE TABLA: Total Final ---
        html += `
            <div style="text-align: right; padding-top: 10px; border-top: 2px solid #333; margin-top: 10px;">
                <span style="font-size: 12px; color: #666; font-weight: normal;">TOTAL PEDIDO:</span><br>
                <span style="font-size: 24px; font-weight: bold; color: #2c3e50;">$${totalAcumulado.toLocaleString()}</span>
            </div>
        </div>`;

        // Inyectamos todo el HTML generado en el modal
        summaryBox.innerHTML = html;

        // Actualizamos visibilidad de botones en la interfaz principal (Chat)
        if (btnClear) btnClear.style.display = action.products.length > 0 ? "inline-block" : "none";
        if (btnViewCart) btnViewCart.style.display = action.products.length > 0 ? "inline-block" : "none";
    }
}

// Función auxiliar para volver al formulario si el usuario quiere editar
window.editCustomerData = function() {
    const formView = document.getElementById('modalFormView');
    const summaryView = document.getElementById('modalSummaryView');
    if (formView && summaryView) {
        summaryView.style.display = 'none';
        formView.style.display = 'block';
    }
};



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
window.viewCart = async function() {
    console.log("🛒 Abriendo carrito para el usuario:", userId);

    // 1. Abrimos el modal inmediatamente para dar feedback visual
    const modal = document.getElementById('customerModal');
    if (modal) {
        modal.style.display = 'flex';
    }

    // 2. Pedimos los productos actuales al servidor
    try {
        const response = await fetch(`/get_cart?user_id=${userId}`);
        const result = await response.json();

        if (result.status === "success" && result.action.products.length > 0) {
            // 3. Decidimos qué vista mostrar en el modal
            // Si ya tenemos nombre y localidad, vamos al Resumen (Vista B)
            // Si faltan datos, vamos al Formulario (Vista A)
            const tieneDatos = customerData && customerData.nombre && customerData.localidad;
            
            if (tieneDatos) {
                document.getElementById('modalFormView').style.display = 'none';
                document.getElementById('modalSummaryView').style.display = 'block';
            } else {
                document.getElementById('modalFormView').style.display = 'block';
                document.getElementById('modalSummaryView').style.display = 'none';
            }

            // 4. IMPORTANTE: Llamamos a handleAction para que dibuje la tabla de productos
            handleAction(result, "view_cart");

        } else {
            // Si el carrito está vacío, avisamos y cerramos
            alert("Tu carrito todavía está vacío.");
            if (modal) modal.style.display = 'none';
        }
    } catch (error) {
        console.error("❌ Error al obtener el carrito:", error);
        alert("No se pudo cargar el carrito. Reintenta en un momento.");
    }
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
    // Generamos un número de pedido temporal (aunque el servidor generará el oficial)
    const nroUnico = `${ahora.getDate()}${ahora.getMinutes()}${Math.random().toString(36).substring(2, 4).toUpperCase()}`;

    const oldId = userId; 
    const newId = "cel_" + phone;

    // Guardamos el objeto para usarlo en la migración y localmente
    const tempCustomerData = { 
        nombre: name, 
        telefono: phone, 
        email: email, 
        localidad: address 
    };


    // 1. MIGRACIÓN DE IDENTIDAD + AVISO A WARTIE

    try {
        await fetch("/migrate_cart", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ 
                old_id: oldId, 
                new_id: newId, 
                nro_pedido: nroUnico,
                customer_data: tempCustomerData // <--- AQUÍ WARTIE RECIBE LOS DATOS
            })
        });
        
        userId = newId;
        // Guarda ese nuevo ID en el almacenamiento local del navegador
        localStorage.setItem("wartie_user_id", userId);

        // Actualizamos la variable global y el localStorage del cliente
        customerData = tempCustomerData;
        saveCustomerData();
        
    } catch (err) {
        console.error("❌ Error migrando identidad:", err);
    }

    // 2. CAMBIO DE VISTA EN EL MODAL (Paso de A a B)
    // Ocultamos el formulario y mostramos el resumen con el botón "Confirmar"
    document.getElementById('modalFormView').style.display = 'none';
    document.getElementById('modalSummaryView').style.display = 'block';

    // 3. ACTUALIZAR RESUMEN: Llamamos a viewCart para que inyecte la tabla en 'summaryContent'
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



window.finalizarPedidoApp = async function() {
    const btn = document.getElementById("btnFinalizarPedido");
    if (!btn) return;

    console.log("🚀 [DEBUG 1] Iniciando proceso de finalización...");

    // 1. Bloqueo de UI para evitar doble clic
    const textoOriginal = btn.innerHTML;
    const colorOriginal = btn.style.backgroundColor;
    
    btn.innerHTML = "⏳ Registrando Pedido...";
    btn.disabled = true;
    btn.style.opacity = "0.7";

    try {
        console.log("📡 [DEBUG 2] Enviando datos al servidor...");
        
        const response = await fetch("/confirm_order", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ 
                user_id: userId, 
                customer_data: customerData 
            })
        });

        if (!response.ok) throw new Error(`Error: ${response.status}`);

        const result = await response.json();
        console.log("📥 [DEBUG 3] Respuesta recibida:", result);

        if (result.status === "success") {
            console.log("✅ [DEBUG 4] Éxito. Ocultando botones de gestión y transformando Modal...");

            // --- NUEVO: Ocultar botones de la interfaz principal inmediatamente ---
            if(document.getElementById("btnViewCart")) document.getElementById("btnViewCart").style.display = "none";
            if(document.getElementById("btnClearCart")) document.getElementById("btnClearCart").style.display = "none";

            // --- A. MOSTRAR TICKET EN EL CHAT (Se hace de fondo) ---
            if (window.showMessage) {
                let tablaResumenRaw = document.getElementById("summaryContent").innerHTML;
                const tempDiv = document.createElement('div');
                tempDiv.innerHTML = tablaResumenRaw;
                tempDiv.querySelectorAll('button, .btn-editar, a, i, span[style*="cursor:pointer"]').forEach(el => el.remove());
                
                const ticketHTML = `
                    <div style="background: #fff; border: 2px solid #28a745; border-radius: 10px; padding: 15px; margin: 10px 0; font-family: sans-serif; box-shadow: 0 4px 6px rgba(0,0,0,0.1); color: #333;">
                        <h4 style="margin: 0 0 10px 0; color: #28a745; border-bottom: 1px solid #eee; padding-bottom: 5px;">✅ Pedido Confirmado</h4>
                        <div style="margin-bottom: 15px; font-size: 12px; overflow-x: auto;">
                            ${tempDiv.innerHTML}
                        </div>
                        <div style="background: #f9f9f9; padding: 10px; border-radius: 6px; border: 1px solid #eee;">
                            <p style="font-size: 13px; margin: 0; color: #555;">
                                Orden: <strong>#ORD-${result.nro_pedido}</strong><br>
                                <span style="font-size: 14px; color: #000;">TOTAL: <strong>$${result.total.toLocaleString()}</strong></span>
                            </p>
                        </div>
                    </div>
                `;
                window.showMessage(ticketHTML, 'bot');
                window.showMessage("¡Pedido registrado! Tienes el detalle arriba. Wartie queda a tu disposición. 🦷✨", 'bot');
            }

            // --- B. CAMBIAR CONTENIDO DEL MODAL (Confirmación Manual) ---
            const summaryContent = document.getElementById("summaryContent");
            if (summaryContent) {
                summaryContent.innerHTML = `
                    <div style="text-align: center; padding: 20px; color: #155724;">
                        <div style="font-size: 50px; margin-bottom: 10px;">📦</div>
                        <h2 style="margin: 0; color: #28a745;">¡Pedido Recibido!</h2>
                        <p style="margin: 10px 0;">Tu orden <strong>#ORD-${result.nro_pedido}</strong> ya está en camino a nuestro sistema.</p>
                        <p style="font-size: 12px; color: #777;">Puedes cerrar esta ventana para seguir en el chat.</p>
                    </div>
                `;
            }

            // Transformamos el botón en un botón de CIERRE
            btn.innerHTML = "Entendido, volver al chat";
            btn.disabled = false;
            btn.style.opacity = "1";
            btn.style.backgroundColor = "#28a745";

            // Nueva lógica para el botón de cierre manual
            btn.onclick = function() {
                console.log("🚪 [DEBUG 5] Usuario cerró el modal manualmente.");
                
                // 1. Cerrar Modal
                document.getElementById('customerModal').style.display = 'none';

                // 2. RESET PARA EL SEGUNDO PEDIDO
                document.getElementById('modalFormView').style.display = 'block';
                document.getElementById('modalSummaryView').style.display = 'none';
                
                // IMPORTANTE: NO forzamos display: block de los botones aquí.
                // Se quedarán ocultos hasta que el usuario agregue algo nuevo al carrito.
                
                // Restaurar botón a su estado original para el próximo uso
                btn.innerHTML = textoOriginal;
                btn.style.backgroundColor = colorOriginal;
                btn.onclick = window.finalizarPedidoApp; 

                // Vaciar Carrito
                if (window.cart) window.cart = [];
                if (window.renderCart) window.renderCart([]);
                
                console.log("✨ [DEBUG 6] Carrito y Modal reseteados. Wartie está listo para otra orden.");
            };

        } else {
            throw new Error(result.message || "Error al procesar");
        }

    } catch (error) {
        console.error("❌ [ERROR]:", error);
        btn.innerHTML = textoOriginal;
        btn.disabled = false;
        btn.style.opacity = "1";
        if (window.showMessage) window.showMessage("⚠️ Error: " + error.message, 'bot');
    }
};



// --- 6. INICIALIZACIÓN FINAL ---

document.addEventListener("DOMContentLoaded", async () => {
    console.log("🚀 Wartie listo. Usuario:", userId);

    // 1. Carga de Catálogo
    try {
        const res = await fetch("/products");
        const data = await res.json();
        if (data && data.products && data.products.length > 0) {
            renderCategories(data.products);
            renderProducts(data.products);
        } else {
            console.warn("⚠️ Catálogo vacío en el servidor.");
        }
    } catch (err) {
        console.error("❌ Error cargando productos:", err);
    }

    // 2. Sincronización de Estado (Segura)
    try {
        const res = await fetch(`/cart_status/${userId}`);
        const data = await res.json();
        
        if (data.count > 0) {
            // Mostramos los botones
            document.getElementById("btnClearCart")?.setAttribute("style", "display: inline-block;");
            document.getElementById("btnViewCart")?.setAttribute("style", "display: inline-block;");
            
            // PEDIMOS LOS DATOS DEL CARRITO (Solo los datos, sin disparar eventos de UI raros)
            // Esto asegura que si el usuario abre el modal, ya tengamos la info lista.
            console.log(`🛒 Carrito activo: ${data.count} items.`);
        }
    } catch (err) { 
        console.error("❌ Error de sincronización inicial:", err); 
    }

    // 3. Event Listeners
    const input = document.getElementById("messageInput");
    if (input) {
        input.addEventListener("keypress", (e) => { if (e.key === "Enter") sendChat(); });
    }
});