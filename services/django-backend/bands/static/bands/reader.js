const paper = document.querySelector(".reader-paper");
if (paper) {
  const image = paper.querySelector("img");
  const place = document.querySelector(".reader-place");
  const pin = paper.querySelector(".reader-draft");
  const form = document.querySelector(".reader-note-form");
  const { x, y, body } = form.elements;
  const status = document.getElementById("reader-placement");
  const showPin = () => {
    pin.hidden = x.value === "" || y.value === "";
    if (!pin.hidden) {
      pin.style.setProperty("--x", x.value);
      pin.style.setProperty("--y", y.value);
    }
    status.textContent = pin.hidden ? "" : "已标记位置。再次点击按钮可清除标记。";
    place.textContent = pin.hidden ? "在谱面标注" : "清除标记";
  };
  const enablePlacement = () => { if (image.naturalWidth) place.hidden = false; };
  image.addEventListener("load", enablePlacement);
  if (image.complete) enablePlacement();
  place.addEventListener("click", () => {
    const selecting = place.getAttribute("aria-pressed") === "true";
    if (x.value !== "" || selecting) {
      x.value = "";
      y.value = "";
      delete paper.dataset.placing;
      place.setAttribute("aria-pressed", "false");
      showPin();
      return;
    }
    paper.dataset.placing = "";
    place.setAttribute("aria-pressed", "true");
    status.textContent = "点击谱面选择位置。";
  });
  image.addEventListener("click", (event) => {
    if (!("placing" in paper.dataset)) return;
    const box = image.getBoundingClientRect();
    x.value = Math.round(1000 * (event.clientX - box.left) / box.width);
    y.value = Math.round(1000 * (event.clientY - box.top) / box.height);
    delete paper.dataset.placing;
    place.setAttribute("aria-pressed", "false");
    showPin();
    body.focus();
  });
  showPin();
}

const notationPanel = document.querySelector(".reader-notation");
if (notationPanel) {
  const { renderer, source, format } = notationPanel.dataset;
  const status = document.getElementById("reader-notation-status");
  loadScoreRenderer(renderer)
    .then(() => renderScoreNotation(notationPanel, source, format))
    .then(() => { status.hidden = true; })
    .catch(() => { status.textContent = "谱面暂时无法显示，可下载附谱。"; });
}
