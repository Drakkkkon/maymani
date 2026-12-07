import * as pdfjs from "pdfjs-dist/legacy/build/pdf.min.mjs";
import mammoth from "mammoth/mammoth.browser.js";
import DOMPurify from "dompurify";
import { unzipSync, strFromU8 } from "fflate";

var BASE = (document.currentScript && document.currentScript.src || location.href).replace(/[^/]*$/, "");
function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
function fsize(n) { if (n < 1024) return n + " Б"; var u = ["КБ", "МБ", "ГБ"], i = -1; do { n /= 1024; i++; } while (n >= 1024 && i < 2); return (n < 10 ? n.toFixed(1) : Math.round(n)).toString().replace(".", ",") + " " + u[i]; }

/* ---- PDF: страницы рисуются по мере прокрутки, файл подгружается кусками ---- */
async function pdf(el, src) {
  pdfjs.GlobalWorkerOptions.workerSrc = BASE + "pdf.worker.mjs";
  var opt = { isEvalSupported: false, enableXfa: false, stopAtErrors: false };
  if (typeof src === "string") { opt.url = src; opt.disableAutoFetch = true; opt.rangeChunkSize = 262144; } else opt.data = src;
  var task = pdfjs.getDocument(opt), doc = await task.promise;
  var first = await doc.getPage(1), v1 = first.getViewport({ scale: 1 }), ratio = v1.height / v1.width;
  el.innerHTML = '<div class="pdfw"></div>'; var wrap = el.firstChild, zoom = 1, pages = [], alive = true;
  el.style.alignItems = "flex-start"; el.style.justifyContent = "flex-start";
  var io = new IntersectionObserver(function (es) { es.forEach(function (e) { if (e.isIntersecting) draw(e.target.__p); }); }, { root: el, rootMargin: "700px 0px" });
  function draw(p) {
    if (!alive || p.busy || p.done === zoom) return; p.busy = true;
    doc.getPage(p.n).then(function (pg) {
      var w = wrap.clientWidth, dpr = Math.min(window.devicePixelRatio || 1, 2), vp0 = pg.getViewport({ scale: 1 }), vp = pg.getViewport({ scale: (w / vp0.width) * dpr });
      var cv = document.createElement("canvas"); cv.width = Math.floor(vp.width); cv.height = Math.floor(vp.height); cv.style.width = "100%"; cv.style.display = "block";
      p.box.style.aspectRatio = vp0.width + " / " + vp0.height;
      return pg.render({ canvasContext: cv.getContext("2d"), viewport: vp }).promise.then(function () { if (!alive) return; p.box.innerHTML = ""; p.box.appendChild(cv); p.done = zoom; });
    }).catch(function () {}).then(function () { p.busy = false; if (p.done !== zoom && alive) setTimeout(function () { draw(p); }, 400); });
  }
  for (var i = 1; i <= doc.numPages; i++) { var b = document.createElement("div"); b.className = "pdfp"; b.style.aspectRatio = "1 / " + ratio; b.innerHTML = '<span>' + i + "</span>"; wrap.appendChild(b); var p = { n: i, box: b }; b.__p = p; pages.push(p); io.observe(b); }
  function setZoom(z) { zoom = Math.max(1, Math.min(4, z)); wrap.style.width = zoom * 100 + "%"; pages.forEach(function (p) { p.done = 0; }); el.querySelectorAll(".pdfp").forEach(function (b) { if (b.firstChild && b.firstChild.tagName === "CANVAS") { var r = b.getBoundingClientRect(), er = el.getBoundingClientRect(); if (r.bottom > er.top - 700 && r.top < er.bottom + 700) draw(b.__p); } }); }
  return { pages: doc.numPages, zoom: function (d) { setZoom(zoom + d); }, destroy: function () { alive = false; io.disconnect(); try { task.destroy(); } catch (e) {} } };
}

/* ---- DOCX ---- */
async function docx(el, buf) {
  var r = await mammoth.convertToHtml({ arrayBuffer: buf });
  var clean = DOMPurify.sanitize(r.value, { USE_PROFILES: { html: true }, FORBID_TAGS: ["style", "form", "input", "button", "iframe"], FORBID_ATTR: ["style"] });
  el.style.alignItems = "flex-start"; el.style.justifyContent = "flex-start";
  el.innerHTML = '<div class="docx">' + (clean || "<p>Документ пуст</p>") + "</div>";
}

/* ---- таблицы: XLSX, CSV ---- */
function table(rows, maxR, maxC) {
  var n = Math.min(rows.length, maxR), w = 0, i, j; for (i = 0; i < n; i++) w = Math.max(w, rows[i].length); w = Math.min(w, maxC);
  var h = '<table class="sheet"><tbody>';
  for (i = 0; i < n; i++) { h += "<tr><th>" + (i + 1) + "</th>"; for (j = 0; j < w; j++) h += "<td>" + esc(rows[i][j] == null ? "" : rows[i][j]) + "</td>"; h += "</tr>"; }
  h += "</tbody></table>";
  if (rows.length > n || w >= maxC) h += '<p class="note">Показаны первые ' + n + " строк и " + w + " столбцов. Остальное — в скачанном файле.</p>";
  return h;
}
function colIdx(ref) { var m = /^([A-Z]+)/.exec(ref || ""), n = 0; if (!m) return 0; for (var i = 0; i < m[1].length; i++) n = n * 26 + m[1].charCodeAt(i) - 64; return n - 1; }
function xml(u8) { return new DOMParser().parseFromString(strFromU8(u8), "application/xml"); }
async function xlsx(el, buf) {
  var files = unzipSync(new Uint8Array(buf), { filter: function (f) { return f.originalSize < 60e6 && /^xl\/(workbook\.xml|_rels\/workbook\.xml\.rels|sharedStrings\.xml|worksheets\/[^/]+\.xml)$/.test(f.name); } });
  var wb = xml(files["xl/workbook.xml"]), rels = xml(files["xl/_rels/workbook.xml.rels"]), shared = [];
  if (files["xl/sharedStrings.xml"]) Array.prototype.forEach.call(xml(files["xl/sharedStrings.xml"]).getElementsByTagName("si"), function (si) { shared.push(Array.prototype.map.call(si.getElementsByTagName("t"), function (t) { return t.textContent; }).join("")); });
  var target = {}; Array.prototype.forEach.call(rels.getElementsByTagName("Relationship"), function (r) { target[r.getAttribute("Id")] = r.getAttribute("Target"); });
  var sheets = Array.prototype.map.call(wb.getElementsByTagName("sheet"), function (s) { var id = s.getAttribute("r:id") || s.getAttributeNS("http://schemas.openxmlformats.org/officeDocument/2006/relationships", "id"), t = (target[id] || "").replace(/^\/?(xl\/)?/, "xl/"); return { name: s.getAttribute("name"), path: t }; }).filter(function (s) { return files[s.path]; });
  if (!sheets.length) throw new Error("В книге нет листов");
  function load(s) {
    var rows = [];
    Array.prototype.forEach.call(xml(files[s.path]).getElementsByTagName("row"), function (r, ri) {
      var ro = parseInt(r.getAttribute("r"), 10); var idx = ro ? ro - 1 : ri; if (idx > 2000) return; var row = rows[idx] = [];
      Array.prototype.forEach.call(r.getElementsByTagName("c"), function (c) {
        var t = c.getAttribute("t"), v = c.getElementsByTagName("v")[0], val = v ? v.textContent : "";
        if (t === "s") val = shared[+val] || ""; else if (t === "inlineStr") val = c.textContent; else if (t === "b") val = val === "1" ? "ИСТИНА" : "ЛОЖЬ";
        var ci = colIdx(c.getAttribute("r")); if (ci < 100) row[ci] = val;
      });
    });
    for (var i = 0; i < rows.length; i++) if (!rows[i]) rows[i] = [];
    return rows;
  }
  el.style.alignItems = "flex-start"; el.style.justifyContent = "flex-start";
  el.innerHTML = '<div class="sheetw"><div class="stabs"></div><div class="sbody"></div></div>';
  var tabs = el.querySelector(".stabs"), body = el.querySelector(".sbody");
  function show(i) { tabs.innerHTML = sheets.map(function (s, k) { return '<button data-sh="' + k + '"' + (k === i ? ' class="on"' : "") + ">" + esc(s.name) + "</button>"; }).join(""); body.innerHTML = table(load(sheets[i]), 1000, 40); }
  tabs.addEventListener("click", function (e) { var k = e.target.getAttribute && e.target.getAttribute("data-sh"); if (k != null) show(+k); });
  show(0);
}
function csv(el, text, sep) {
  var rows = [], row = [], cur = "", q = false, i, c;
  sep = sep || (text.slice(0, 2000).split("\t").length > text.slice(0, 2000).split(";").length && text.slice(0, 2000).indexOf("\t") >= 0 ? "\t" : (text.slice(0, 2000).split(";").length > text.slice(0, 2000).split(",").length ? ";" : ","));
  for (i = 0; i < text.length && rows.length < 3000; i++) {
    c = text[i];
    if (q) { if (c === '"') { if (text[i + 1] === '"') { cur += '"'; i++; } else q = false; } else cur += c; }
    else if (c === '"') q = true; else if (c === sep) { row.push(cur); cur = ""; } else if (c === "\n") { row.push(cur.replace(/\r$/, "")); rows.push(row); row = []; cur = ""; } else cur += c;
  }
  if (cur || row.length) { row.push(cur); rows.push(row); }
  el.style.alignItems = "flex-start"; el.style.justifyContent = "flex-start";
  el.innerHTML = '<div class="sheetw"><div class="sbody">' + table(rows, 1000, 40) + "</div></div>";
}

/* ---- ZIP: только список, без распаковки ---- */
function zip(el, buf) {
  var list = [];
  unzipSync(new Uint8Array(buf), { filter: function (f) { list.push(f); return false; } });
  el.style.alignItems = "flex-start"; el.style.justifyContent = "flex-start";
  el.innerHTML = '<div class="zipl"><p class="note">Файлов в архиве: ' + list.length + ". Содержимое не распаковывается — скачайте архив и откройте в нужном приложении.</p>" +
    list.slice(0, 1500).map(function (f) { var d = /\/$/.test(f.name); return "<div><span>" + esc(f.name) + "</span><small>" + (d ? "папка" : fsize(f.originalSize)) + "</small></div>"; }).join("") + (list.length > 1500 ? '<p class="note">… и ещё ' + (list.length - 1500) + "</p>" : "") + "</div>";
}

window.Viewers = { pdf: pdf, docx: docx, xlsx: xlsx, csv: csv, zip: zip };
