// Paradise Donut Company menu page.
// Reads ?store=<id> from the URL, asks the API for that store's donuts, and renders them.
(function () {
  "use strict";

  const API = ((window.PDC_CONFIG && window.PDC_CONFIG.apiUrl) || "").replace(/\/$/, "");
  const $ = (id) => document.getElementById(id);
  const els = {
    select: $("store-select"), pills: $("store-pills"), grid: $("grid"), status: $("status"),
    name: $("store-name"), location: $("store-location"), tagline: $("store-tagline"), count: $("item-count"),
  };
  let stores = [];

  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const money = (n) => "$" + Number(n).toFixed(2);
  const stars = (r) => {
    const full = Math.round(Number(r));
    return "★".repeat(full) + "☆".repeat(Math.max(0, 5 - full));
  };

  async function getJson(path) {
    const res = await fetch(API + path);
    const body = await res.json().catch(() => ({}));
    if (!res.ok) {
      const err = new Error(body.error || `Request failed (${res.status})`);
      err.status = res.status;
      throw err;
    }
    return body;
  }

  function currentStoreId() {
    return (new URLSearchParams(location.search).get("store") || "").trim().toLowerCase();
  }

  function showStatus(title, detail) {
    els.grid.innerHTML = "";
    els.status.hidden = false;
    els.status.innerHTML = `<strong>${esc(title)}</strong>${esc(detail || "")}`;
  }

  function showSkeleton() {
    els.status.hidden = true;
    els.grid.innerHTML = Array.from({ length: 6 }, () => '<li class="skeleton" aria-hidden="true"></li>').join("");
  }

  function renderStores(activeId) {
    const known = stores.some((s) => s.storeId === activeId);
    els.select.innerHTML = (known ? "" : '<option value="" selected disabled>Choose a store</option>') + stores.map((s) =>
      `<option value="${esc(s.storeId)}"${s.storeId === activeId ? " selected" : ""}>${esc(s.name)}</option>`).join("");
    els.select.disabled = stores.length === 0;
    els.pills.innerHTML = stores.map((s) =>
      `<button class="pill" role="tab" data-store="${esc(s.storeId)}" aria-selected="${s.storeId === activeId}">${esc(s.location)}</button>`).join("");
  }

  function renderHeader(storeId) {
    const s = stores.find((x) => x.storeId === storeId);
    els.name.textContent = s ? `${s.name} store` : storeId;
    els.location.textContent = s ? s.location : "Store";
    els.tagline.textContent = s ? s.tagline : "";
    document.title = `${s ? s.name : storeId} · Paradise Donut Company`;
  }

  function renderItems(items) {
    els.status.hidden = true;
    els.count.textContent = `${items.length} donut${items.length === 1 ? "" : "s"}`;
    els.grid.innerHTML = items.map((d) => `
      <li class="card">
        <img src="${esc(d.imageUrl)}" alt="${esc(d.name)} donut" loading="lazy" width="400" height="300">
        <div class="card-body">
          <div class="card-title"><h3>${esc(d.name)}</h3><span class="price">${money(d.price)}</span></div>
          <p>${esc(d.description)}</p>
          <div class="meta">
            <span class="stars" title="${esc(d.rating)} out of 5" aria-label="Rated ${esc(d.rating)} out of 5">${stars(d.rating)} <span class="muted">${esc(d.rating)}</span></span>
            <span>${esc(d.calories)} cal</span>
          </div>
        </div>
      </li>`).join("");
  }

  async function loadStore(storeId, push) {
    if (push) history.pushState({ storeId }, "", `?store=${encodeURIComponent(storeId)}`);
    renderStores(storeId);
    renderHeader(storeId);
    els.count.textContent = "";
    showSkeleton();
    try {
      const data = await getJson(`/items?store=${encodeURIComponent(storeId)}`);
      renderItems(data.items);
    } catch (err) {
      els.count.textContent = "";
      if (err.status === 404) showStatus("We couldn't find that store.", " Pick one of the stores above.");
      else showStatus("The menu didn't load.", ` ${err.message}. Try refreshing the page.`);
    }
  }

  function onPick(storeId) {
    if (storeId && storeId !== currentStoreId()) loadStore(storeId, true);
  }

  els.select.addEventListener("change", (e) => onPick(e.target.value));
  els.pills.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-store]");
    if (btn) onPick(btn.dataset.store);
  });
  window.addEventListener("popstate", () => loadStore(currentStoreId() || (stores[0] && stores[0].storeId), false));

  async function init() {
    if (!API) {
      showStatus("The site isn't configured yet.", " Run deploy.py to create config.js.");
      return;
    }
    showSkeleton();
    try {
      stores = (await getJson("/stores")).stores || [];
    } catch (err) {
      showStatus("The menu didn't load.", ` ${err.message}. Try refreshing the page.`);
      return;
    }
    let storeId = currentStoreId();
    if (!storeId && stores.length) {
      storeId = stores[0].storeId;
      history.replaceState({ storeId }, "", `?store=${encodeURIComponent(storeId)}`);
    }
    loadStore(storeId, false);
  }

  init();
})();
