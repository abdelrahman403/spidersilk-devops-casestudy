// Lightweight client-side enhancement: show the selected filename and
// a simple "uploading..." state. Served by the Nginx sidecar from shared storage.
document.addEventListener("DOMContentLoaded", function () {
    const form = document.querySelector(".upload-form");
    if (!form) return;

    const fileInput = form.querySelector('input[type="file"]');
    const button = form.querySelector("button");

    form.addEventListener("submit", function () {
        if (fileInput && fileInput.files.length > 0) {
            button.textContent = "Processing " + fileInput.files[0].name + "...";
            button.disabled = true;
        }
    });
});
