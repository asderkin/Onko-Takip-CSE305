"use strict";

const view = document.querySelector("#view");
const notice = document.querySelector("#notice");
const picker = document.querySelector("#profile-picker");
const select = document.querySelector("#selected-profile");
const storageKey = "onko-takip.selected-profile";

let profiles = [];
let selectedId = Number(localStorage.getItem(storageKey));
let ocrLanguages = "";
let renderVersion = 0;

const escapeHtml = value => String(value).replace(/[&<>"']/g, character => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
})[character]);

async function api(path, method = "GET", payload) {
  const response = await fetch(path, {
    method,
    ...(payload === undefined ? {} : {
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "İşlem tamamlanamadı.");
  return data;
}

function message(text = "", error = false) {
  notice.hidden = !text;
  notice.textContent = text;
  notice.classList.toggle("error", error);
}

function showError(target, error) {
  target.hidden = false;
  target.textContent = error.message || "İşlem tamamlanamadı. Tekrar deneyin.";
}

function currentProfile() {
  return profiles.find(profile => profile.id === selectedId);
}

function chooseProfile(id) {
  selectedId = id;
  localStorage.setItem(storageKey, String(id));
  updatePicker();
}

function updatePicker() {
  picker.hidden = !profiles.length;
  select.replaceChildren(...profiles.map(profile => new Option(profile.name, profile.id)));
  select.value = String(selectedId);
}

function profilePath(id = selectedId) {
  return `/api/patients/${id}/documents`;
}

function go(route) {
  const hash = "#" + route;
  if (location.hash === hash) render();
  else location.hash = hash;
}

function dateLabel(date) {
  return new Intl.DateTimeFormat("tr-TR", { dateStyle: "medium" }).format(new Date(date));
}

function home(profile) {
  view.innerHTML = `
    <section class="hero">
      <div class="hero-copy">
        <h1>Sağlık kayıtlarınız bir arada</h1>
        <p>Profilinizi oluşturun, rapor görsellerini ekleyin ve kaydetmeden önce okunan metni kontrol edin.</p>
        <a class="button" href="${profile ? "#records/import" : "#profile/new"}">${profile ? "Rapor ekle" : "Profil oluştur"}</a>
      </div>
    </section>
    <div class="dashboard">
      <a class="tile" href="#profile">
        <span class="tile-symbol" aria-hidden="true">◉</span>
        <span><strong>Hasta profili</strong><small>${profile ? escapeHtml(profile.name) : "Profillerinizi ekleyin ve düzenleyin"}</small></span>
        <span class="arrow" aria-hidden="true">›</span>
      </a>
      <a class="tile" href="#records">
        <span class="tile-symbol" aria-hidden="true">▤</span>
        <span><strong>Rapor zaman çizelgesi</strong><small>Tarihe göre raporlar ve Türkçe terim açıklamaları</small></span>
        <span class="arrow" aria-hidden="true">›</span>
      </a>
    </div>`;
}

function editProfile(profile, version) {
  view.innerHTML = `
    <div class="page-heading">
      <div><h1>${profile ? "Hasta profili" : "Yeni profil"}</h1>
      <p>Belgeler seçili hasta profiline kaydedilir.</p></div>
      ${profile ? '<a class="button secondary" href="#profile/new">Yeni profil oluştur</a>' : ""}
    </div>
    <form class="panel form" id="profile-form">
      <label for="name">Ad soyad</label>
      <input id="name" name="name" required maxlength="100" value="${escapeHtml(profile?.name ?? "")}">
      <div class="field-grid">
        <div>
          <label for="age">Yaş</label>
          <input id="age" name="age" type="number" inputmode="numeric" required min="0" max="130" value="${profile?.age ?? ""}">
        </div>
        <div>
          <label for="diagnosis">Tanı türü <span class="optional">(isteğe bağlı)</span></label>
          <input id="diagnosis" name="diagnosis_type" maxlength="120" value="${escapeHtml(profile?.diagnosis_type ?? "")}">
        </div>
      </div>
      <p class="form-error" role="alert" hidden></p>
      <div class="actions">
        <button type="submit">${profile ? "Değişiklikleri kaydet" : "Profil oluştur"}</button>
        <a class="button secondary" href="${profile || !profiles.length ? "#home" : "#profile"}">Vazgeç</a>
      </div>
    </form>`;

  const form = view.querySelector("form");
  form.addEventListener("submit", async event => {
    event.preventDefault();
    const submit = form.querySelector("button");
    submit.disabled = true;
    try {
      const values = new FormData(form);
      const payload = {
        name: values.get("name"),
        age: Number(values.get("age")),
        diagnosis_type: values.get("diagnosis_type"),
      };
      const path = profile ? `/api/patients/${profile.id}` : "/api/patients";
      const saved = await api(path, profile ? "PUT" : "POST", payload);
      profiles = await api("/api/patients");
      if (version !== renderVersion) {
        updatePicker();
        return;
      }
      chooseProfile(saved.id);
      message("Profil kaydedildi.");
      go("profile");
    } catch (error) {
      showError(form.querySelector(".form-error"), error);
    } finally {
      submit.disabled = false;
    }
  });
}

function noProfile() {
  view.innerHTML = `
    <div class="page-heading"><h1>Rapor zaman çizelgesi</h1></div>
    <section class="panel empty">
      <h2>Önce bir profil oluşturun</h2>
      <p>Raporlarınız seçili profilde saklanır.</p>
      <a class="button" href="#profile/new">Profil oluştur</a>
    </section>`;
}

async function records(profile, version) {
  view.innerHTML = `
    <div class="page-heading">
      <div><h1>Rapor zaman çizelgesi</h1><p>${escapeHtml(profile.name)}</p></div>
      <a class="button" href="#records/import">Rapor ekle</a>
    </div>
    <div id="record-list" aria-live="polite"><p>Kayıtlar yükleniyor…</p></div>`;
  const list = view.querySelector("#record-list");
  try {
    const documents = await api(profilePath(profile.id));
    if (version !== renderVersion) return;
    if (!documents.length) {
      list.innerHTML = `
        <section class="panel empty">
          <h2>Bu profilde henüz belge yok</h2>
          <p>Bir rapor görseli ekleyerek başlayın.</p>
        </section>`;
      return;
    }
    list.innerHTML = `
      <ul class="records panel">
        ${documents.map(document => `
          <li><a href="#records/${document.id}">
            <span class="tile-symbol" aria-hidden="true">▤</span>
            <span><strong>${escapeHtml(document.filename)}</strong><small>${document.clinical_date ? dateLabel(document.clinical_date+'T12:00') : 'Rapor tarihi yok'} · Yükleme ${dateLabel(document.upload_date)}</small></span>
            <span class="arrow" aria-hidden="true">›</span>
          </a></li>`).join("")}
      </ul>`;
  } catch (error) {
    showError(list, error);
  }
}

function readFile(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.addEventListener("load", () => resolve(reader.result));
    reader.addEventListener("error", () => reject(new Error("Görsel açılamadı. Tekrar deneyin.")));
    reader.readAsDataURL(file);
  });
}

function importReport(profile, version) {
  view.innerHTML = `
    <a class="back" href="#records">‹ Rapor zaman çizelgesi</a>
    <div class="page-heading">
      <div><h1>Rapor ekle</h1><p>Kaydedilecek profil: <strong>${escapeHtml(profile.name)}</strong></p></div>
    </div>
    <section class="panel form">
      <form id="scan-form">
        <label for="report-file">Rapor görseli</label>
        <input id="report-file" type="file" accept="image/png,image/jpeg">
        <p class="hint">JPG veya PNG, en fazla 8 MB. Tek sayfalık, net bir görsel seçin.</p>
        ${ocrLanguages ? "" : '<p class="setup-message">OCR için Windows tanıma dili veya Tesseract kurulumu gerekiyor. Kurulum adımları README dosyasında.</p>'}
        <div class="actions">
          <button type="submit">Metni oku</button>
          <button type="button" class="secondary" id="use-sample">Örnek raporu kullan</button>
        </div>
        <p id="scan-status" class="hint" role="status" hidden></p>
        <p id="scan-error" class="form-error" role="alert" hidden></p>
      </form>
      <form id="review-form" hidden>
        <label for="clinical">Rapor tarihi (belgede yazan tarih)</label>
        <input id="clinical" type="date" required>
        <div class="comparison">
          <figure class="original">
            <figcaption>Orijinal rapor</figcaption>
            <img id="scan-image" alt="Yüklenen rapor görseli">
          </figure>
          <div class="transcription">
            <label for="extracted-text">OCR metni</label>
            <p class="hint" id="review-help">Görselle karşılaştırın ve okuma hatalarını düzeltin.</p>
            <textarea id="extracted-text" rows="9" maxlength="100000" aria-describedby="review-help" required></textarea>
          </div>
        </div>
        <p id="save-error" class="form-error" role="alert" hidden></p>
        <div class="actions">
          <button type="submit">Onayla ve kaydet</button>
        </div>
      </form>
    </section>`;

  const scanForm = view.querySelector("#scan-form");
  const fileInput = view.querySelector("#report-file");
  const status = view.querySelector("#scan-status");
  const scanError = view.querySelector("#scan-error");
  const review = view.querySelector("#review-form");
  const text = view.querySelector("#extracted-text");
  const saveError = view.querySelector("#save-error");
  const controls = [...scanForm.querySelectorAll("input, button")];
  let draft;

  function clearDraft() {
    review.hidden = true;
    scanError.hidden = true;
    saveError.hidden = true;
    draft = undefined;
    review.reset();
  }

  async function scan(loadFile) {
    clearDraft();
    controls.forEach(control => { control.disabled = true; });
    status.textContent = "Görsel okunuyor…";
    status.hidden = false;
    try {
      const file = await loadFile();
      if (!file) throw new Error("Önce bir JPG veya PNG görseli seçin.");
      if (file.size > 8 * 1024 * 1024) throw new Error("Görsel en fazla 8 MB olabilir.");
      const dataUrl = await readFile(file);
      const image = dataUrl.slice(dataUrl.indexOf(",") + 1);
      const result = await api("/api/ocr", "POST", { image });
      if (version !== renderVersion) return;
      draft = { filename: file.name, image };
      view.querySelector("#scan-image").src = `data:${result.image_type};base64,${image}`;
      text.value = result.text;
      review.hidden = false;
      text.focus();
    } catch (error) {
      showError(scanError, error);
    } finally {
      status.hidden = true;
      controls.forEach(control => { control.disabled = false; });
    }
  }

  fileInput.addEventListener("change", clearDraft);
  scanForm.addEventListener("submit", event => {
    event.preventDefault();
    scan(() => fileInput.files[0]);
  });
  view.querySelector("#use-sample").addEventListener("click", () => {
    fileInput.value = "";
    scan(async () => {
      const response = await fetch("/sample-report.png");
      if (!response.ok) throw new Error("Örnek rapor açılamadı.");
      return new File([await response.blob()], "ornek-rapor.png", { type: "image/png" });
    });
  });
  review.addEventListener("submit", async event => {
    event.preventDefault();
    if (!draft || selectedId !== profile.id || version !== renderVersion) return;
    const submit = review.querySelector("button");
    saveError.hidden = true;
    submit.disabled = true;
    controls.forEach(control => { control.disabled = true; });
    try {
      const saved = await api(profilePath(profile.id), "POST", { ...draft, clinical_date: review.querySelector("#clinical").value, text: text.value });
      if (version !== renderVersion) return;
      message("Rapor seçili profile kaydedildi.");
      go(`records/${saved.id}`);
    } catch (error) {
      showError(saveError, error);
    } finally {
      submit.disabled = false;
      controls.forEach(control => { control.disabled = false; });
    }
  });
}

async function openDocument(profile, id, version) {
  view.innerHTML = '<a class="back" href="#records">‹ Rapor zaman çizelgesi</a><p id="document-status">Belge açılıyor…</p>';
  const status = view.querySelector("#document-status");
  const path = `${profilePath(profile.id)}/${id}`;
  try {
    const document = await api(path);
    if (version !== renderVersion) return;
    view.innerHTML = `
      <a class="back" href="#records">‹ Rapor zaman çizelgesi</a>
      <div class="page-heading">
        <div><h1>${escapeHtml(document.filename)}</h1>
        <p>${escapeHtml(profile.name)} · ${document.clinical_date ? dateLabel(document.clinical_date+'T12:00') : 'Rapor tarihi yok'}</p></div>
      </div>
      <section class="panel comparison">
        <figure class="original">
          <figcaption>Orijinal rapor</figcaption>
          <img src="${path}/image" alt="Kaydedilen orijinal rapor görseli">
        </figure>
        <div class="transcription">
          <h2>Onaylanan metin</h2>
          <div class="saved-text">${escapeHtml(document.raw_content)}</div>
          <h2>Türkçe terim rehberi</h2>
          <p class="hint">Bu sözlük yalnızca terimleri açıklar. Bulguları yorumlamaz. Metni aslıyla karşılaştırın.</p>
          ${document.explanation.map(line => `<article class="note">
            <strong>${escapeHtml(line.source)}</strong>
            ${line.notes.map(n=>`<p>${escapeHtml(n)}</p>`).join("")}
            ${line.review ? "<b>Kontrol gerekli · Bu satırı aslıyla doğrulayın.</b>" : ""}
          </article>`).join("")}
        </div>
      </section>`;
  } catch (error) {
    showError(status, error);
  }
}

function render() {
  const version = ++renderVersion;
  const [route, detail] = location.hash.slice(1).split("/");
  const active = ["profile", "records"].includes(route) ? route : "home";
  const profile = currentProfile();
  for (const link of document.querySelectorAll("[data-nav]")) {
    if (link.dataset.nav === active) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  if (active === "home") home(profile);
  else if (active === "profile") editProfile(detail === "new" ? null : profile, version);
  else if (!profile) noProfile();
  else if (detail === "import") importReport(profile, version);
  else if (/^[1-9]\d*$/.test(detail ?? "")) openDocument(profile, detail, version);
  else records(profile, version);
  window.scrollTo(0, 0);
}

select.addEventListener("change", () => {
  message();
  chooseProfile(Number(select.value));
  if (location.hash.startsWith("#records/")) go("records");
  else if (location.hash === "#profile/new") go("profile");
  else render();
});
window.addEventListener("hashchange", render);
document.querySelector(".header").addEventListener("click", event => {
  if (event.target.closest("a")) message();
});

(async function start() {
  try {
    const [patientList, status] = await Promise.all([api("/api/patients"), api("/api/status")]);
    profiles = patientList;
    ocrLanguages = status.ocr_languages;
    chooseProfile(currentProfile()?.id ?? profiles[0]?.id ?? 0);
    render();
  } catch (error) {
    message("Uygulama açılamadı. Yerel sunucunun çalıştığını kontrol edin.", true);
  }
})();
