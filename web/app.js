const $ = (selector) => document.querySelector(selector);
const money = (value) => Number(value || 0).toFixed(2);
const esc = (value) => String(value ?? "").replace(/[&<>"']/g, (char) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
})[char]);
let currentUser = null;
let products = [];
let cart = [];
let grnCart = [];
let debounce;

async function api(path, options = {}) {
  const response = await fetch(path, {
    credentials: "same-origin",
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || `Request failed (${response.status})`);
  return data;
}

function message(text, isError = true) {
  const box = $("#alert");
  box.textContent = text;
  box.className = isError ? "alert error" : "alert success";
  box.hidden = !text;
  if (text) window.scrollTo({ top: 0, behavior: "smooth" });
}

function showLogin(setup) {
  $("#auth").hidden = false;
  $("#application").hidden = true;
  $("#user-box").hidden = true;
  $("#auth-title").textContent = setup ? "Set up your shop" : "Sign in";
  $("#auth-copy").textContent = setup
    ? "Create the first owner account. Choose a strong password of at least 10 characters."
    : "Sign in to continue to checkout and stock management.";
  $("#confirm-label").hidden = !setup;
  $("#auth-submit").textContent = setup ? "Create owner account" : "Sign in";
  $("#auth-error").textContent = "";
  $("#auth-form").dataset.setup = String(setup);
  $("#auth-form").elements.password.autocomplete = setup ? "new-password" : "current-password";
}

async function start() {
  const status = await api("/api/status");
  showLogin(status.setup_required);
}

function enterApp(user) {
  currentUser = user;
  $("#auth").hidden = true;
  $("#application").hidden = false;
  $("#user-box").hidden = false;
  $("#user-label").textContent = `${user.username} · ${user.role}`;
  document.querySelectorAll(".owner-only").forEach((el) => {
    el.hidden = user.role !== "owner";
  });
  loadProducts();
  loadCredits();
}

$("#auth-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const values = Object.fromEntries(new FormData(form));
  const setup = form.dataset.setup === "true";
  if (setup && values.password !== values.confirm) {
    $("#auth-error").textContent = "Passwords do not match.";
    return;
  }
  try {
    const data = await api(setup ? "/api/setup" : "/api/login", {
      method: "POST",
      body: JSON.stringify(values)
    });
    form.reset();
    enterApp(data.user);
  } catch (error) {
    $("#auth-error").textContent = error.message;
  }
});

$("#logout").addEventListener("click", async () => {
  await api("/api/logout", { method: "POST", body: "{}" }).catch(() => {});
  currentUser = null;
  cart = [];
  showLogin(false);
});

document.querySelectorAll(".tab").forEach((button) => {
  button.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((tab) => tab.classList.toggle("active", tab === button));
    document.querySelectorAll(".panel").forEach((panel) => {
      panel.hidden = panel.id !== `panel-${button.dataset.tab}`;
    });
  });
});

async function loadProducts(query = "") {
  try {
    const [filtered, lowStock] = await Promise.all([
      api(`/api/products?q=${encodeURIComponent(query)}`),
      api("/api/products/low-stock")
    ]);
    products = filtered.products;
    renderInventory();
    renderLowStock(lowStock.products);
  } catch (error) {
    if (error.message !== "Please sign in.") message(error.message);
  }
}

function renderLowStock(low) {
  if (low.length) message(`Low stock: ${low.map((product) => `${product.name} (${product.stock})`).join(", ")}`, false);
  else if ($("#alert").classList.contains("success")) message("");
}

function renderInventory() {
  $("#inventory-rows").innerHTML = products.map((product) => `
    <tr class="${product.stock <= product.low_stock ? "low-stock" : ""}">
      <td><strong>${esc(product.part_number)}</strong><br>${esc(product.name)}</td>
      <td>${esc(product.model || "—")}</td><td>${esc(product.barcode || "—")}</td>
      <td>${money(product.price)}</td><td>${product.stock}${product.stock <= product.low_stock ? " · LOW" : ""}</td>
    </tr>`).join("");
}

$("#inventory-search").addEventListener("input", (event) => {
  clearTimeout(debounce);
  debounce = setTimeout(() => loadProducts(event.target.value), 160);
});

function productResults(list, target, onPick) {
  target.innerHTML = list.slice(0, 12).map((product, index) => `
    <button class="result" type="button" data-index="${index}">
      <span><strong>${esc(product.part_number)}</strong> · ${esc(product.name)}<small>${esc(product.model || "No model")} · ${product.stock} in stock</small></span>
      <b>${money(product.price)}</b>
    </button>`).join("");
  target.querySelectorAll(".result").forEach((button) => {
    button.addEventListener("click", () => onPick(list[Number(button.dataset.index)]));
  });
}

$("#product-search").addEventListener("input", (event) => {
  clearTimeout(debounce);
  const query = event.target.value.trim();
  if (!query) { $("#search-results").innerHTML = ""; return; }
  debounce = setTimeout(async () => {
    const found = (await api(`/api/products?q=${encodeURIComponent(query)}`)).products;
    if ($("#product-search").value.trim() === query) {
      productResults(found, $("#search-results"), addToCart);
    }
  }, 140);
});

$("#product-search").addEventListener("keydown", async (event) => {
  if (event.key !== "Enter") return;
  event.preventDefault();
  const query = event.currentTarget.value.trim().toLowerCase();
  const found = (await api(`/api/products?q=${encodeURIComponent(query)}`)).products;
  const exact = found.find((item) => item.barcode?.toLowerCase() === query || item.part_number.toLowerCase() === query);
  if (exact) addToCart(exact);
});

function addToCart(product) {
  if (product.stock < 1) return message(`${product.name} is out of stock.`);
  const existing = cart.find((line) => line.id === product.id);
  if (existing) {
    if (existing.quantity >= product.stock) return message(`Only ${product.stock} ${product.name} available.`);
    existing.quantity += 1;
  } else cart.push({ ...product, quantity: 1 });
  $("#product-search").value = "";
  $("#search-results").innerHTML = "";
  renderCart();
  $("#product-search").focus();
}

function renderCart() {
  $("#cart").innerHTML = cart.length ? cart.map((line, index) => `
    <div class="cart-line">
      <span><strong>${esc(line.name)}</strong><small>${esc(line.part_number)} · ${money(line.price)} each</small></span>
      <input aria-label="Quantity of ${esc(line.name)}" type="number" min="1" max="${line.stock}" value="${line.quantity}" data-index="${index}">
      <b>${money(line.quantity * line.price)}</b><button type="button" class="remove" data-index="${index}" aria-label="Remove item">×</button>
    </div>`).join("") : '<p class="muted">Scan a barcode or search for a part to start.</p>';
  $("#cart").querySelectorAll('input[type="number"]').forEach((input) => {
    input.addEventListener("change", () => {
      const line = cart[Number(input.dataset.index)];
      const quantity = Number(input.value);
      if (!Number.isInteger(quantity) || quantity < 1 || quantity > line.stock) {
        input.value = line.quantity;
        return message(`Quantity must be between 1 and ${line.stock}.`);
      }
      line.quantity = quantity;
      renderCart();
    });
  });
  $("#cart").querySelectorAll(".remove").forEach((button) => {
    button.addEventListener("click", () => {
      cart.splice(Number(button.dataset.index), 1);
      renderCart();
    });
  });
  $("#cart-total").textContent = money(cart.reduce((sum, line) => sum + line.quantity * line.price, 0));
}

$("#checkout-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const formElement = event.currentTarget;
  if (!cart.length) return message("Add at least one part to the sale.");
  const form = new FormData(formElement);
  const amount = form.get("amount_paid");
  try {
    const sale = await api("/api/sales", {
      method: "POST",
      body: JSON.stringify({
        items: cart.map((line) => ({ product_id: line.id, quantity: line.quantity })),
        customer_name: form.get("customer_name"),
        customer_phone: form.get("customer_phone"),
        amount_paid: amount === "" ? null : Number(amount)
      })
    });
    showReceipt(sale);
    cart = [];
    formElement.reset();
    renderCart();
    await loadProducts($("#inventory-search").value);
    await loadCredits();
    message(`Sale ${sale.receipt_number} completed.`, false);
  } catch (error) { message(error.message); }
});

function showReceipt(sale) {
  const receipt = $("#receipt");
  receipt.innerHTML = `<div class="receipt-paper">
    <h2>MotoParts POS</h2><p>Receipt ${esc(sale.receipt_number)}<br>${new Date(sale.created_at).toLocaleString()}</p>
    ${sale.customer_name ? `<p>Customer: ${esc(sale.customer_name)}</p>` : ""}
    <hr>${sale.items.map((item) => `<p>${esc(item.part_number)} ${esc(item.name)}<br>${item.quantity} × ${money(item.unit_price)} <span>${money(item.line_total)}</span></p>`).join("")}
    <hr><p>Total <span>${money(sale.total)}</span></p><p>Paid <span>${money(sale.paid)}</span></p>
    <p>Balance <span>${money(sale.balance)}</span></p><p class="center">Thank you!</p>
  </div>`;
  receipt.hidden = false;
  window.print();
  receipt.hidden = true;
}

$("#new-product").addEventListener("click", () => { $("#product-form").hidden = false; });
$("#cancel-product").addEventListener("click", () => { $("#product-form").hidden = true; });
$("#product-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const values = Object.fromEntries(new FormData(form));
  for (const key of ["price", "cost", "stock", "low_stock"]) values[key] = Number(values[key]);
  try {
    await api("/api/products", { method: "POST", body: JSON.stringify(values) });
    form.reset();
    form.hidden = true;
    await loadProducts($("#inventory-search").value);
    message("Part saved.", false);
  } catch (error) { message(error.message); }
});

$("#grn-search").addEventListener("input", async (event) => {
  const query = event.target.value.trim();
  if (!query) { $("#grn-results").innerHTML = ""; return; }
  const found = (await api(`/api/products?q=${encodeURIComponent(query)}`)).products;
  productResults(found, $("#grn-results"), (product) => {
    if (!grnCart.some((line) => line.id === product.id)) grnCart.push({ ...product, quantity: 1, unit_cost: product.cost });
    $("#grn-search").value = "";
    $("#grn-results").innerHTML = "";
    renderGRN();
  });
});

function renderGRN() {
  $("#grn-cart").innerHTML = grnCart.map((line, index) => `
    <div class="cart-line">
      <span><strong>${esc(line.part_number)}</strong><small>${esc(line.name)}</small></span>
      <label>Qty<input type="number" min="1" step="1" value="${line.quantity}" data-qty="${index}"></label>
      <label>Cost<input type="number" min="0" step="0.01" value="${line.unit_cost}" data-cost="${index}"></label>
      <button type="button" class="remove" data-remove="${index}" aria-label="Remove item">×</button>
    </div>`).join("");
  $("#grn-cart").querySelectorAll("[data-qty]").forEach((input) => input.addEventListener("change", () => {
    grnCart[Number(input.dataset.qty)].quantity = Number(input.value);
  }));
  $("#grn-cart").querySelectorAll("[data-cost]").forEach((input) => input.addEventListener("change", () => {
    grnCart[Number(input.dataset.cost)].unit_cost = Number(input.value);
  }));
  $("#grn-cart").querySelectorAll("[data-remove]").forEach((button) => button.addEventListener("click", () => {
    grnCart.splice(Number(button.dataset.remove), 1);
    renderGRN();
  }));
}

$("#grn-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const formElement = event.currentTarget;
  const form = new FormData(formElement);
  try {
    const data = await api("/api/grns", {
      method: "POST",
      body: JSON.stringify({
        supplier_name: form.get("supplier_name"),
        supplier_phone: form.get("supplier_phone"),
        items: grnCart.map((line) => ({ product_id: line.id, quantity: line.quantity, unit_cost: Number(line.unit_cost) }))
      })
    });
    formElement.reset();
    grnCart = [];
    renderGRN();
    await loadProducts($("#inventory-search").value);
    message(`Goods received. GRN ${data.reference} · ${money(data.total)}.`, false);
  } catch (error) { message(error.message); }
});

$("#user-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const values = Object.fromEntries(new FormData(form));
  try {
    await api("/api/users", { method: "POST", body: JSON.stringify(values) });
    form.reset();
    message("Staff account created.", false);
  } catch (error) { message(error.message); }
});

async function loadCredits() {
  if (currentUser?.role !== "owner") return;
  try {
    const customers = (await api("/api/credits")).customers;
    $("#credit-rows").innerHTML = customers.length ? customers.map((customer) => `
      <tr><td>${esc(customer.name)}</td><td>${esc(customer.phone || "—")}</td><td>${money(customer.balance)}</td>
      <td><form class="payment-form" data-id="${customer.id}"><input type="number" min="0.01" max="${customer.balance}" step="0.01" required aria-label="Payment amount for ${esc(customer.name)}"><button type="submit">Record</button></form></td></tr>`).join("") : '<tr><td colspan="4">No outstanding customer balances.</td></tr>';
    $("#credit-rows").querySelectorAll(".payment-form").forEach((form) => form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const amount = Number(new FormData(form).values().next().value);
      try {
        await api("/api/credits/payment", { method: "POST", body: JSON.stringify({ customer_id: form.dataset.id, amount }) });
        await loadCredits();
        message("Customer payment recorded.", false);
      } catch (error) { message(error.message); }
    }));
  } catch (error) { message(error.message); }
}

start().catch((error) => { $("#auth-error").textContent = error.message; });
