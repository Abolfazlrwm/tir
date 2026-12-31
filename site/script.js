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
