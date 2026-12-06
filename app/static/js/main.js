// TriaSehat: interaksi umum (menu, form prediksi, konfirmasi hapus, animasi bar, lightbox)
document.addEventListener("DOMContentLoaded", () => {
  // Menu mobile
  const toggle = document.querySelector(".nav-toggle");
  const links = document.querySelector(".nav-links");
  if (toggle && links) {
    toggle.addEventListener("click", () => {
      const open = links.classList.toggle("open");
      toggle.setAttribute("aria-expanded", open);
    });
  }

  // Animasi progress bar saat terlihat di layar
  const bars = document.querySelectorAll(".bars");
  if ("IntersectionObserver" in window) {
    const io = new IntersectionObserver((entries) => {
      entries.forEach((e) => {
        if (e.isIntersecting) { e.target.classList.add("ready"); io.unobserve(e.target); }
      });
    }, { threshold: 0.2 });
    bars.forEach((b) => io.observe(b));
  } else {
    bars.forEach((b) => b.classList.add("ready"));
  }

  // Form prediksi: hitung karakter/kata, isi contoh, loading state
  const ta = document.getElementById("symptoms");
  if (ta) {
    const chars = document.getElementById("char-count");
    const words = document.getElementById("word-count");
    const update = () => {
      chars.textContent = ta.value.length;
      const n = ta.value.trim() ? ta.value.trim().split(/\s+/).length : 0;
      words.textContent = `${n} kata`;
    };
    ta.addEventListener("input", update);
    update();

    document.querySelectorAll("[data-example]").forEach((chip) => {
      chip.addEventListener("click", () => {
        ta.value = chip.dataset.example;
        update();
        ta.focus();
      });
    });

    const form = document.getElementById("predict-form");
    const btn = document.getElementById("submit-btn");
    form.addEventListener("submit", (ev) => {
      if (ta.value.trim().length < 15) {
        ev.preventDefault();
        ta.focus();
        ta.setCustomValidity("Deskripsi keluhan minimal 15 karakter.");
        ta.reportValidity();
        ta.setCustomValidity("");
        return;
      }
      btn.classList.add("loading");
      btn.querySelector(".btn-text").textContent = "Menganalisis...";
    });
  }

  // Konfirmasi hapus pakai modal
  const modal = document.getElementById("confirm-modal");
  let pendingForm = null;
  const closeModal = () => { modal.hidden = true; pendingForm = null; };
  document.querySelectorAll("form.js-delete").forEach((f) => {
    f.addEventListener("submit", (ev) => {
      if (f.dataset.confirmed) return;
      ev.preventDefault();
      pendingForm = f;
      document.getElementById("confirm-text").textContent =
        `${f.dataset.label || "Data ini"} akan dihapus permanen dari database`;
      modal.hidden = false;
      document.getElementById("confirm-yes").focus();
    });
  });
  if (modal) {
    modal.querySelector("[data-close]").addEventListener("click", closeModal);
    modal.addEventListener("click", (e) => { if (e.target === modal) closeModal(); });
    document.getElementById("confirm-yes").addEventListener("click", () => {
      if (!pendingForm) return;
      pendingForm.dataset.confirmed = "1";
      pendingForm.submit();
    });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeModal(); });
  }

  // Lightbox gambar (confusion matrix, dll.)
  const lb = document.getElementById("lightbox");
  if (lb) {
    document.querySelectorAll(".figure img").forEach((img) => {
      img.addEventListener("click", () => {
        lb.querySelector("img").src = img.src;
        lb.hidden = false;
      });
    });
    lb.addEventListener("click", () => { lb.hidden = true; });
  }
});
