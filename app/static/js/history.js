// Halaman Riwayat: grafik utama (Chart.js) + pencarian & filter tabel
document.addEventListener("DOMContentLoaded", () => {
  const data = JSON.parse(document.getElementById("chart-data").textContent);

  if (window.Chart) {
    const muted = "#7d918e";
    const grid = "rgba(226, 238, 236, 0.06)";
    const top = data.disease.slice(0, 10);
    Chart.defaults.font.family = "'IBM Plex Mono', ui-monospace, monospace";
    Chart.defaults.font.size = 12;
    Chart.defaults.color = muted;

    new Chart(document.getElementById("chart-disease"), {
      type: "bar",
      data: {
        labels: top.map((d) => d[0]),
        datasets: [{
          data: top.map((d) => d[1]),
          // aksen hanya untuk penyakit terbanyak, sisanya netral
          backgroundColor: top.map((_, i) => (i === 0 ? "#4fb3a5" : "#3b5156")),
          borderRadius: 3,
          barThickness: 14,
        }],
      },
      options: {
        indexAxis: "y",
        maintainAspectRatio: false,
        animation: { duration: 400, easing: "easeOutQuart" },
        plugins: {
          legend: { display: false },
          tooltip: {
            backgroundColor: "#1b2c30", borderColor: "rgba(226,238,236,0.14)", borderWidth: 1,
            titleColor: "#e6eeec", bodyColor: "#a2b4b1", padding: 10, displayColors: false,
            callbacks: { label: (c) => `${c.parsed.x} konsultasi` },
          },
        },
        scales: {
          x: { beginAtZero: true, ticks: { precision: 0 }, grid: { color: grid }, border: { display: false } },
          y: {
            grid: { display: false }, border: { display: false },
            ticks: { color: "#a2b4b1", font: { family: "'Instrument Sans', system-ui, sans-serif", size: 13 } },
          },
        },
      },
    });
  }

  const search = document.getElementById("table-search");
  const filter = document.getElementById("table-filter");
  const rows = [...document.querySelectorAll("#history-table tbody tr")];
  const count = document.getElementById("table-count");
  const empty = document.getElementById("table-empty");
  const apply = () => {
    const q = search.value.trim().toLowerCase();
    const p = filter.value;
    let shown = 0;
    rows.forEach((tr) => {
      const ok = (!q || tr.textContent.toLowerCase().includes(q)) && (!p || tr.dataset.poli === p);
      tr.hidden = !ok;
      if (ok) shown++;
    });
    count.textContent = shown === rows.length ? `${rows.length} data` : `${shown} dari ${rows.length} data`;
    empty.hidden = shown !== 0;
  };
  search.addEventListener("input", apply);
  filter.addEventListener("change", apply);
});
