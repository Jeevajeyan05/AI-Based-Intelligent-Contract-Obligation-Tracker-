document.addEventListener("DOMContentLoaded", () => {
  const fileInput = document.getElementById("document");
  const fileName = document.getElementById("fileName");
  if (fileInput && fileName) fileInput.addEventListener("change", () => {
    fileName.textContent = fileInput.files.length ? `Selected: ${fileInput.files[0].name}` : "";
  });
  document.querySelectorAll("[data-confirm]").forEach(el => el.addEventListener("click", e => {
    if (!confirm(el.dataset.confirm)) e.preventDefault();
  }));
});