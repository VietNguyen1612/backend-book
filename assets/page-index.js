(() => {
  const main = document.getElementById("content");
  if (!main) return;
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
