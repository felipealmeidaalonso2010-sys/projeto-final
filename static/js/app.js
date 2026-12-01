const API = "/api";
const IBGE = "https://servicodados.ibge.gov.br/api/v1/localidades";
const $ = (id) => document.getElementById(id);
let map;
let markers;
let mode = "login";
let user = null;
let selectedPoint = null;

const token = () => sessionStorage.getItem("rota_local_token");

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  })[c]);
}

async function api(path, options = {}) {
  const headers = new Headers(options.headers || {});
  if (token()) headers.set("Authorization", `Bearer ${token()}`);
  if (options.body && !(options.body instanceof FormData)) headers.set("Content-Type", "application/json");
  const response = await fetch(API + path, { ...options, headers });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || `Erro HTTP ${response.status}`);
  return data;
}

function message(id, value, success = false) {
  $(id).textContent = value;
  $(id).classList.toggle("success", success);
}

async function fillStates(selectId, first) {
  const select = $(selectId);
  try {
    const response = await fetch(IBGE + "/estados?orderBy=nome");
    if (!response.ok) throw new Error("Não foi possível carregar os estados.");
    const states = await response.json();
    select.innerHTML = `<option value="">${first}</option>` + states.map((s) =>
      `<option value="${escapeHtml(s.sigla)}">${escapeHtml(s.nome)} (${escapeHtml(s.sigla)})</option>`
    ).join("");
  } catch (error) {
    console.error(error);
    select.innerHTML = `<option value="">${first}</option>`;
  }
}

async function fillCities(uf, selectId, first) {
  const select = $(selectId);
  select.innerHTML = `<option value="">${first}</option>`;
  select.disabled = !uf;
  if (!uf) return;
  try {
    const response = await fetch(`${IBGE}/estados/${encodeURIComponent(uf)}/municipios?orderBy=nome`);
    if (!response.ok) throw new Error("Não foi possível carregar as cidades.");
    const cities = await response.json();
    select.innerHTML = `<option value="">${first}</option>` + cities.map((c) =>
      `<option value="${escapeHtml(c.nome)}">${escapeHtml(c.nome)}</option>`
    ).join("");
    select.disabled = false;
  } catch (error) {
    console.error(error);
  }
}

function initializeMap() {
  map = L.map("map").setView([-14.235, -51.9253], 4);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: "&copy; OpenStreetMap contributors"
  }).addTo(map);
  markers = L.layerGroup().addTo(map);
  map.on("click", (event) => {
    $("lat").value = event.latlng.lat.toFixed(6);
    $("lng").value = event.latlng.lng.toFixed(6);
    message("point-message", "Coordenadas preenchidas pelo mapa.", true);
  });
  setTimeout(() => map.invalidateSize(), 100);
}

async function loadCategories() {
  const categories = await api("/categories");
  $("categories").innerHTML = categories.map((c) =>
    `<option value="${c.id}">${escapeHtml(c.name)}</option>`
  ).join("");
}

function renderPoints(points) {
  $("count").textContent = `(${points.length})`;
  markers.clearLayers();
  if (!points.length) {
    $("points").innerHTML = '<p class="empty">Nenhum ponto encontrado. Experimente outros filtros.</p>';
    return;
  }
  $("points").innerHTML = points.map((p) => `
    <article class="point" data-id="${p.id}">
      <div class="point-head"><strong>${escapeHtml(p.name)}</strong><b>★ ${Number(p.average_rating || 0).toFixed(1)}</b></div>
      <p class="muted">${escapeHtml(p.city)} · ${escapeHtml(p.uf)}</p>
      <p>${escapeHtml(p.description).slice(0, 125)}${p.description.length > 125 ? "…" : ""}</p>
      <div class="tags">${(p.categories || []).map((c) => `<span>${escapeHtml(c.name)}</span>`).join("")}</div>
      <button type="button" class="details-button">Ver detalhes e avaliações</button>
    </article>
  `).join("");

  points.forEach((p) => {
    const marker = L.marker([p.latitude, p.longitude]).addTo(markers);
    marker.bindPopup(`<strong>${escapeHtml(p.name)}</strong><br>${escapeHtml(p.city)} - ${escapeHtml(p.uf)}`);
  });
  document.querySelectorAll(".details-button").forEach((button) => {
    button.addEventListener("click", () => showDetail(Number(button.closest(".point").dataset.id)));
  });
}

async function loadPoints() {
  const params = new URLSearchParams();
  if ($("filter-uf").value) params.set("uf", $("filter-uf").value);
  if ($("filter-city").value) params.set("city", $("filter-city").value);
  if ($("search").value.trim()) params.set("q", $("search").value.trim());
  try {
    const points = await api("/points?" + params.toString());
    renderPoints(points);
  } catch (error) {
    $("points").textContent = error.message;
  }
}

async function showDetail(id) {
  selectedPoint = id;
  try {
    const [p, reviews] = await Promise.all([
      api(`/points/${id}`), api(`/points/${id}/reviews`)
    ]);
    const image = p.image_url && /^https?:\/\//i.test(p.image_url)
      ? `<img class="detail-image" src="${escapeHtml(p.image_url)}" alt="Foto de ${escapeHtml(p.name)}">` : "";
    const reviewsHtml = reviews.length ? reviews.map((r) => `
      <div class="review"><strong>${escapeHtml(r.user_name)} · ${"★".repeat(r.stars)}</strong>
      <p>${escapeHtml(r.comment || "Sem comentário.")}</p></div>`
    ).join("") : '<p class="muted">Ainda não há avaliações.</p>';
    $("detail").innerHTML = `
      ${image}<h2>${escapeHtml(p.name)}</h2>
      <p class="muted">${escapeHtml(p.city)} - ${escapeHtml(p.uf)} · ${escapeHtml(p.address || "Endereço não informado")}</p>
      <p>${escapeHtml(p.description)}</p>
      <p><strong>★ ${Number(p.average_rating).toFixed(1)} / 5</strong> · ${p.review_count} avaliações</p>
      <button type="button" id="show-on-map">Mostrar no mapa</button>
      <hr><h3>Avaliações</h3>${reviewsHtml}
      <hr><h3>Deixe sua avaliação</h3>
      ${user ? `<form id="review-form">
        <label>Nota<select id="stars"><option value="5">5 estrelas</option><option value="4">4 estrelas</option><option value="3">3 estrelas</option><option value="2">2 estrelas</option><option value="1">1 estrela</option></select></label>
        <label>Comentário<textarea id="comment" rows="2" maxlength="1500"></textarea></label>
        <button class="primary" type="submit">Enviar avaliação</button><p id="review-message" class="message"></p>
      </form>` : '<p class="muted">Entre na sua conta para avaliar este lugar.</p>'}`;
    $("detail-wrap").hidden = false;
    $("detail-wrap").scrollIntoView({ behavior: "smooth" });
    $("show-on-map").addEventListener("click", () => {
      map.setView([p.latitude, p.longitude], 15);
      $("map").scrollIntoView({ behavior: "smooth" });
    });
    if ($("review-form")) $("review-form").addEventListener("submit", submitReview);
  } catch (error) {
    alert(error.message);
  }
}

async function submitReview(event) {
  event.preventDefault();
  try {
    await api(`/points/${selectedPoint}/reviews`, {
      method: "POST",
      body: JSON.stringify({ stars: Number($("stars").value), comment: $("comment").value.trim() })
    });
    message("review-message", "Avaliação enviada!", true);
    await loadPoints();
    await showDetail(selectedPoint);
  } catch (error) {
    message("review-message", error.message);
  }
}

function renderSession() {
  const loggedIn = Boolean(user);
  $("auth-area").hidden = loggedIn;
  $("point-area").hidden = !loggedIn;
  $("greeting").textContent = loggedIn ? `Olá, ${user.name}` : "";
  $("logout").hidden = !loggedIn;
}

function setAuthMode(next) {
  mode = next;
  $("login-tab").classList.toggle("active", mode === "login");
  $("register-tab").classList.toggle("active", mode === "register");
  $("name-wrap").hidden = mode !== "register";
  $("name").required = mode === "register";
  $("auth-submit").textContent = mode === "login" ? "Entrar" : "Criar conta";
  $("auth-message").textContent = "";
}

async function submitAuth(event) {
  event.preventDefault();
  const body = { email: $("email").value.trim(), password: $("password").value };
  if (mode === "register") body.name = $("name").value.trim();
  $("auth-submit").disabled = true;
  try {
    const result = await api(mode === "login" ? "/auth/login" : "/auth/register", {
      method: "POST", body: JSON.stringify(body)
    });
    sessionStorage.setItem("rota_local_token", result.access_token);
    user = result.user;
    $("auth-form").reset();
    renderSession();
  } catch (error) {
    message("auth-message", error.message);
  } finally {
    $("auth-submit").disabled = false;
  }
}

async function restoreSession() {
  if (!token()) return;
  try {
    user = (await api("/auth/me")).user;
  } catch (_error) {
    sessionStorage.removeItem("rota_local_token");
  }
  renderSession();
}

async function submitPoint(event) {
  event.preventDefault();
  $("point-submit").disabled = true;
  try {
    let imageUrl = "";
    const file = $("image").files[0];
    if (file) {
      if (file.size > 5 * 1024 * 1024) throw new Error("A imagem deve ter até 5 MB.");
      const form = new FormData();
      form.append("image", file);
      imageUrl = (await api("/uploads", { method: "POST", body: form })).image_url;
    }
    const categoryIds = Array.from($("categories").selectedOptions).map((o) => Number(o.value));
    await api("/points", {
      method: "POST",
      body: JSON.stringify({
        name: $("point-name").value.trim(),
        description: $("description").value.trim(),
        uf: $("point-uf").value,
        city: $("point-city").value,
        address: $("address").value.trim(),
        latitude: Number($("lat").value),
        longitude: Number($("lng").value),
        image_url: imageUrl,
        category_ids: categoryIds
      })
    });
    $("point-form").reset();
    $("point-city").disabled = true;
    message("point-message", "Ponto turístico cadastrado!", true);
    await loadPoints();
  } catch (error) {
    message("point-message", error.message);
  } finally {
    $("point-submit").disabled = false;
  }
}

async function init() {
  initializeMap();
  $("auth-form").addEventListener("submit", submitAuth);
  $("point-form").addEventListener("submit", submitPoint);
  $("login-tab").addEventListener("click", () => setAuthMode("login"));
  $("register-tab").addEventListener("click", () => setAuthMode("register"));
  $("logout").addEventListener("click", () => {
    sessionStorage.removeItem("rota_local_token");
    user = null;
    renderSession();
    setAuthMode("login");
  });
  $("filter-uf").addEventListener("change", async () => {
    await fillCities($("filter-uf").value, "filter-city", "Todas");
    loadPoints();
  });
  $("filter-city").addEventListener("change", loadPoints);
  $("point-uf").addEventListener("change", () => fillCities($("point-uf").value, "point-city", "Selecione a cidade"));
  $("search-btn").addEventListener("click", loadPoints);
  $("search").addEventListener("keydown", (event) => { if (event.key === "Enter") loadPoints(); });
  $("close-detail").addEventListener("click", () => { $("detail-wrap").hidden = true; selectedPoint = null; });
  await Promise.all([
    fillStates("filter-uf", "Todos"),
    fillStates("point-uf", "Selecione"),
    loadCategories(),
    restoreSession()
  ]);
  await loadPoints();
}

document.addEventListener("DOMContentLoaded", init);
