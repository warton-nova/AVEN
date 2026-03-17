const userId = "demo_user"


// -------------------------
// EVENT → API
// -------------------------

async function sendEvent(data){

    const response = await fetch("/event", {

        method: "POST",

        headers: {
            "Content-Type": "application/json"
        },

        body: JSON.stringify(data)

    })

    const result = await response.json()

    if(result.response){
        showMessage(result.response)
    }

}



// -------------------------
// CHAT UI
// -------------------------

function showMessage(text){

    const chat = document.getElementById("chatBox")

    const p = document.createElement("p")

    p.innerText = text

    chat.appendChild(p)

}



// -------------------------
// CATALOG LOAD
// -------------------------

async function loadCatalog(){

    const response = await fetch("/products")

    const data = await response.json()

    const products = data.products

    renderCategories(products)

}



// -------------------------
// RENDER CATEGORIES
// -------------------------

function renderCategories(products){

    const categoriesDiv = document.getElementById("categories")

    categoriesDiv.innerHTML = ""

    const categories = new Set()

    products.forEach(p => {

        if(p.categoria){
            categories.add(p.categoria)
        }

    })

    categories.forEach(category => {

        const card = document.createElement("div")
        card.className = "category-card"

        const img = document.createElement("img")
        img.src = "images/" + category + ".jpg"

        const label = document.createElement("span")
        label.innerText = category.charAt(0).toUpperCase() + category.slice(1)

        card.appendChild(img)
        card.appendChild(label)

        card.addEventListener("click", () => {

            loadProductsByCategory(category)

            sendEvent({
                user_id: userId,
                type: "category_click",
                category: category
            })

        })

        categoriesDiv.appendChild(card)

    })

}


// -------------------------
// LOAD PRODUCTS BY CATEGORY
// -------------------------

async function loadProductsByCategory(category){

    const response = await fetch("/products/category/" + category)

    const data = await response.json()

    const products = data.products

    renderProducts(products)

}



// -------------------------
// RENDER PRODUCTS
// -------------------------

function renderProducts(products){

    const productsDiv = document.getElementById("products")

    productsDiv.innerHTML = ""

    products.forEach(p => {

        const img = document.createElement("img")

        img.src = p.imagen || "/web/images/product.jpg"

        img.className = "product"

        img.dataset.product = p.id

        img.addEventListener("click", () => {

            sendEvent({
                user_id: userId,
                type: "product_click",
                product_id: p.id
            })

        })

        productsDiv.appendChild(img)

    })

}


// -------------------------
// SEND CHAT
// -------------------------

async function sendChat(){

    const input = document.getElementById("messageInput")

    const message = input.value

    if(!message) return

    showMessage("👤 " + message)

    input.value = ""

    const response = await fetch("/chat",{

        method:"POST",

        headers:{
            "Content-Type":"application/json"
        },

        body: JSON.stringify({
            user_id: userId,
            message: message
        })

    })

    const result = await response.json()

    showMessage("🤖 " + result.response)

}


// -------------------------
// INIT
// -------------------------

document.addEventListener("DOMContentLoaded", () => {

    loadCatalog()

    const input = document.getElementById("messageInput")

    if(input){
        input.addEventListener("keypress", function(e){

            if(e.key === "Enter"){
                sendChat()
            }

        })
    }

})