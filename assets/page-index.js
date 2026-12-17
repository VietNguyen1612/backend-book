(() => {
  const main = document.getElementById("content");
  if (!main) return;
  const root = new URL("../", document.currentScript.src);
  const bar = document.createElement("nav");
  bar.className = "book-bar";
  bar.setAttribute("aria-label", "Book navigation");
  const section = location.pathname.includes("/chapters/");
  const linksForPage = [["Index", "./"], ["Start", "start.html"]];
  if (section) linksForPage.push(["Chapter", location.pathname.split("/").slice(0, -1).join("/").replace(/\/homework$/, "") + "/"]);
  linksForPage.push(["Search", "search.html"]);
  for (const [name, target] of linksForPage) {
    const link = document.createElement("a");
    link.href = new URL(target, root);
    link.textContent = name;
    bar.append(link);
  }
  main.before(bar);
  document.addEventListener("keydown", event => {
    if (event.key !== "/" || event.ctrlKey || event.altKey || event.metaKey ||
        event.target.matches("input, textarea, [contenteditable]")) return;
    event.preventDefault();
    const box = document.getElementById("search-box");
    if (box) box.focus();
    else location.assign(new URL("search.html", root));
  });

  for (const pre of main.querySelectorAll("pre")) {
    if (matchMedia("(max-width: 40rem)").matches && !pre.closest(".language-plaintext")) pre.classList.add("wrap");
    const actions = document.createElement("div");
    actions.className = "code-actions";
    const language = pre.closest("[class*='language-']")?.className.match(/language-([^ ]+)/)?.[1];
    const label = document.createElement("span");
    label.textContent = language || "text";
    const wrap = document.createElement("button");
    wrap.type = "button";
    wrap.textContent = pre.classList.contains("wrap") ? "Unwrap" : "Wrap";
    wrap.onclick = () => {
      wrap.textContent = pre.classList.toggle("wrap") ? "Unwrap" : "Wrap";
    };
    const copy = document.createElement("button");
    copy.type = "button";
    copy.textContent = "Copy";
    copy.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(pre.textContent);
        copy.textContent = "Copied";
      } catch {
        const range = document.createRange();
        range.selectNodeContents(pre);
        getSelection().removeAllRanges();
        getSelection().addRange(range);
        copy.textContent = "Selected";
      }
      setTimeout(() => { copy.textContent = "Copy"; }, 1800);
    });
    actions.append(label, wrap, copy);
    pre.before(actions);
  }
  const headings = [...main.querySelectorAll("h2[id], h3[id]")];
  if (headings.length < 2) return;

  const layout = document.createElement("div");
  layout.className = "book-layout";
  const nav = document.createElement("nav");
  nav.className = "page-index";
  nav.setAttribute("aria-label", "On this page");
  nav.innerHTML = `
    <strong>On this page</strong>
    <button type="button" aria-controls="page-sections" aria-expanded="false">On this page</button>
    <ol id="page-sections"></ol>`;
  const button = nav.querySelector("button");
  const list = nav.querySelector("ol");
  const links = headings.map(heading => {
    const item = document.createElement("li");
    if (heading.tagName === "H3") item.className = "subsection";
    const link = document.createElement("a");
    link.href = "#" + encodeURIComponent(heading.id);
    link.textContent = heading.textContent.trim();
    item.append(link);
    list.append(item);
    return link;
  });

  main.before(layout);
  layout.append(nav, main);

  function reveal(link) {
    if (!link || !list.clientHeight) return;
    const top = link.getBoundingClientRect().top - list.getBoundingClientRect().top;
    if (top < 0 || top + link.offsetHeight > list.clientHeight) {
      list.scrollTop += top - list.clientHeight / 3;
    }
  }

  let current;
  function update() {
    const atEnd = window.scrollY > 0 &&
      window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 1;
    const index = atEnd ? headings.length - 1 :
      headings.findLastIndex(heading => heading.getBoundingClientRect().top <= 80);
    const next = links[index];
    if (current === next) return;
    current?.removeAttribute("aria-current");
    current = next;
    current?.setAttribute("aria-current", "location");
    reveal(current);
  }

  button.addEventListener("click", () => {
    const open = button.getAttribute("aria-expanded") === "true";
    button.setAttribute("aria-expanded", String(!open));
    if (!open) reveal(current);
  });
  list.addEventListener("click", () => button.setAttribute("aria-expanded", "false"));
  nav.addEventListener("keydown", event => {
    if (event.key === "Escape" && button.getAttribute("aria-expanded") === "true") {
      button.setAttribute("aria-expanded", "false");
      button.focus();
    }
  });

  window.addEventListener("scroll", update, { passive: true });
  window.addEventListener("resize", update);
  window.addEventListener("load", update);
  update();
})();
