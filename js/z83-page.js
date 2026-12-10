/* OnboardingSA Z83 filler page. Everything runs in the browser; nothing is sent anywhere. */
(function () {
  "use strict";
  var KEY = "osa_z83_v1";
  var form = document.getElementById("z83");
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };

  /* ---------- Build repeated rows ---------- */
  function rows(id, n, cols) {
    var host = document.getElementById(id);
    for (var i = 0; i < n; i++) {
      var html = '<div class="rowset"><span class="rn">' + (i + 1) + "</span>";
      cols.forEach(function (c) {
        var nm = id + "_" + i + "_" + c.k;
        if (c.opts) {
          html += '<label class="' + (c.cls || "") + '">' + c.l + '<select name="' + nm + '"><option value=""></option>' +
            c.opts.map(function (o) { return "<option>" + o + "</option>"; }).join("") + "</select></label>";
        } else {
          html += '<label class="' + (c.cls || "") + '">' + c.l + '<input name="' + nm + '"' +
            (c.ph ? ' placeholder="' + c.ph + '"' : "") + (c.max ? ' maxlength="' + c.max + '"' : "") +
            (c.num ? ' inputmode="numeric"' : "") + "></label>";
        }
      });
      host.insertAdjacentHTML("beforeend", html + "</div>");
    }
    var what = { langs: "language", quals: "qualification", jobs: "job", refs: "reference" }[id];
    host.insertAdjacentHTML("afterend", '<button type="button" class="link add" data-for="' + id + '">Add another ' + what + "</button>");
  }
  // Show only the rows in use, plus one empty row.
  function showRows() {
    ["langs", "quals", "jobs", "refs"].forEach(function (id) {
      var sets = $$("#" + id + " .rowset"), lastUsed = -1;
      sets.forEach(function (s, i) { if ($$("input,select", s).some(function (e) { return e.value; })) lastUsed = i; });
      sets.forEach(function (s, i) { if (!s.dataset.open) s.hidden = i > Math.max(0, lastUsed); });
      var btn = $('.add[data-for="' + id + '"]');
      btn.hidden = sets.every(function (s) { return !s.hidden; });
    });
  }
  document.addEventListener("click", function (e) {
    var b = e.target.closest && e.target.closest(".add"); if (!b) return;
    var next = $$("#" + b.getAttribute("data-for") + " .rowset").filter(function (s) { return s.hidden; })[0];
    if (next) { next.hidden = false; next.dataset.open = "1"; var f = $("input,select", next); if (f) f.focus(); }
    showRows();
  });
  var GFP = ["Good", "Fair", "Poor"];
  rows("langs", 5, [{ k: "name", l: "Language", ph: "e.g. isiZulu" }, { k: "speak", l: "Speak", opts: GFP, cls: "s" }, { k: "write", l: "Read and write", opts: GFP, cls: "s" }]);
  rows("quals", 4, [{ k: "school", l: "School, college or university" }, { k: "qualification", l: "Qualification" }, { k: "year", l: "Year", max: 4, num: 1, cls: "s" }]);
  rows("jobs", 3, [{ k: "employer", l: "Employer" }, { k: "post", l: "Post held" }, { k: "from", l: "From (MM/YY)", ph: "MM/YY", max: 5, cls: "s" },
                   { k: "to", l: "To (empty if current)", ph: "MM/YY", max: 5, cls: "s" }, { k: "reason", l: "Reason for leaving" }]);
  rows("refs", 3, [{ k: "name", l: "Name" }, { k: "relationship", l: "Relationship to you" }, { k: "tel", l: "Tel. no. (office hours)", cls: "s" }]);

  /* ---------- Yes / No questions ---------- */
  $$(".yn").forEach(function (box) {
    var q = box.getAttribute("data-q"), det = box.getAttribute("data-details");
    box.insertAdjacentHTML("beforeend",
      '<span class="opts"><label><input type="radio" name="' + q + '" value="yes"> Yes</label>' +
      '<label><input type="radio" name="' + q + '" value="no"> No</label></span>' +
      (det ? '<label class="det" hidden>' + det + '<textarea name="' + q + '_details" rows="2"></textarea></label>' : ""));
  });

  /* ---------- Show and hide dependent fields ---------- */
  function val(n) { var e = form.elements[n]; return e ? (e.value || "") : ""; }
  function sync() {
    $$(".yn").forEach(function (box) {
      var d = $(".det", box); if (d) d.hidden = val(box.getAttribute("data-q")) !== "yes";
    });
    var pass = val("idtype") === "passport";
    $(".if-id").hidden = pass; $(".if-passport").hidden = !pass;
    $(".if-citizen-no").hidden = val("citizen") !== "no";
    $(".if-business").hidden = val("business") !== "yes";
    $(".if-registered").hidden = val("registered") !== "yes";
  }

  /* ---------- SA ID number check (Luhn) ---------- */
  function checkId(id) {
    if (!/^\d{13}$/.test(id)) return null;
    var sum = 0;
    for (var i = 0; i < 13; i++) {
      var n = +id[12 - i];
      if (i % 2) { n *= 2; if (n > 9) n -= 9; }
      sum += n;
    }
    if (sum % 10) return null;
    var mm = +id.slice(2, 4), dd = +id.slice(4, 6);
    if (mm < 1 || mm > 12 || dd < 1 || dd > 31) return null;
    return { dob: id.slice(4, 6) + "/" + id.slice(2, 4) + "/" + id.slice(0, 2), gender: +id[6] >= 5 ? "male" : "female", citizen: id[10] === "0" };
  }
  function onId() {
    var el = form.elements.idnumber, msg = $("#id-msg"), v = el.value.replace(/\D/g, "");
    if (el.value !== v) el.value = v;
    if (!v) { msg.textContent = ""; msg.className = ""; return; }
    if (v.length < 13) { msg.textContent = (13 - v.length) + " digits to go"; msg.className = ""; return; }
    var r = checkId(v);
    if (!r) { msg.textContent = "This is not a valid SA ID number. Check it against your ID."; msg.className = "bad"; return; }
    msg.textContent = "Valid ID number."; msg.className = "ok";
    if (!form.elements.dob.value) form.elements.dob.value = r.dob;
    if (!val("gender")) setRadio("gender", r.gender);
    if (!val("citizen")) setRadio("citizen", r.citizen ? "yes" : "no");
    sync();
  }
  function setRadio(n, v) { $$('input[name="' + n + '"]').forEach(function (r) { r.checked = r.value === v; }); }

  /* ---------- Signature pad ---------- */
  var cv = $("#sig"), cx = cv.getContext("2d"), drawing = false, signed = false, last = null;
  cx.lineWidth = 5; cx.lineCap = "round"; cx.lineJoin = "round"; cx.strokeStyle = "#0d1f6b";
  function pt(e) {
    var r = cv.getBoundingClientRect(), t = e.touches ? e.touches[0] : e;
    return { x: (t.clientX - r.left) * cv.width / r.width, y: (t.clientY - r.top) * cv.height / r.height };
  }
  function start(e) { e.preventDefault(); drawing = true; last = pt(e); }
  function move(e) {
    if (!drawing) return; e.preventDefault();
    var p = pt(e); cx.beginPath(); cx.moveTo(last.x, last.y); cx.lineTo(p.x, p.y); cx.stroke(); last = p; signed = true;
  }
  function end() { if (drawing) { drawing = false; save(); } }
  cv.addEventListener("mousedown", start); cv.addEventListener("mousemove", move); window.addEventListener("mouseup", end);
  cv.addEventListener("touchstart", start, { passive: false }); cv.addEventListener("touchmove", move, { passive: false }); cv.addEventListener("touchend", end);
  $("#sig-clear").addEventListener("click", function () { cx.clearRect(0, 0, cv.width, cv.height); signed = false; save(); });
  function sigPng() {
    if (!signed) return null;
    // Crop to the ink so the signature fills the space on the form.
    var px = cx.getImageData(0, 0, cv.width, cv.height).data, x0 = cv.width, y0 = cv.height, x1 = -1, y1 = -1;
    for (var y = 0; y < cv.height; y++) for (var x = 0; x < cv.width; x++) {
      if (px[(y * cv.width + x) * 4 + 3] > 20) { if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; }
    }
    if (x1 < 0) return null;
    var pad = 6; x0 = Math.max(0, x0 - pad); y0 = Math.max(0, y0 - pad);
    x1 = Math.min(cv.width - 1, x1 + pad); y1 = Math.min(cv.height - 1, y1 + pad);
    var c2 = document.createElement("canvas"); c2.width = x1 - x0 + 1; c2.height = y1 - y0 + 1;
    c2.getContext("2d").drawImage(cv, x0, y0, c2.width, c2.height, 0, 0, c2.width, c2.height);
    var b64 = c2.toDataURL("image/png").split(",")[1], bin = atob(b64), u = new Uint8Array(bin.length);
    for (var i = 0; i < bin.length; i++) u[i] = bin.charCodeAt(i);
    return u;
  }

  /* ---------- Save and restore on this device ---------- */
  function save() {
    var o = {};
    $$("input,select,textarea", form).forEach(function (e) {
      if (!e.name) return;
      if (e.type === "radio") { if (e.checked) o[e.name] = e.value; }
      else if (e.type === "checkbox") o[e.name] = e.checked;
      else o[e.name] = e.value;
    });
    if (signed) o._sig = cv.toDataURL("image/png");
    try { localStorage.setItem(KEY, JSON.stringify(o)); } catch (err) { }
  }
  function restore() {
    var o; try { o = JSON.parse(localStorage.getItem(KEY) || "null"); } catch (err) { o = null; }
    if (!o) return false;
    Object.keys(o).forEach(function (k) {
      if (k === "_sig") return;
      var els = $$('[name="' + k + '"]', form);
      els.forEach(function (e) {
        if (e.type === "radio") e.checked = e.value === o[k];
        else if (e.type === "checkbox") e.checked = !!o[k];
        else e.value = o[k];
      });
    });
    if (o._sig) { var im = new Image(); im.onload = function () { cx.drawImage(im, 0, 0); signed = true; }; im.src = o._sig; }
    return true;
  }
  form.addEventListener("input", function (e) { if (e.target.name === "idnumber") onId(); sync(); save(); });
  form.addEventListener("change", function () { sync(); save(); });
  $("#clear").addEventListener("click", function () {
    if (!window.confirm || window.confirm("Clear all your answers from this device?")) {
      try { localStorage.removeItem(KEY); } catch (err) { }
      form.reset(); $$(".rowset").forEach(function (s) { delete s.dataset.open; }); showRows(); cx.clearRect(0, 0, cv.width, cv.height); signed = false; sync(); onId();
    }
  });

  /* ---------- Today's date ---------- */
  function today() {
    var d = new Date(), p = function (n) { return (n < 10 ? "0" : "") + n; };
    return p(d.getDate()) + "/" + p(d.getMonth() + 1) + "/" + d.getFullYear();
  }

  /* ---------- Prefill from a job page link ---------- */
  var had = restore();
  var qs = new URLSearchParams(location.search), qp = qs.get("post"), qd = qs.get("dept"), qr = qs.get("ref");
  if ((qp || qd) && (qp || "") !== form.elements.post.value) {
    // A new post: replace section A, keep everything else.
    form.elements.post.value = qp || ""; form.elements.department.value = qd || "";
    form.elements.reference.value = qr || "";
    var n = $("#z-prefill");
    n.innerHTML = "We filled in the post and department from the advert. <b>Add the reference number exactly as the advert shows it.</b>" +
      (had ? " Your other answers were kept from last time." : "");
    n.hidden = false;
  }
  if (!form.elements.sign_date.value || qp) form.elements.sign_date.value = today();
  sync(); showRows(); if (form.elements.idnumber.value) onId(); save();

  /* ---------- Collect data for the PDF ---------- */
  function collect() {
    var d = {};
    ["post", "department", "reference", "notice", "surname", "firstnames", "dob", "idtype", "idnumber", "passport", "race", "gender",
     "disability", "citizen", "nationality", "workpermit", "criminal", "pending_criminal", "dismissed", "pending_disciplinary",
     "resigned", "discharged", "business", "relinquish", "years_private", "years_public", "registered", "reg_date", "reg_number",
     "pref_language", "method", "current_study", "reappointment", "initials", "sign_date"].forEach(function (k) { d[k] = val(k).trim(); });
    ["criminal", "pending_criminal", "dismissed", "pending_disciplinary", "resigned", "business", "reappointment"].forEach(function (k) {
      d[k === "business" ? "business_details" : k + "_details"] = d[k] === "yes" ? val(k + "_details").trim() : "";
    });
    if (d.idtype === "passport") d.idnumber = ""; else d.passport = "";
    if (d.citizen === "yes") { d.nationality = ""; d.workpermit = ""; }
    if (d.business !== "yes") d.relinquish = "";
    if (d.registered !== "yes") { d.reg_date = ""; d.reg_number = ""; }
    d.contact = [val("email"), val("phone"), val("address")].map(function (s) { return s.trim(); }).filter(Boolean).join("\n");
    function grab(id, n, keys) {
      var out = [];
      for (var i = 0; i < n; i++) {
        var r = {}, any = false;
        keys.forEach(function (k) { r[k] = val(id + "_" + i + "_" + k).trim(); if (r[k]) any = true; });
        if (any) out.push(r);
      }
      return out;
    }
    d.languages = grab("langs", 5, ["name", "speak", "write"]);
    d.qualifications = grab("quals", 4, ["school", "qualification", "year"]);
    d.references = grab("refs", 3, ["name", "relationship", "tel"]);
    d.experience = grab("jobs", 3, ["employer", "post", "from", "to", "reason"]).map(function (j) {
      var f = j.from.split(/[\/\-. ]/), t = j.to.split(/[\/\-. ]/);
      return { employer: j.employer, post: j.post, reason: j.reason, from_mm: f[0] || "", from_yy: (f[1] || "").slice(-2),
               to_mm: j.to ? t[0] || "" : "", to_yy: j.to ? (t[1] || "").slice(-2) : "" };
    });
    return d;
  }

  /* ---------- What is still missing ---------- */
  function missing(d) {
    var m = [];
    if (!d.post) m.push("the position (A)"); if (!d.department) m.push("the department (A)");
    if (!d.reference) m.push("the reference number (A)"); if (!d.notice) m.push("when you can start (A)");
    if (!d.surname || !d.firstnames) m.push("your names (B)");
    if (d.idtype !== "passport" && !checkId(d.idnumber)) m.push("a valid ID number (B)");
    if (d.idtype === "passport" && !d.passport) m.push("your passport number (B)");
    if (!d.dob) m.push("date of birth (B)"); if (!d.race) m.push("race (B)"); if (!d.gender) m.push("gender (B)");
    var NAMES = { disability: "disability", citizen: "citizenship", criminal: "criminal offence", pending_criminal: "pending criminal case",
      dismissed: "dismissal", pending_disciplinary: "pending disciplinary case", resigned: "resignation", discharged: "discharge",
      business: "business with the State", registered: "registration" };
    Object.keys(NAMES).forEach(function (k) { if (!d[k]) m.push("the " + NAMES[k] + " question (B)"); });
    if (d.citizen === "no" && !d.nationality) m.push("your nationality (B)");
    if (d.citizen === "no" && !d.workpermit) m.push("the work permit question (B)");
    if (d.business === "yes" && !d.relinquish) m.push("the business interests question (B)");
    if (!d.years_private || !d.years_public) m.push("years of experience, private and public; write 0 if none (B)");
    if (d.registered === "yes" && (!d.reg_date || !d.reg_number)) m.push("registration date and number (B)");
    if (!d.method || !d.contact) m.push("contact details (C)");
    if (!d.languages.length) m.push("at least one language (D)");
    if (!d.qualifications.length) m.push("at least one qualification (E)");
    if (!d.reappointment) m.push("the re-appointment question (F)");
    if (!d.references.length) m.push("at least one reference (G)");
    if (!d.initials) m.push("your initials");
    if (!form.elements.declare.checked) m.push("the declaration tick box");
    return m.filter(function (x, i) { return m.indexOf(x) === i; });
  }

  /* ---------- Build the PDF ---------- */
  var blank = null;
  function getBlank() {
    if (blank) return Promise.resolve(blank);
    return fetch("forms/z83-official.pdf").then(function (r) { if (!r.ok) throw new Error("form"); return r.arrayBuffer(); })
      .then(function (b) { blank = b; return b; });
  }
  function build() {
    var d = collect();
    return getBlank().then(function (b) { return Z83Fill.fill(PDFLib, b, d, sigPng()); });
  }
  function fileName() {
    var s = (val("surname") + " " + (val("reference") || val("post"))).trim().replace(/[^A-Za-z0-9]+/g, "-").replace(/^-|-$/g, "");
    return "Z83-" + (s || "application").slice(0, 60) + ".pdf";
  }
  function busy(btn, on, txt) { btn.disabled = on; if (txt) btn.textContent = txt; }

  var warn = $("#z-missing");
  function go(download) {
    var d = collect(), m = missing(d);
    if (download && m.length) {
      warn.innerHTML = "<b>Still missing:</b> " + m.join(", ") + ". Every section of the Z83 is compulsory, so departments can reject a form with gaps." +
        ' <button type="button" class="link" id="dl-anyway">Download anyway</button>';
      warn.hidden = false;
      $("#dl-anyway").addEventListener("click", function () { warn.hidden = true; run(true); });
      warn.scrollIntoView({ behavior: "smooth", block: "center" });
      return;
    }
    warn.hidden = true; run(download);
  }
  function run(download) {
    var btn = download ? $("#dl") : $("#pv"), label = btn.textContent;
    busy(btn, true, "Preparing...");
    var win = download ? null : window.open("", "_blank");
    build().then(function (bytes) {
      var url = URL.createObjectURL(new Blob([bytes], { type: "application/pdf" }));
      if (download) {
        var a = document.createElement("a"); a.href = url; a.download = fileName();
        document.body.appendChild(a); a.click(); a.remove();
      } else if (win) { win.location.href = url; }
      else { location.href = url; }
      setTimeout(function () { URL.revokeObjectURL(url); }, 60000);
    }).catch(function () {
      if (win) win.close();
      alertBox("Sorry, the PDF could not be made. Check your connection and try again.");
    }).then(function () { busy(btn, false, label); });
  }
  function alertBox(t) { warn.textContent = t; warn.hidden = false; }
  $("#dl").addEventListener("click", function () { go(true); });
  $("#pv").addEventListener("click", function () { go(false); });
})();
