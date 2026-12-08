let scoreRendererPromise;

function loadScoreRenderer(url) {
  if (window.opensheetmusicdisplay) return Promise.resolve();
  if (!scoreRendererPromise) {
    scoreRendererPromise = new Promise((resolve, reject) => {
      const script = document.createElement("script");
      script.src = url;
      script.onload = resolve;
      script.onerror = () => {
        scoreRendererPromise = null;
        script.remove();
        reject(new Error("Could not load score renderer."));
      };
      document.head.append(script);
    });
  }
  return scoreRendererPromise;
}

async function renderScoreNotation(host, url, format, { thumbnail = false } = {}) {
  const response = await fetch(url);
  if (!response.ok) throw new Error("Could not load score.");
  const compressed = format === "MXL";
  const input = compressed ? await response.blob() : await response.text();
  const sourceLayout = !thumbnail && !compressed && /(?:new-page|new-system)\s*=\s*["']yes["']/.test(input);
  if (!host.isConnected) return;
  const notation = new window.opensheetmusicdisplay.OpenSheetMusicDisplay(host, {
    autoResize: !thumbnail,
    backend: "svg",
    drawTitle: false,
    drawComposer: false,
    drawingParameters: "default",
    pageFormat: sourceLayout ? "A4_P" : "Endless",
    newSystemFromXML: sourceLayout,
    newPageFromXML: sourceLayout,
    newSystemFromNewPageInXML: sourceLayout,
    setWantedStemDirectionByXml: true,
    ...(thumbnail ? { drawUpToMeasureNumber: 4, disableCursor: true } : {}),
  });
  await notation.load(input);
  if (host.isConnected) notation.render();
}
