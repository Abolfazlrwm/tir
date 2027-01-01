// Copy buttons: put the command on the clipboard.
for (const button of document.querySelectorAll("button[data-copy]")) {
  button.addEventListener("click", async () => {
    const label = button.textContent;
    try {
      await navigator.clipboard.writeText(button.dataset.copy);
      button.textContent = "Copied ✓";
    } catch {
      button.textContent = "Ctrl+C";
    }
    setTimeout(() => {
      button.textContent = label;
    }, 1600);
  });
}

// Install tabs: every group shows the same system, the visitor's own at first.
function showSystem(name) {
  for (const group of document.querySelectorAll("[data-tabs]")) {
    for (const tab of group.querySelectorAll("[data-tab]")) {
      tab.setAttribute("aria-selected", String(tab.dataset.tab === name));
    }
    for (const panel of group.querySelectorAll("[data-panel]")) {
      panel.hidden = panel.dataset.panel !== name;
    }
  }
}

for (const tab of document.querySelectorAll("[data-tab]")) {
  tab.addEventListener("click", () => showSystem(tab.dataset.tab));
}

const platform = (navigator.userAgentData && navigator.userAgentData.platform) || navigator.platform || navigator.userAgent;
if (/win/i.test(platform)) {
  showSystem("windows");
}