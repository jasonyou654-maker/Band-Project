const reactions = document.getElementById("score-reactions");
const notice = document.getElementById("reaction-notice");

function setReaction(button, selected) {
  button.setAttribute("aria-pressed", String(selected));
  if (button.dataset.kind === "favorite") {
    button.querySelector("span").textContent = selected ? "已收藏" : "收藏";
  }
}

if (reactions) {
  const buttons = [...reactions.querySelectorAll("button[data-kind]")];
  const token = reactions.querySelector("[name=csrfmiddlewaretoken]").value;
  for (const button of buttons) {
    setReaction(button, button.getAttribute("aria-pressed") === "true");
    button.addEventListener("click", async () => {
      buttons.forEach((item) => { item.disabled = true; });
      notice.textContent = "";
      try {
        const selected = button.getAttribute("aria-pressed") === "true" ? "0" : "1";
        const response = await fetch(button.dataset.url, {
          method: "POST",
          headers: { "X-CSRFToken": token },
          body: new URLSearchParams({ selected }),
        });
        if (!response.ok) throw new Error();
        const state = await response.json();
        buttons.forEach((item) => setReaction(item, state[item.dataset.kind]));
        reactions.querySelector("[data-like-count]").textContent = state.likes;
        notice.textContent = selected === "1" ? "已" + (button.dataset.kind === "favorite" ? "收藏" : "点赞") : "已取消";
      } catch {
        notice.textContent = "操作未完成，请刷新页面后重试。";
      } finally {
        buttons.forEach((item) => { item.disabled = false; });
      }
    });
  }
}

const notation = document.getElementById("notation");
if (notation) {
  const status = document.getElementById("preview-status");
  renderScoreNotation(notation, notation.dataset.source, notation.dataset.format)
    .then(() => { status.hidden = true; })
    .catch(() => { status.textContent = "暂时无法显示五线谱，你仍可下载原谱。"; });
}
