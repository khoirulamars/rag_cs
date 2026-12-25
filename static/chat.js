const el = (id) => document.getElementById(id);
const gaya = {
  "Kemungkinan ditanggung": "ya",
  "Kemungkinan tidak ditanggung": "tidak",
  "Perlu dicek": "cek",
};
const namaProduk = { hp: "HP", laptop: "Laptop", tv: "TV" };
const PESAN_SERVER = "Server belum terhubung. Jalankan aplikasinya, lalu buka http://localhost:8000.";
let memproses = false;

const sekarang = new Date();
el("tanggal").max = new Date(sekarang - sekarang.getTimezoneOffset() * 60000).toISOString().slice(0, 10);

const salinTemplate = (id) => el(id).content.firstElementChild.cloneNode(true);

function sesuaikanTinggi(textarea) {
  textarea.style.height = "auto";
  textarea.style.height = `${textarea.scrollHeight + textarea.offsetHeight - textarea.clientHeight}px`;
}

function isiForm({ produk, tanggal_beli, keluhan }) {
  document.querySelector(`input[name=produk][value=${produk}]`).checked = true;
  el("tanggal").value = tanggal_beli ?? "";
  el("keluhan").value = keluhan;
  sesuaikanTinggi(el("keluhan"));
  el("keluhan").focus();
}

function ringkasan({ produk, tanggal_beli }) {
  if (!tanggal_beli) return `${namaProduk[produk]}, tanggal beli tidak diketahui`;
  const tanggal = new Date(`${tanggal_beli}T00:00`).toLocaleDateString("id-ID", { dateStyle: "long" });
  return `${namaProduk[produk]}, dibeli ${tanggal}`;
}

function buatKlaim(klaim) {
  const artikel = salinTemplate("t-klaim");
  artikel.querySelector(".ringkasan").textContent = ringkasan(klaim);
  artikel.querySelector(".isi").textContent = klaim.keluhan;
  artikel.querySelector("time").textContent = new Date().toLocaleTimeString("id-ID", { hour: "2-digit", minute: "2-digit" });
  artikel.querySelector(".ubah").addEventListener("click", () => isiForm(klaim));
  return artikel;
}

function buat(tag, kelas, teks = "") {
  const elemen = document.createElement(tag);
  elemen.className = kelas;
  elemen.textContent = teks;
  return elemen;
}

function barisSumber(sumber) {
  const ringkas = document.createElement("summary");
  ringkas.append(...["kode", "judul", "dokumen"].map((nama) => buat("span", nama, sumber[nama])));
  ringkas.insertAdjacentHTML("beforeend", '<svg aria-hidden="true"><use href="#i-buka"/></svg>');
  const detail = document.createElement("details");
  detail.append(ringkas, buat("p", "pasal", sumber.isi));
  const li = document.createElement("li");
  li.append(detail);
  return li;
}

const tanggalSingkat = (iso) =>
  new Date(`${iso}T00:00`).toLocaleDateString("id-ID", { day: "numeric", month: "short", year: "numeric" });

function isiGaransi(bagian, garansi) {
  const beli = new Date(garansi.tanggal_beli);
  const berakhir = new Date(garansi.berakhir);
  const hariIni = new Date(garansi.hari_ini);
  const habis = garansi.sisa_hari < 0;
  const rentang = Math.max(berakhir, hariIni) - beli;
  const posisi = (tanggal) => `${((tanggal - beli) / rentang) * 100}%`;

  bagian.hidden = false;
  bagian.classList.toggle("habis", habis);
  bagian.querySelector(".nama-garansi").textContent = `Garansi ${garansi.komponen} ${garansi.bulan} bulan`;
  bagian.querySelector(".sisa").textContent = habis
    ? `Lewat ${-garansi.sisa_hari} hari`
    : garansi.sisa_hari === 0 ? "Hari terakhir" : `Sisa ${garansi.sisa_hari} hari`;
  bagian.querySelector(".jalur").style.width = posisi(berakhir);
  bagian.querySelector(".titik").style.left = posisi(hariIni);

  const tanggal = [["Dibeli", garansi.tanggal_beli], ["Hari ini", garansi.hari_ini], ["Garansi berakhir", garansi.berakhir]];
  if (habis) tanggal.push(tanggal.splice(1, 1)[0]);
  bagian.querySelector("dl").replaceChildren(...tanggal.map(([nama, iso]) => {
    const div = document.createElement("div");
    div.append(buat("dt", "", nama), buat("dd", "", tanggalSingkat(iso)));
    return div;
  }));
}

function buatHasil(data) {
  const hasil = salinTemplate("t-hasil");
  const jenis = gaya[data.status] ?? "cek";
  hasil.classList.add(jenis);
  hasil.querySelector(".lambang use").setAttribute("href", `#i-${jenis}`);
  hasil.querySelector(".status").textContent = data.status;
  hasil.querySelector(".alasan").textContent = data.alasan;
  hasil.querySelector(".koreksi").hidden = !data.dikoreksi;
  if (data.garansi) isiGaransi(hasil.querySelector(".garansi"), data.garansi);

  const daftar = hasil.querySelector(".sumber");
  daftar.replaceChildren(...data.sumber.map(barisSumber));
  if (!data.sumber.length) {
    daftar.previousElementSibling.hidden = true;
    daftar.append(buat("li", "nihil", "Tidak ada aturan yang dikutip untuk penilaian ini."));
  }

  const draf = hasil.querySelector(".draf");
  const label = hasil.querySelector(".salin span");
  draf.value = data.draf_balasan;
  draf.addEventListener("input", () => {
    sesuaikanTinggi(draf);
    label.textContent = "Salin";
  });
  hasil.querySelector(".salin").addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(draf.value);
      label.textContent = "Tersalin";
    } catch (error) {
      // Clipboard hanya tersedia di localhost atau HTTPS, jadi pilih teksnya agar bisa disalin manual.
      console.error(error);
      draf.select();
      label.textContent = "Tekan Ctrl+C";
    }
  });
  return hasil;
}

function pesanGalat(error) {
  if (error.status === 422) return "Isian belum sesuai. Periksa tanggal dan keluhannya, lalu kirim lagi.";
  if (error.status === undefined || error.status === 404 || error.status === 405) return PESAN_SERVER;
  return "Klaim gagal diproses. Coba kirim lagi.";
}

async function cekKoneksi() {
  let siap = false;
  try {
    siap = (await fetch("/health")).ok;
  } catch {
    // Server mati atau halaman dibuka langsung sebagai file.
  }
  el("koneksi").className = siap ? "siap" : "putus";
  el("koneksi").textContent = siap ? "Terhubung" : "Server belum terhubung";
}

el("form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const klaim = {
    produk: document.querySelector("input[name=produk]:checked").value,
    tanggal_beli: el("tanggal").value || null,
    keluhan: el("keluhan").value.trim(),
  };
  if (memproses || klaim.keluhan.length < 3) return;

  memproses = true;
  el("kirim").disabled = el("bersihkan").disabled = true;
  el("sambutan").hidden = true;
  el("bersihkan").hidden = false;
  const artikel = buatKlaim(klaim);
  const jawaban = artikel.querySelector(".jawaban");
  el("percakapan").append(artikel);
  // Tanggal ikut dikosongkan supaya tidak terbawa ke klaim pelanggan berikutnya.
  isiForm({ produk: klaim.produk, tanggal_beli: null, keluhan: "" });
  artikel.scrollIntoView({ block: "start" });

  try {
    const response = await fetch("/query", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(klaim),
    });
    if (!response.ok) throw Object.assign(new Error(`HTTP ${response.status}`), { status: response.status });
    jawaban.replaceChildren(buatHasil(await response.json()));
    sesuaikanTinggi(jawaban.querySelector(".draf"));
  } catch (error) {
    console.error(error);
    jawaban.replaceChildren(buat("p", "galat", pesanGalat(error)));
    if (!el("keluhan").value) isiForm(klaim);
    cekKoneksi();
  } finally {
    memproses = false;
    el("kirim").disabled = el("bersihkan").disabled = false;
    artikel.scrollIntoView({ block: "start" });
  }
});

el("keluhan").addEventListener("input", () => sesuaikanTinggi(el("keluhan")));
el("keluhan").addEventListener("keydown", (event) => {
  // Di layar sentuh, Enter tetap membuat baris baru.
  if (event.key !== "Enter" || event.shiftKey || event.isComposing || !matchMedia("(pointer: fine)").matches) return;
  event.preventDefault();
  if (!memproses) el("form").requestSubmit();
});

document.querySelectorAll(".contoh button").forEach((tombol) => {
  tombol.addEventListener("click", () => isiForm({ ...tombol.dataset, tanggal_beli: null }));
});

el("bersihkan").addEventListener("click", () => {
  el("percakapan").replaceChildren();
  el("sambutan").hidden = false;
  el("bersihkan").hidden = true;
  el("keluhan").focus();
});

window.addEventListener("resize", () => document.querySelectorAll(".draf").forEach(sesuaikanTinggi));
window.addEventListener("focus", cekKoneksi);
cekKoneksi();
