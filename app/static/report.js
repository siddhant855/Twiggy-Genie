"use strict";
const el = id => document.getElementById(id);
const number = n => n.toLocaleString("en-IN");
const label = key => key.charAt(0).toUpperCase() + key.slice(1).replaceAll("_", " ");
const snapshot = el("snapshot") ? JSON.parse(el("snapshot").textContent) : null;
const city = el("city");
const openOnly = el("open");
const statusLine = el("status");

function node(tag, text) {
  const item = document.createElement(tag);
  if (text !== undefined) item.textContent = text;
  return item;
}

function bars(target, values) {
  const max = Math.max(...Object.values(values), 1);
  const rows = Object.entries(values).sort((a, b) => b[1] - a[1]);
  el(target).replaceChildren(...rows.map(([name, count]) => {
    const row = node("li");
    const track = node("span");
    track.className = "track";
    const bar = node("i");
    bar.style.width = (100 * count / max) + "%";
    track.append(bar);
    row.append(node("span", label(name)), track, node("b", number(count)));
    return row;
  }));
}

function drawDiet(data) {
  const diets = [
    ["Vegetarian", data.veg_type.veg, "var(--green)"],
    ["Non-veg", data.veg_type.nonveg, "var(--orange)"],
    ["Egg", data.veg_type.egg, "var(--gold)"],
  ];
  let start = 0;
  const slices = [];
  el("diet").replaceChildren(...diets.map(([name, count, color]) => {
    const row = node("li");
    row.className = "legend";
    const marker = node("i");
    marker.style.background = color;
    row.append(marker, node("span", name), node("b", number(count)));
    const end = start + 100 * count / data.dishes;
    slices.push(color + " " + start + "% " + end + "%");
    start = end;
    return row;
  }));
  document.querySelector(".ring").style.background = "conic-gradient(" + slices.join(",") + ")";
  el("veg-percent").textContent = (100 * data.veg_type.veg / data.dishes).toFixed(1) + "%";
  el("jain").textContent = number(data.jain_friendly) + " vegetarian dishes are also marked Jain-friendly.";
}

function draw(data) {
  el("restaurants").textContent = number(data.restaurants);
  el("availability").textContent = data.open_restaurants + " marked open";
  el("dishes").textContent = number(data.dishes);
  el("cuisine-count").textContent = Object.keys(data.cuisines).length + " cuisines";
  el("price").textContent = "₹" + number(data.median_price);
  el("minutes").textContent = number(data.median_prep);
  drawDiet(data);
  bars("allergens", data.allergens);
  bars("cuisines", data.cuisines);
  el("untagged").textContent = number(data.no_listed_allergens) + " dishes have no listed allergens. Labels may be incomplete.";
  const max = Math.max(...Object.values(data.spice_levels), 1);
  el("spice").replaceChildren(...Object.entries(data.spice_levels).map(([level, count]) => {
    const row = node("li");
    row.setAttribute("aria-label", "Level " + level + ", " + count + " dishes");
    const bar = node("i");
    bar.style.height = (145 * count / max) + "px";
    row.append(node("b", number(count)), bar, node("span", level));
    return row;
  }));
}

async function getJSON(url) {
  const response = await fetch(url, {signal: AbortSignal.timeout(10000)});
  if (!response.ok) throw new Error("Report unavailable");
  return response.json();
}

async function refresh() {
  city.disabled = openOnly.disabled = true;
  el("retry").hidden = true;
  statusLine.className = "";
  statusLine.textContent = "Loading catalogue…";
  try {
    if (city.options.length === 1) {
      const names = snapshot ? snapshot.cities : await getJSON("/api/catalogue/cities");
      for (const name of names) city.add(new Option(name, name));
    }
    const path = city.value ? "cities/" + encodeURIComponent(city.value) : "summary";
    const data = snapshot
      ? snapshot.views[city.value][openOnly.checked ? "open" : "all"]
      : await getJSON("/api/catalogue/" + path + "?open_only=" + openOnly.checked);
    draw(data);
    el("report").hidden = false;
    statusLine.className = "sr";
    statusLine.textContent = data.scope + ", " + data.restaurants + " restaurants and " + data.dishes + " dishes.";
  } catch {
    el("report").hidden = true;
    el("retry").hidden = false;
    statusLine.textContent = snapshot
      ? "Couldn’t read the offline data. Reopen the original report."
      : "Couldn’t load the catalogue. Check the local server and try again.";
  } finally {
    city.disabled = openOnly.disabled = false;
  }
}

city.addEventListener("change", refresh);
openOnly.addEventListener("change", refresh);
el("retry").addEventListener("click", refresh);
refresh();
