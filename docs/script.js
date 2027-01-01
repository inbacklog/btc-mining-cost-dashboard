function copyWithFallback(text) {
  const textArea = document.createElement("textarea");
  textArea.value = text;
  textArea.setAttribute("readonly", "");
  textArea.style.position = "fixed";
  textArea.style.opacity = "0";
  document.body.appendChild(textArea);
  textArea.select();

  try {
    if (!document.execCommand("copy")) {
      throw new Error("Clipboard copy was unavailable");
    }
  } finally {
    textArea.remove();
  }
}

for (const copyButton of document.querySelectorAll("[data-copy]")) {
  const addressElement = document.getElementById(copyButton.dataset.copy);
  let reset;
  copyButton.addEventListener("click", async () => {
    const address = addressElement.textContent;

    try {
      if (navigator.clipboard?.writeText) {
        try {
          await navigator.clipboard.writeText(address);
        } catch {
          copyWithFallback(address);
        }
      } else {
        copyWithFallback(address);
      }

      copyButton.textContent = "Copied";
    } catch {
      const selection = globalThis.getSelection();
      const range = document.createRange();
      range.selectNodeContents(addressElement);
      selection.removeAllRanges();
      selection.addRange(range);
      copyButton.textContent = "Address selected";
    }
    clearTimeout(reset);
    reset = setTimeout(() => { copyButton.textContent = "Copy address"; }, 2500);
  });
}
