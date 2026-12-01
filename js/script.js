// GANTI URL DI BAWAH INI DENGAN URL RENDER KAMU NANTI (tanpa garis miring di akhir)
const BACKEND_URL = "https://d-music.onrender.com";

let currentUrl = "";

function formatDurasi(detik) {
  if (!detik) return "";
  const menit = Math.floor(detik / 60);
  const sisa = detik % 60;
  return `${menit}:${String(sisa).padStart(2, "0")}`;
}

function setStatus(type, message) {
  const statusText = document.getElementById("statusText");
  statusText.className = `status ${type}`;
  statusText.innerText = message;
}

function toggleResolusi() {
  const format = document.getElementById("formatSelect").value;
  const qualityField = document.getElementById("qualityField");
  if (format === "mp4") {
    qualityField.classList.remove("hidden");
  } else {
    qualityField.classList.add("hidden");
  }
}

async function cekVideo() {
  const urlInput = document.getElementById("ytUrl").value.trim();
  const btnCheck = document.getElementById("btnCheck");
  const previewBox = document.getElementById("previewBox");

  if (!urlInput) {
    setStatus("error", "Masukkan link YouTube-nya dulu!");
    return;
  }

  btnCheck.disabled = true;
  btnCheck.innerText = "Mengecek...";
  previewBox.classList.add("hidden");
  setStatus("loading", "Mengambil informasi video...");

  try {
    const response = await fetch(`${BACKEND_URL}/info?url=${encodeURIComponent(urlInput)}`);
    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.detail || "Gagal mengambil info video.");
    }

    currentUrl = urlInput;
    document.getElementById("thumbImg").src = data.thumbnail || "";
    document.getElementById("videoTitle").innerText = data.title;
    document.getElementById("videoMeta").innerText =
      [data.uploader, formatDurasi(data.duration)].filter(Boolean).join(" • ");

    // Isi pilihan resolusi dari backend
    const qualitySelect = document.getElementById("qualitySelect");
    qualitySelect.innerHTML = "";
    data.resolutions.forEach((res) => {
      const opt = document.createElement("option");
      opt.value = res;
      opt.textContent = `${res}p`;
      if (res === 720) opt.selected = true;
      qualitySelect.appendChild(opt);
    });

    toggleResolusi();
    previewBox.classList.remove("hidden");
    setStatus("success", "Video ditemukan! Pilih format lalu klik Download.");
  } catch (error) {
    setStatus("error", `Error: ${error.message}`);
  } finally {
    btnCheck.disabled = false;
    btnCheck.innerText = "Cek Video";
  }
}

async function downloadMedia() {
  const format = document.getElementById("formatSelect").value;
  const quality = document.getElementById("qualitySelect").value || "720";
  const btnDownload = document.getElementById("btnDownload");
  const btnCheck = document.getElementById("btnCheck");

  if (!currentUrl) {
    setStatus("error", "Cek video terlebih dahulu!");
    return;
  }

  btnDownload.disabled = true;
  btnCheck.disabled = true;
  btnDownload.innerText = "Memproses...";
  setStatus(
    "loading",
    `Sedang memproses ${format.toUpperCase()}${format === "mp4" ? ` (${quality}p)` : ""}... (bisa makan waktu 15–60 detik)`
  );

  try {
    const params = new URLSearchParams({
      url: currentUrl,
      format: format,
      quality: quality,
    });

    const response = await fetch(`${BACKEND_URL}/download?${params.toString()}`);

    if (!response.ok) {
      const errData = await response.json();
      throw new Error(errData.detail || "Gagal memproses media.");
    }

    const disposition = response.headers.get("Content-Disposition");
    let filename = `d-music.${format}`;
    if (disposition && disposition.includes("filename=")) {
      filename = disposition.split("filename=")[1].replace(/["']/g, "").trim();
    }

    const blob = await response.blob();
    const downloadUrl = window.URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = downloadUrl;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(downloadUrl);

    setStatus("success", `Berhasil! File ${format.toUpperCase()} sedang diunduh.`);
  } catch (error) {
    setStatus("error", `Error: ${error.message}`);
  } finally {
    btnDownload.disabled = false;
    btnCheck.disabled = false;
    btnDownload.innerText = "Download";
  }
}

// Tekan Enter di input langsung cek video
document.getElementById("ytUrl").addEventListener("keydown", (e) => {
  if (e.key === "Enter") cekVideo();
});
