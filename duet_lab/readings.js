// Keep the recorded values on screen until the replay has finished its first draw.
function enableReadings(pause) {
  const get = id => document.getElementById(id);
  const playback = get("playback");
  const readings = get("readings");
  const show = get("show-readings");
  const back = get("back-to-replay");
  const print = get("print-readings");
  const close = () => {
    readings.hidden = true;
    playback.hidden = false;
    show.focus();
  };
  show.onclick = () => {
    if (pause) pause();
    playback.hidden = true;
    readings.hidden = false;
    back.focus();
    window.scrollTo(0, 0);
  };
  back.onclick = close;
  print.hidden = typeof window.print !== "function";
  print.onclick = () => window.print();
  document.addEventListener("keydown", event => {
    if (!readings.hidden && event.key === "Escape" && !event.defaultPrevented) close();
  });
  document.documentElement.setAttribute("data-playback", "");
  readings.querySelector(".reading-actions").hidden = false;
  get("playback-actions").hidden = false;
  playback.hidden = false;
  readings.hidden = true;
}
