(() => {
  const box = document.getElementById("search-box");
  const status = document.getElementById("search-status");
  const list = document.getElementById("search-results");
  box.value = new URLSearchParams(location.search).get("q") || "";
  let documents;
  function search() {
    if (!documents) return;
    const query = box.value.trim().toLowerCase();
    list.replaceChildren();
    if (!query) {
      status.textContent = "";
      return;
    }
    const terms = query.split(/\s+/);
    const results = [];
    for (const doc of documents) {
      const [topic, title, body, code] = doc.fields;
      if (!terms.every(term => doc.fields.some(field => field.includes(term)))) continue;
      let score = topic === query ? 120 : topic.includes(query) ? 80 : 0;
      if (title.includes(query)) score += 25;
      if (body.includes(query)) score += 15;
      if (code.includes(query)) score += 8;
      if (doc.url.includes("/homework/")) score -= 100;
      if (doc.url.endsWith("/") || doc.url === "index.html") score -= 10;
      results.push({doc, score});
    }
    results.sort((a, b) => b.score - a.score);
    status.textContent = results.length + " matches" + (results.length > 40 ? " · showing the first 40" : "");
    for (const {doc} of results.slice(0, 40)) {
      const row = document.createElement("li");
      const link = document.createElement("a");
      link.href = doc.url;
      link.textContent = [doc.title, doc.topic].filter(Boolean).join(" · ");
      const snippet = document.createElement("div");
      const offset = Math.max(0, doc.fields[2].indexOf(query) - 60);
      snippet.textContent = (offset ? "…" : "") + doc.body.slice(offset, offset + 175)
        + (doc.body.length > offset + 175 ? "…" : "");
      row.append(link, snippet);
      list.append(row);
    }
  }
  box.addEventListener("input", search);
  fetch("assets/search-index.json").then(response => response.json()).then(data => {
    documents = data.map(doc => ({
      ...doc, fields: [doc.topic, doc.title, doc.body, doc.code].map(value => value.toLowerCase())
    }));
    search();
  }).catch(() => { status.textContent = "Search failed to load. Reload or browse the book index."; });
})();
