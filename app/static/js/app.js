if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/service-worker.js").catch(() => {});
  });
}

document.querySelectorAll("[data-confirm-submit]").forEach((form) => {
  form.addEventListener("submit", (event) => {
    const message = form.dataset.confirmSubmit || "Bạn chắc chắn muốn tiếp tục?";
    if (!window.confirm(message)) {
      event.preventDefault();
    }
  });
});
