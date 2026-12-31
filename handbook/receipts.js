(() => {
  const initial = new URL(location.href);
  if (initial.protocol === "file:" && !initial.pathname.endsWith("/docs/receipts.html")) {
    for (const a of document.querySelectorAll('a[href^="reply.html?"]')) {
      a.href = new URL(a.getAttribute("href"), document.querySelector("link[rel=canonical]").href);
    }
  }
  const lang = ["en", "ko"].includes(initial.searchParams.get("lang"))
    ? initial.searchParams.get("lang")
    : navigator.language.startsWith("ko") ? "ko" : "en";
  const page = document.getElementById(lang);
  const other = document.querySelector("article:not(#" + lang + ")");
  const button = page.querySelector("button");
  const nextLanguage = page.querySelector(".switch");
  document.documentElement.lang = lang;
  other.hidden = true;
  document.title = page.querySelector("h1").textContent + " · Duet Lab";

  function state() {
    const withReceipts = location.hash === "#r-003";
    page.classList.toggle("closed", !withReceipts);
    button.querySelector("span").textContent = withReceipts ? button.dataset.hide : button.dataset.show;
    button.setAttribute("aria-expanded", String(withReceipts));
    nextLanguage.setAttribute("href", "?lang=" + other.id + (withReceipts ? "#r-003" : ""));
  }

  button.addEventListener("click", () => {
    // The fragment doubles as a shareable link. A local copy works without pushState.
    location.hash = page.classList.contains("closed") ? "r-003" : "servers";
  });
  window.addEventListener("hashchange", state);
  state();
  button.hidden = false;
})();
