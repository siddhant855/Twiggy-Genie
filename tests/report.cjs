// Optional isolated JS checks. The small element doubles do not test browser layout.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

class Element {
  constructor() {
    this.options = [{}];
    this.value = "";
    this.checked = false;
    this.style = {};
    this.events = {};
    this.children = [];
  }
  append(...items) { this.children.push(...items); }
  replaceChildren(...items) { this.children = items; }
  setAttribute(name, value) { this[name] = value; }
  add(option) { this.options.push(option); }
  addEventListener(type, handler) { this.events[type] = handler; }
}

async function check() {
  const html = fs.readFileSync(process.argv[2] || "data/Twiggy-Catalogue.html", "utf8");
  const js = fs.readFileSync("app/static/report.js", "utf8");
  assert(html.includes(js));
  const tags = Object.fromEntries([...html.matchAll(/\bid="([^"]+)"/g)].map(m => [m[1], new Element()]));
  tags.snapshot.textContent = html.split('id="snapshot">')[1].split("</script>")[0];
  const snapshot = JSON.parse(tags.snapshot.textContent);
  const ring = new Element();
  const environment = {
    document: {
      getElementById: name => tags[name],
      createElement: () => new Element(),
      querySelector: () => ring,
    },
    Option: class { constructor(name, value) { this.value = value; } },
  };
  await vm.runInNewContext(js, environment);
  assert.equal(tags.city.options.length, 7);
  assert.equal(tags.price.textContent, "₹277");
  assert.equal(tags["veg-percent"].textContent, "67.7%");
  assert.equal(tags.diet.children.length, 3);
  assert.equal(tags.allergens.children.length, 7);
  assert.equal(tags.spice.children.length, 6);
  for (const city of Object.keys(snapshot.views)) {
    tags.city.value = city;
    await tags.city.events.change();
    for (const openOnly of [false, true]) {
      tags.open.checked = openOnly;
      await tags.open.events.change();
      const expected = snapshot.views[city][openOnly ? "open" : "all"];
      assert.equal(tags.report.hidden, false);
      assert.equal(tags.retry.hidden, true);
      assert.equal(tags.dishes.textContent, expected.dishes.toLocaleString("en-IN"));
      assert.equal(tags.restaurants.textContent, String(expected.restaurants));
    }
  }
  tags.city.value = "invalid";
  await tags.city.events.change();
  assert.equal(tags.report.hidden, true);
  assert.equal(tags.retry.hidden, false);
  tags.city.value = "";
  await tags.retry.events.click();
  assert.equal(tags.report.hidden, false);
  console.log("Passed all 14 scope/filter combinations and retry handling.");
}

check().catch(error => { console.error(error); process.exitCode = 1; });
