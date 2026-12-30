// Kartu inspeksi korosi. Foto diambil di samping unit lewat HP, lalu Foreman memberi score.
// Pilihan foto asli dan peta kerusakan mengikuti dokumentasi corrosion_cs_classification (gambar Base dan Overlay).
import { $, act, age, api, ask, can, day, el, fmt, oldest, picture, router, state, svg, toast, today } from "./ui.js";

const PAGES = { unit: ["Unit", unit], verifikasi: ["Verifikasi", verify], armada: ["Armada", fleet], coating: ["Coating", coating], tindakan: ["Tindakan", actions] };
let cfg, units, tapped;

router(PAGES, async (page, arg) => {
  [cfg, units] = await Promise.all([api("corrosion/config"), api("units")]);
  if (!units.length) throw new Error("Belum ada unit. Import daftar unit dengan perintah pbmm import-units.");
  const latest = await api("corrosion/inspections");
  const wait = latest.filter((r) => r.score == null).length;
  $("#nav").replaceChildren(...Object.entries(PAGES).map(([id, [name]]) =>
    el("a", { href: `#${id}`, "aria-current": id === page ? "page" : null }, name, id === "verifikasi" && wait ? el("b", {}, wait) : null)));
  $("#who").textContent = `${state.me.name} (${state.me.role})`;
  $("#main").replaceChildren(...(await PAGES[page][1](arg, latest)).flat(3).filter(Boolean));
  // Di HP, menekan zona langsung menggeser layar ke tombol foto.
  if (tapped && innerWidth < 860) $("#zone").scrollIntoView({ block: "start" });
  tapped = false;
});

const zoneName = (id) => cfg.zones.find((z) => z.id === id).name;
const cls = (r) => (!r ? "cn" : r.score == null ? "cx" : `c${r.score}`);
const text = (r) => (!r ? "Belum difoto" : r.score == null ? "Menunggu verifikasi" : `Score ${r.score}, ${cfg.scores[r.score].sign.toLowerCase()}`);
const chip = (r) => el("span", { class: `score ${cls(r)}` }, r?.score ?? (r ? "?" : ""));

// Unit: gambar unit dengan enam zona yang bisa ditekan

const DRAW = {
  "Bulldozer": {
    1: ["M165 112 H262 V48 H356 L368 112 V166 H165 Z", 306, 116], 2: ["M34 92 Q70 160 44 232 H70 Q92 160 62 92 Z", 65, 168], 3: ["M74 184 L150 172 H372 V190 H232 L78 208 Z", 262, 187],
    4: ["M76 116 L162 128 V144 L78 134 Z", 118, 136], 5: ["M150 196 H372 Q402 196 402 218 Q402 242 372 242 H150 Q120 242 120 218 Q120 196 150 196 Z", 262, 226], 6: ["M176 250 H346 V268 H176 Z", 262, 266],
  },
  "Wheel loader": {
    1: ["M206 46 H290 L300 96 H410 V152 H206 Z", 300, 132], 2: ["M22 236 L34 168 L84 176 L104 240 Z", 62, 218], 3: ["M88 184 L196 104 L206 120 V154 H408 V176 H206 V150 L104 214 Z", 306, 171],
    4: ["M128 206 L222 178 L226 192 L134 222 Z", 178, 203], 5: ["M232 178 a40 40 0 1 1 -.1 0 Z M368 178 a40 40 0 1 1 -.1 0 Z", 232, 225, 368], 6: ["M280 222 H320 V240 H280 Z", 300, 238],
  },
};

async function unit(arg = "", latest) {
  const [code, z] = arg.split(".");
  const u = units.find((x) => x.code === (code || sessionStorage.getItem("unit"))) || units[0];
  sessionStorage.setItem("unit", u.code);
  const now = Object.fromEntries(latest.filter((r) => r.unit === u.code).map((r) => [r.zone, r]));
  const zone = Number(z) || cfg.zones.find((x) => !now[x.id])?.id || 1;
  const [history, plate] = await Promise.all([api(`corrosion/history/${u.code}`), api(`corrosion/thickness/${u.code}`)]);
  const go = (id) => {
    tapped = true;
    location.hash = `unit/${u.code}.${id}`;
  };
  const shapes = DRAW[u.kind.toLowerCase().includes("loader") ? "Wheel loader" : "Bulldozer"];
  const drawing = svg("svg", { viewBox: "10 36 410 240", role: "group", "aria-label": `Gambar ${u.code} dengan enam zona` });
  for (const { id, name } of cfg.zones) {
    const [d, x, y, x2] = shapes[id];
    drawing.append(svg("path", { d, class: `zone ${cls(now[id])}`, tabindex: 0, role: "button", "aria-pressed": String(id === zone), "aria-label": `Zona ${id}, ${name}. ${text(now[id])}`, onclick: () => go(id), onkeydown: (e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), go(id)) }));
    for (const px of [x, x2]) if (px) drawing.append(svg("text", { x: px, y, class: `tag${now[id]?.score >= 3 ? " w" : ""}`, "aria-hidden": "true" }, String(id)));
  }
  const done = Object.keys(now).length;
  return [
    el("div", { class: "head" }, el("div", {}, el("h2", {}, u.code), el("p", { class: "muted", style: "margin:0" }, `${u.kind}, ${u.location || "lokasi belum diisi"}. ${done} dari 6 zona sudah difoto.`)),
      el("label", {}, "Ganti unit", el("select", { onchange: (e) => (location.hash = `unit/${e.target.value}`) }, units.map((x) => el("option", { selected: x === u }, x.code))))),
    el("div", { class: "unit" },
      el("section", { class: "sheet" }, drawing, el("div", { class: "zones", style: "margin-top:10px" }, cfg.zones.map(({ id, name }) => el("button", { "aria-pressed": String(id === zone), onclick: () => go(id) }, chip(now[id]), `${id}. ${name}`)))),
      el("div", {}, await zonePanel(u, zone, now[zone], history.filter((r) => r.zone === zone)), plate.zones.includes(zone) && platePanel(u, zone, plate))),
  ];
}

async function zonePanel(u, zone, last, history) {
  const out = el("div", { role: "status" });
  const taken = el("input", { type: "date", value: today(), max: today(), "aria-label": "Tanggal foto" });
  const send = async (input) => {
    if (!input.files[0]) return;
    out.replaceChildren(el("p", { class: "result" }, "Foto sedang diperiksa."));
    const body = new FormData();
    for (const [k, v] of Object.entries({ unit: u.code, zone, taken: taken.value, photo: input.files[0] })) body.append(k, v);
    try {
      const r = await api("corrosion/inspections", { method: "POST", body });
      await state.show();
      toast(`Foto zona ${zone} tersimpan${r.suggested == null ? "" : `, usulan score ${r.suggested}`}. Foreman akan memberi score.`);
    } catch (e) {
      out.replaceChildren(el("p", { class: "result no" }, e.message));
      input.value = "";
    }
  };
  const photo = last && (await picture("photo", last.id, `Foto ${u.code} zona ${zone}`));
  if (photo) photo.className = "photo";
  const pick = (label, primary, camera) => el("label", { class: `btn grow${primary ? " primary" : ""}` }, label, el("input", { type: "file", accept: "image/jpeg,image/png", capture: camera && "environment", onchange: (e) => send(e.target) }));
  return el("section", { class: "sheet", id: "zone" },
    el("h3", {}, `Zona ${zone}, ${zoneName(zone)}`), el("p", {}, text(last), last && `. Foto ${day(last.taken)}.`),
    photo,
    last?.score != null && el("p", { style: "margin-top:10px" }, `${cfg.scores[last.score].action}. PIC ${cfg.scores[last.score].pic}.`),
    can("mekanik", "foreman")
      ? el("div", { style: "margin-top:14px" }, el("div", { class: "row" }, pick("Ambil foto", true, true), pick("Pilih file", false, false)), el("label", { style: "margin-top:10px" }, "Tanggal foto", taken))
      : el("p", { class: "muted" }, "Foto diambil oleh Mekanik atau Foreman."),
    out,
    history.length > 1 && el("div", { style: "margin-top:16px" }, el("h3", {}, "Riwayat zona ini"), el("ul", { class: "log" }, history.map((r) => el("li", {}, chip(r), el("span", {}, day(r.taken), r.verified_by && `, dinilai ${r.verified_by}`, r.note && `. ${r.note}`))))));
}

// Tebal plat: hasil ukur dan perkiraan laju korosi per titik
function platePanel(u, zone, plate) {
  const mm = (v) => `${fmt(v, 2)} mm`;
  const points = plate.points.filter((p) => p.zone === zone);
  const result = (f) => [el("p", {}, `Perkiraan hari ini ${mm(f.today.low)} sampai ${mm(f.today.high)}, setahun lagi ${mm(f.next_year.low)} sampai ${mm(f.next_year.high)}. Laju sekitar ${mm(f.loss_per_year)} per tahun.`),
    el("p", { class: f.reaches_minimum ? "bad" : "muted" }, f.minimum_mm == null ? "Tebal minimum zona ini belum ditetapkan, jadi tanggal batasnya belum dihitung." : f.reaches_minimum ? `Bisa mencapai batas ${mm(f.minimum_mm)} mulai ${day(f.reaches_minimum)}.` : `Belum mencapai batas ${mm(f.minimum_mm)} dalam 10 tahun.`)];
  const form = el("form", { class: "row", onsubmit: act(async () => {
    const f = new FormData(form);
    await api("corrosion/thickness", { method: "POST", json: { unit: u.code, zone, point: f.get("point"), day: f.get("day"), mm: Number(f.get("mm")) } });
    await state.show();
    toast("Tebal plat tersimpan.");
  }) }, el("label", { class: "grow" }, "Titik ukur", el("input", { name: "point", required: true, maxlength: 32, placeholder: "Contoh: KIRI 1", list: "points" })), el("datalist", { id: "points" }, points.map((p) => el("option", { value: p.point }))),
    el("label", { class: "grow" }, "Tebal (mm)", el("input", { name: "mm", type: "number", step: "0.01", min: 0.01, max: 200, inputmode: "decimal", required: true })), el("label", { class: "grow" }, "Tanggal", el("input", { name: "day", type: "date", value: today(), max: today(), required: true })), el("button", { class: "grow" }, "Simpan tebal"));
  const t = plate.test;
  return el("section", { class: "sheet", style: "margin-top:14px" }, el("h3", {}, "Tebal plat"),
    points.length ? points.map((p) => el("div", { style: "margin-bottom:12px" }, el("p", {}, el("b", {}, `Titik ${p.point}. `), p.readings.map((r) => `${mm(r.mm)} (${day(r.day)})`).join(", ")), p.forecast ? result(p.forecast) : el("p", { class: "muted" }, p.problem)))
      : el("p", { class: "muted" }, "Belum ada pengukuran. Ukur plat yang catnya sudah rusak dengan ultrasonic thickness gauge, dan ulangi di titik yang sama."),
    points.some((p) => p.forecast) && el("p", { class: "muted" }, t.status === "belum diuji" ? `Model laju korosi belum diuji. Baru ${t.points} dari ${t.need} titik punya tiga pengukuran, jadi jangan dipakai sebagai dasar tunggal.` : `Hasil uji model: ${t.status}. Selisih rata-rata ${mm(t.error_mm)}, garis lurus ${mm(t.line_error_mm)}.`),
    can("mekanik", "foreman") && form);
}

// Verifikasi: satu foto per layar untuk Foreman

async function verify(arg, latest) {
  const queue = latest.filter((r) => r.score == null);
  const r = queue.find((x) => String(x.id) === arg) || queue[0];
  if (!r) return [el("h2", {}, "Verifikasi score"), el("p", { class: "empty" }, "Semua foto sudah punya score. Foto baru dari Mekanik akan muncul di sini.")];
  const photo = await picture("photo", r.id, `Foto ${r.unit} zona ${r.zone}`);
  const map = r.has_map && (await picture("map", r.id, "Peta kerusakan dari model"));
  photo.className = "big";
  const box = el("div", {}, photo);
  if (map) map.className = "big";
  const tabs = map && el("div", { class: "seg", style: "margin-top:10px" }, [["Foto asli", photo], ["Peta kerusakan", map]].map(([t, img], i) => el("button", { "aria-pressed": String(!i), onclick: (e) => {
    box.replaceChildren(img);
    for (const b of e.target.parentNode.children) b.setAttribute("aria-pressed", String(b === e.target));
  } }, t)));
  const note = el("input", { maxlength: 500 });
  const give = (n) => act(async () => {
    await api(`corrosion/inspections/${r.id}/verify`, { method: "POST", json: { score: n, note: note.value } });
    location.hash = "verifikasi";
    await state.show();
    toast(`${r.unit} zona ${r.zone} diberi score ${n}. ${cfg.scores[n].action}.`);
  });
  const mine = can("foreman");
  return [
    el("div", { class: "head" }, el("div", {}, el("h2", {}, `${r.unit}, ${zoneName(r.zone)}`), el("p", { class: "muted", style: "margin:0" }, `Foto ${day(r.taken)}. ${queue.length} foto menunggu score.`)),
      queue.length > 1 && el("a", { class: "btn", href: `#verifikasi/${queue[(queue.indexOf(r) + 1) % queue.length].id}` }, "Lewati dulu")),
    el("div", { class: "check-photo" }, el("div", {}, box, tabs),
      el("div", { class: "sheet" }, el("h3", {}, "Apa yang terlihat di foto?"),
        el("p", { class: "muted" }, r.suggested == null ? "Belum ada model yang disetujui, jadi score ditentukan Foreman." : `Usulan model adalah score ${r.suggested}. Foreman yang memutuskan.`),
        el("div", { class: "pick" }, Object.entries(cfg.scores).map(([n, s]) => el("button", { disabled: !mine, class: r.suggested === Number(n) && "hint", onclick: give(Number(n)) }, el("span", { class: `score c${n}` }, n), el("span", {}, el("b", {}, s.sign), `${s.action}, PIC ${s.pic}`)))),
        mine ? el("label", { style: "margin-top:12px" }, "Catatan, jika perlu", note) : el("p", { class: "muted", style: "margin-top:10px" }, "Hanya Foreman yang bisa memberi score."))),
  ];
}

// Armada: semua unit dan zona dalam satu tabel

function fleet(_, latest) {
  const by = Object.fromEntries(latest.map((r) => [`${r.unit}.${r.zone}`, r]));
  const heavy = latest.filter((r) => r.score >= 3).length;
  return [
    el("h2", {}, "Kondisi armada"), el("p", { class: "muted" }, `${latest.length} dari ${units.length * 6} zona sudah difoto. ${heavy ? `${heavy} zona punya score 3 atau 4.` : "Belum ada zona dengan score 3 atau 4."} Tekan kotak untuk membuka zona.`),
    el("div", { class: "key" }, Object.entries(cfg.scores).map(([n, s]) => el("span", {}, el("span", { class: `score c${n}` }, n), s.sign)), el("span", {}, el("span", { class: "score cx" }, "?"), "Menunggu verifikasi"), el("span", {}, el("span", { class: "score cn" }), "Belum difoto")),
    el("div", { class: "fleet", tabindex: 0 }, el("table", {}, el("thead", {}, el("tr", {}, el("th", { scope: "col" }, "Unit"), cfg.zones.map((z) => el("th", { scope: "col" }, z.name)))),
      el("tbody", {}, units.map((u) => el("tr", {}, el("th", { scope: "row" }, u.code), cfg.zones.map((z) => { const r = by[`${u.code}.${z.id}`]; return el("td", {}, el("a", { href: `#unit/${u.code}.${z.id}`, class: `score ${cls(r)}`, "aria-label": `${u.code} ${z.name}, ${text(r)}` }, r?.score ?? (r ? "?" : ""))); })))))),
  ];
}

// Coating: checklist setelah repainting, langsung menunjukkan lolos atau belum

async function coating() {
  const jobs = await api("corrosion/coatings");
  const q = cfg.coating;
  const list = el("section", { class: "sheet" }, el("h3", {}, "Pekerjaan coating"), jobs.length
    ? el("ul", { class: "log" }, jobs.map((j) => el("li", {}, el("span", { class: j.passed ? "good" : "bad" }, j.passed ? "Lolos" : "Belum lolos"), el("span", {}, `${j.unit}, ${zoneName(j.zone)}, MO ${j.mo_no}, ${day(j.done)}`, j.findings.length > 0 && el("span", { class: "muted" }, `. ${j.findings.join("; ")}.`)))))
    : el("p", { class: "muted", style: "margin:0" }, "Belum ada pekerjaan coating yang dicatat."));
  const title = [el("h2", {}, "Quality check coating"), el("p", { class: "muted" }, "Diisi setelah repainting. Zona dianggap selesai hanya kalau semua butir lolos.")];
  if (!can("foreman")) return [...title, list];
  const num = (v) => (v === "" || v == null ? null : Number(v));
  const need = [
    ["plate_temp_c", "Suhu plat (°C)", `Batas ${q.plate_temp_c.join(" sampai ")} °C`, (v) => v >= q.plate_temp_c[0] && v <= q.plate_temp_c[1]],
    ["salt_mg_m2", "Salt test (mg/m²)", `Maksimal ${q.max_salt_mg_m2} mg/m²`, (v) => v <= q.max_salt_mg_m2],
    ["rh_pct", "RH (%)", q.max_rh_pct == null ? "Dicatat, batas mengikuti data sheet cat" : `Maksimal ${q.max_rh_pct}%`, (v) => q.max_rh_pct == null || v <= q.max_rh_pct],
    ["primer_dry_hours", "Primer kering (jam)", `Minimal ${q.primer_dry_hours} jam`, (v) => v >= q.primer_dry_hours],
  ];
  const mark = (o, ok, rule) => { o.className = ok == null ? "muted" : ok ? "good" : "bad"; o.textContent = ok == null ? rule : `${ok ? "Lolos" : "Belum lolos"}. ${rule}`; };
  const row = ([name, label, rule, ok]) => {
    const o = el("output", { class: "muted" }, rule);
    return el("label", { class: "check" }, label, el("input", { name, type: "number", step: "any", inputmode: "decimal", oninput: (e) => mark(o, e.target.value === "" ? null : ok(Number(e.target.value)), rule) }), o);
  };
  const dftOut = el("output", { class: "muted" }, `Minimal ${q.min_dft_readings} titik`);
  const readings = (f) => new FormData(f).getAll("dft").map(num).filter((v) => v != null);
  const dftOk = (v) => v.length >= q.min_dft_readings && (q.dft_min_um == null || Math.min(...v) >= q.dft_min_um) && (q.dft_max_um == null || Math.max(...v) <= q.dft_max_um);
  const opt = (name, label, items) => el("label", { class: "grow" }, label, el("select", { name }, items.map(([v, t]) => el("option", { value: v }, t))));
  const form = el("form", { class: "sheet", onsubmit: act(async () => {
    const f = new FormData(form), file = f.get("after");
    let after = null;
    if (file?.size) {
      const body = new FormData();
      for (const [k, v] of Object.entries({ unit: f.get("unit"), zone: f.get("zone"), taken: f.get("done"), photo: file })) body.append(k, v);
      after = `inspeksi ${(await api("corrosion/inspections", { method: "POST", body })).id}`;
    }
    const json = { unit: f.get("unit"), zone: Number(f.get("zone")), mo_no: f.get("mo_no"), done: f.get("done"), bubbles: f.get("bubbles") ? f.get("bubbles") === "ada" : null, dft_um: readings(form), after_photo: after };
    for (const [name] of need) json[name] = num(f.get(name));
    const r = await api("corrosion/coatings", { method: "POST", json });
    await state.show();
    toast(r.passed ? "Coating lolos." : `Tersimpan, belum lolos: ${r.findings.join("; ")}.`);
  }) },
    el("div", { class: "row" }, opt("unit", "Unit", units.map((u) => [u.code, u.code])), opt("zone", "Zona", cfg.zones.map((z) => [z.id, z.name])), el("label", { class: "grow" }, "Nomor MO", el("input", { name: "mo_no", required: true, maxlength: 32 })), el("label", { class: "grow" }, "Selesai", el("input", { name: "done", type: "date", value: today(), max: today(), required: true }))),
    el("div", { class: "checks" }, need.map(row),
      el("label", { class: "check" }, "Gelembung di cat", el("select", { name: "bubbles" }, el("option", { value: "" }, "Pilih"), el("option", { value: "tidak" }, "Tidak ada"), el("option", { value: "ada" }, "Ada"))),
      el("div", { class: "check", oninput: () => { const v = readings(form); mark(dftOut, v.length ? dftOk(v) : null, `${v.length} dari minimal ${q.min_dft_readings} titik`); } }, el("span", {}, "DFT (µm)"), el("span"), el("div", { class: "dft" }, Array.from({ length: q.min_dft_readings }, (_, i) => el("input", { name: "dft", type: "number", step: "any", min: 0, inputmode: "decimal", "aria-label": `DFT titik ${i + 1}` }))), dftOut),
      el("label", { class: "check", style: "grid-template-columns:1fr" }, "Foto after", el("input", { name: "after", type: "file", accept: "image/jpeg,image/png" }))),
    el("button", { class: "primary", style: "width:100%" }, "Simpan hasil"));
  return [...title, el("div", { class: "unit" }, form, list)];
}

// Tindakan: alert yang lahir dari score dan coating

async function actions() {
  const rows = await api("alerts");
  const move = (a, status) => act(async () => {
    const note = status === "closed" ? await ask(`Tindakan untuk ${a.subject}`) : "";
    if (note === null) return;
    await api(`alerts/${a.id}`, { method: "POST", json: { status, note } });
    state.show();
  });
  return [
    el("div", { class: "head" }, el("div", {}, el("h2", {}, "Tindakan"), el("p", { class: "muted", style: "margin:0" }, "Usulan MO hanya berasal dari score yang sudah diberikan Foreman.")),
      can("planner", "spv", "sistem") && el("button", { onclick: act(async () => { await api("rules/run", { method: "POST" }); await state.show(); toast("Tindakan sudah dihitung ulang."); }) }, "Hitung ulang")),
    rows.length ? el("div", { class: "sheet" }, el("ul", { class: "log" }, oldest(rows).map((a) => {
      const n = /^score_(\d)$/.exec(a.rule)?.[1];
      return el("li", { style: "flex-wrap:wrap" }, chip(n ? { score: Number(n) } : { score: null }), el("span", { style: "flex:1 1 240px" }, el("b", {}, `${a.subject}. `), a.message, el("br"), el("span", { class: "muted" }, `PIC ${a.pic}. ${age(a.created)}. ${a.status === "ack" ? `Dikerjakan ${a.handled_by}.` : a.source}`)),
        a.rule === "verify" ? el("a", { class: "btn", href: "#verifikasi" }, "Beri score") : el("span", { class: "row" }, a.status === "open" && el("button", { onclick: move(a, "ack") }, "Kerjakan"), el("button", { onclick: move(a, "closed") }, "Tutup")));
    }))) : el("p", { class: "empty" }, "Tidak ada tindakan aktif. Tindakan muncul setelah Foreman memberi score 2 atau lebih."),
  ];
}
