const svgNS = "http://www.w3.org/2000/svg";
const icons = {
  sql: "M3 6c0-5 18-5 18 0s-18 5-18 0Zm0 0v12c0 5 18 5 18 0V6M3 12c0 5 18 5 18 0",
  cache: "m12 2 10 5-10 5L2 7Zm-10 10 10 5 10-5M2 17l10 5 10-5",
  files: "M2 6q0-2 2-2h5l3 3h8q2 0 2 2v9q0 2-2 2H4q-2 0-2-2ZM2 11h20",
  columns: "M4 20v-7h3v7Zm7 0V4h3v16Zm7 0V8h3v12Z",
  key: "M14 3a7 7 0 1 1-1 13l-3 3H7v3H2v-5l6-6a7 7 0 0 1 6-8ZM16 8h.1",
  file: "M5 2h10l4 4v16H5ZM14 2v5h5M8 12h8M8 16h6",
  msg: "M2 5h20v14H2Zm0 1 10 8L22 6",
  cube: "m12 2 10 5.5v10L12 23 2 17.5v-10Zm-10 5.5 10 5.4 10-5.4M12 23V13M7 5l10 5",
  git: "M8 5a3 3 0 1 1-6 0 3 3 0 0 1 6 0Zm0 14a3 3 0 1 1-6 0 3 3 0 0 1 6 0ZM5 8v8M22 5a3 3 0 1 1-6 0 3 3 0 0 1 6 0ZM19 8c0 8-9 3-13 9",
  cloud: "M7 19a5 5 0 0 1-1-9 7 7 0 0 1 14-1 5 5 0 0 1-2 10Z",
};
function options(projects, choose) {
  const groups = ["g0", "g1"];
  for (const [index, group] of groups.entries()) {
    const section = document.createElement("section");
    const caption = document.createElement("h2");
    caption.id = group;
    const submenu = document.createElement("optgroup");
    section.append(caption);
    for (const [key, [name, icon, engine]] of Object.entries(projects)) {
      if (Boolean(engine) !== (index === 0)) continue;
      const b = document.createElement("button");
      const svg = document.createElementNS(svgNS, "svg");
      const path = document.createElementNS(svgNS, "path");
      b.type = "button";
      b.dataset.tool = key;
      svg.setAttribute("aria-hidden", "true");
      svg.setAttribute("viewBox", "0 0 24 24");
      path.setAttribute("d", icons[icon]);
      svg.append(path);
      b.append(svg, name);
      b.onclick = () => choose(key);
      section.append(b);
      submenu.append(new Option(name, key));
    }
    el("picker").append(section);
    el("select").append(submenu);
  }
}
