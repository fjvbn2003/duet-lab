// A paper copy may travel beyond the machine that opened the kit.
(() => {
  const original = new Map();
  const folder = new URL(".", location.href).href;
  const site = location.protocol === "file:" ? "https://fjvbn2003.github.io/duet-lab/" : folder;
  addEventListener("beforeprint", () => {
    for (const link of document.querySelectorAll("a[href]")) {
      if (original.has(link) || !link.href.startsWith(folder)) continue;
      const path = link.href.slice(folder.length);
      if (link.getAttribute("href").startsWith("#")) continue;
      if (!/^(?:cases\/(?:ko\/)?)?[a-z0-9-]+\.html(?:[?#]|$)/.test(path)) continue;
      original.set(link, link.getAttribute("href"));
      link.href = new URL(path, site).href;
    }
  });
  addEventListener("afterprint", () => {
    for (const [link, path] of original) link.setAttribute("href", path);
    original.clear();
  });
})();
