const historyPanel = document.querySelector("[data-chat-history]");
if (historyPanel) {
  let refreshing = false;
  let lastResponse;
  setInterval(async () => {
    if (document.hidden || refreshing) return;
    refreshing = true;
    try {
      const response = await fetch(historyPanel.dataset.chatHistory);
      if (!response.ok) return;
      const next = await response.text();
      if (next !== lastResponse) historyPanel.innerHTML = next;
      lastResponse = next;
    } catch {
      // Leave the last successful chat history visible.
    } finally {
      refreshing = false;
    }
  }, 4000);
}
