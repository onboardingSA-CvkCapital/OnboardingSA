/*
 * OnboardingSA Z83 filler: writes the applicant's answers onto the official Z83
 * (effective 1 January 2021). Coordinates are in PDF points, measured from the
 * top-left of each A4/Letter page (612 x 792), taken from the official form's
 * own table lines.
 * Works in the browser (window.Z83Fill) and in Node (module.exports) for testing.
 */
(function (root) {
  "use strict";

  var H = 792; // page height in points

  // Characters the standard Helvetica font can draw (WinAnsi). Anything else is
  // swapped for a close match so the PDF never fails to build.
  function clean(s) {
    s = String(s == null ? "" : s);
    var map = { "‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-", "…": "...", " ": " " };
    s = s.replace(/[‘’“”–—… ]/g, function (c) { return map[c]; });
    var out = "";
    for (var i = 0; i < s.length; i++) {
      var c = s.charCodeAt(i);
      out += (c >= 32 && c <= 126) || (c >= 160 && c <= 255) ? s[i] : (c === 10 ? "\n" : "?");
    }
    return out.replace(/\s+\n/g, "\n").trim();
  }

  function fill(PDFLib, pdfBytes, d, sigPng) {
    var StandardFonts = PDFLib.StandardFonts, rgb = PDFLib.rgb;
    var INK = rgb(0.05, 0.12, 0.42); // dark blue, like a pen
    return PDFLib.PDFDocument.load(pdfBytes).then(function (doc) {
      return Promise.all([doc.embedFont(StandardFonts.Helvetica), doc.embedFont(StandardFonts.HelveticaBold)]).then(function (fonts) {
        var font = fonts[0], bold = fonts[1];
        var pages = doc.getPages();
        var sigImg = null;
        var chain = sigPng ? doc.embedPng(sigPng).then(function (img) { sigImg = img; }) : Promise.resolve();
        return chain.then(function () {
          function w(t, size) { return font.widthOfTextAtSize(t, size); }

          // One line, shrunk to fit the width. x0..x1 and baseline at yTop+size from the cell top.
          function line(p, text, x0, x1, yBase, size, minSize) {
            text = clean(text).replace(/\n/g, " ");
            if (!text) return;
            size = size || 9; minSize = minSize || 5.5;
            var max = x1 - x0;
            while (size > minSize && w(text, size) > max) size -= 0.25;
            while (text.length > 1 && w(text, size) > max) text = text.slice(0, -1);
            pages[p].drawText(text, { x: x0, y: H - yBase, size: size, font: font, color: INK });
          }

          // Several lines inside a box, wrapping words; shrinks until it fits.
          function box(p, text, x0, y0, x1, y1, size, minSize) {
            text = clean(text);
            if (!text) return;
            size = size || 9; minSize = minSize || 5.5;
            var lines;
            for (;;) {
              lines = wrap(text, x1 - x0, size);
              var need = lines.length * size * 1.18;
              if (need <= (y1 - y0) || size <= minSize) break;
              size -= 0.25;
            }
            var maxLines = Math.max(1, Math.floor((y1 - y0) / (size * 1.18)));
            lines = lines.slice(0, maxLines);
            lines.forEach(function (ln, i) {
              pages[p].drawText(ln, { x: x0, y: H - (y0 + size + i * size * 1.18), size: size, font: font, color: INK });
            });
          }

          // True if the text wraps into the box at a readable size (6 pt or more).
          function fits(text, x0, y0, x1, y1, minSize) {
            text = clean(text); minSize = minSize || 6;
            return wrap(text, x1 - x0, minSize).length * minSize * 1.18 <= (y1 - y0) + 0.5;
          }
          // Text that may be too long for its cell. The Z83 itself allows extra information on a
          // separate page (special note 6), so long answers go there with a pointer in the cell.
          var extra = [];
          function detail(p, label, text, x0, y0, x1, y1, size) {
            text = clean(text);
            if (!text) return;
            if (fits(text, x0, y0, x1, y1)) { box(p, text, x0, y0, x1, y1, size, 6); return; }
            extra.push({ label: label, text: text });
            box(p, "See additional page, note " + extra.length, x0, y0, x1, y1, 7, 5.5);
          }

          function wrap(text, width, size) {
            var out = [];
            text.split("\n").forEach(function (para) {
              var cur = "";
              para.split(/\s+/).forEach(function (word) {
                if (!word) return;
                var t = cur ? cur + " " + word : word;
                if (w(t, size) <= width) { cur = t; return; }
                if (cur) out.push(cur);
                while (w(word, size) > width && word.length > 1) {
                  var k = word.length;
                  while (k > 1 && w(word.slice(0, k), size) > width) k--;
                  out.push(word.slice(0, k)); word = word.slice(k);
                }
                cur = word;
              });
              out.push(cur);
            });
            return out.filter(function (l, i) { return l || i === 0; });
          }

          // One character per box (ID / passport).
          function boxes(p, text, edges, y0, y1, size) {
            text = clean(text).replace(/\s+/g, "");
            size = size || 9;
            for (var i = 0; i < edges.length - 1 && i < text.length; i++) {
              var ch = text[i], cw = w(ch, size);
              pages[p].drawText(ch, { x: (edges[i] + edges[i + 1] - cw) / 2, y: H - (y0 + (y1 - y0 + size * 0.72) / 2), size: size, font: font, color: INK });
            }
          }

          // Ring a printed word, using its exact position on the official form.
          function ringWord(p, x0, top, x1, bottom) {
            var cx = (x0 + x1) / 2, cy = (top + bottom) / 2;
            pages[p].drawEllipse({ x: cx, y: H - cy, xScale: (x1 - x0) / 2 + 7, yScale: (bottom - top) / 2 + 3.2,
                                   borderColor: INK, borderWidth: 1.1 });
          }
          // Top of the printed "Yes" and "No" in each question row on page 1.
          function ynRow(p, v, top) {
            if (v === "yes") ringWord(p, 487.7, top, 501.5, top + 8.1);
            else if (v === "no") ringWord(p, 543.6, top, 553.8, top + 8.1);
          }

          // ---------- PAGE 1 ----------
          // A. The advertised post
          detail(0, "A. Position applied for", d.post, 241, 147, 400, 171, 9);
          detail(0, "A. Department", d.department, 407, 138, 576, 171, 9);
          box(0, d.reference, 241, 187, 400, 234, 10);
          detail(0, "A. When can you start, or notice period", d.notice, 407, 205, 576, 234, 9);

          // B. Personal information
          line(0, d.surname, 353, 576, 277.5, 9);
          line(0, d.firstnames, 353, 576, 290.5, 9);
          line(0, d.dob, 286, 346, 328.5, 8.5);
          var EDGES = [403, 421, 435, 448, 460, 475, 489, 502, 515, 528, 540, 553, 566, 579];
          if (d.idtype === "passport") boxes(0, d.passport, EDGES, 312, 331, 9);
          else boxes(0, d.idnumber, EDGES, 293, 312, 9.5);

          var RACE = { african: [287.1, 314.7], white: [354.7, 376.5], coloured: [408.7, 443.8], indian: [482.9, 506.5], other: [538.1, 559.4] };
          if (RACE[d.race]) ringWord(0, RACE[d.race][0], 335.2, RACE[d.race][1], 343.3);
          if (d.gender === "female") ringWord(0, 481.3, 350.5, 508.1, 358.5);
          if (d.gender === "male") ringWord(0, 540.0, 350.5, 557.3, 358.5);

          ynRow(0, d.disability, 365.8);
          ynRow(0, d.citizen, 381.1);
          line(0, d.citizen === "no" ? d.nationality : "N/A", 475, 576, 404.5, 8.5);
          if (d.citizen !== "yes") ynRow(0, d.workpermit, 411.7);

          ynRow(0, d.criminal, 424.3);
          detail(0, "B. Criminal offence: details", d.criminal === "yes" ? d.criminal_details : "N/A", 475, 438.6, 576, 453.3, 7.5);
          ynRow(0, d.pending_criminal, 454.9);
          detail(0, "B. Pending criminal case: details", d.pending_criminal === "yes" ? d.pending_criminal_details : "N/A", 475, 469.2, 576, 483.9, 7.5);
          ynRow(0, d.dismissed, 485.5);
          detail(0, "B. Dismissed for misconduct: details", d.dismissed === "yes" ? d.dismissed_details : "N/A", 475, 503.8, 576, 518.6, 7.5);
          ynRow(0, d.pending_disciplinary, 520.0);
          detail(0, "B. Pending disciplinary case: details", d.pending_disciplinary === "yes" ? d.pending_disciplinary_details : "N/A", 475, 534.4, 576, 549.2, 7.5);
          ynRow(0, d.resigned, 550.6);
          detail(0, "B. Resigned pending disciplinary proceedings: details", d.resigned === "yes" ? d.resigned_details : "N/A", 475, 566, 576, 590.5, 7.5);
          ynRow(0, d.discharged, 592.2);
          ynRow(0, d.business, 620.3);
          detail(0, "B. Business with the State: details", d.business === "yes" ? d.business_details : "N/A", 475, 636, 576, 655.5, 7);
          if (d.business === "yes") ynRow(0, d.relinquish, 657.6);
          if (d.business !== "yes") line(0, "N/A", 475, 576, 681, 7.5);

          line(0, d.years_private, 475, 516, 714, 9);
          line(0, d.years_public, 523, 576, 714, 9);
          if (d.registered === "yes") {
            box(0, d.reg_date, 474, 732, 517, 753, 7.5);
            box(0, d.reg_number, 522, 732, 577, 753, 7.5);
          } else {
            line(0, "N/A", 478, 516, 746, 8);
            line(0, "N/A", 526, 576, 746, 8);
          }
          if (d.initials) line(0, d.initials, 543, 578, 767.5, 9);

          // ---------- PAGE 2 ----------
          // C. Contact details
          line(1, d.pref_language, 475, 576, 91, 9);
          var METHOD = { post: [351.8, 369.2], email: [413.7, 437.8], fax: [481.9, 495.8], telephone: [529.5, 569.6] };
          if (METHOD[d.method]) ringWord(1, METHOD[d.method][0], 106.8, METHOD[d.method][1], 114.9);
          detail(1, "C. Contact details", d.contact, 331, 128, 576, 176, 8.5);

          // D. Languages: name row, speak row, write/read row
          var LCOL = [[215, 276], [287, 348], [359, 420], [432, 497], [508, 573]];
          var SCOL = [[210, 282], [282, 353], [353, 426], [426, 502], [502, 579]];
          (d.languages || []).slice(0, 5).forEach(function (L, i) {
            if (!L || !L.name) return;
            line(1, L.name, LCOL[i][0] + 1, LCOL[i][1] - 1, 221.5, 6.5, 4.5);
            line(1, L.speak, SCOL[i][0] + 5, SCOL[i][1] - 3, 236, 9);
            line(1, L.write, SCOL[i][0] + 5, SCOL[i][1] - 3, 255, 9);
          });

          // E. Qualifications
          [306, 325, 344, 363].forEach(function (y, i) {
            var q = (d.qualifications || [])[i]; if (!q) return;
            line(1, q.school, 83, 265, y + 13, 8.5);
            line(1, q.qualification, 272, 445, y + 13, 8.5);
            line(1, q.year, 452, 576, y + 13, 8.5);
          });
          line(1, d.current_study || "N/A", 252, 576, 393, 8);

          // F. Work experience
          [451, 470, 488].forEach(function (y, i) {
            var e = (d.experience || [])[i]; if (!e) return;
            box(1, e.employer, 83, y + 2, 216, y + 18.5, 8, 6);
            box(1, e.post, 223, y + 2, 306, y + 18.5, 8, 6);
            line(1, e.from_mm, 313, 337, y + 13, 8.5);
            line(1, e.from_yy, 344, 368, y + 13, 8.5);
            line(1, e.to_mm, 375, 396, y + 13, 8.5);
            line(1, e.to_yy, 403, 436, y + 13, 8.5);
            box(1, e.reason, 443, y + 2, 576, y + 18.5, 8, 6);
          });
          if (d.reappointment === "yes") ringWord(1, 444.7, 513.1, 458.9, 521.1);
          if (d.reappointment === "no") ringWord(1, 483.0, 513.1, 493.7, 521.1);
          detail(1, "F. Condition preventing re-appointment: details", d.reappointment === "yes" ? d.reappointment_details : "N/A", 375, 527.5, 576, 544.5, 7.5);

          // G. References
          [590, 607, 625].forEach(function (y, i) {
            var r = (d.references || [])[i]; if (!r) return;
            line(1, r.name, 83, 226, y + 12.5, 8.5);
            line(1, r.relationship, 233, 376, y + 12.5, 8.5);
            line(1, r.tel, 383, 576, y + 12.5, 8.5);
          });

          // Declaration
          if (sigImg) {
            var maxW = 150, maxH = 30, sc = Math.min(maxW / sigImg.width, maxH / sigImg.height);
            pages[1].drawImage(sigImg, { x: 135, y: H - 722, width: sigImg.width * sc, height: sigImg.height * sc });
          }
          line(1, d.sign_date, 335, 576, 711, 10);
          if (d.initials) line(1, d.initials, 543, 578, 767.5, 9);

          // Additional page for answers that did not fit (allowed by special note 6 on the form).
          if (extra.length) {
            var pg = doc.addPage([612, 792]), y = 72, L = 72, R = 540;
            function put(t, size, f, x) { pg.drawText(t, { x: x || L, y: H - y, size: size, font: f || font, color: rgb(0, 0, 0) }); }
            put("Z83 (81/971431): additional information", 14, bold); y += 22;
            var who = [clean(d.surname) + ", " + clean(d.firstnames),
                       d.idtype === "passport" ? "Passport number: " + clean(d.passport) : "ID number: " + clean(d.idnumber),
                       "Post: " + clean(d.post).replace(/\n/g, " "), "Reference number: " + clean(d.reference)];
            who.forEach(function (s) { wrap(s, R - L, 10).forEach(function (ln) { put(ln, 10); y += 14; }); });
            y += 12;
            extra.forEach(function (x, i) {
              wrap("Note " + (i + 1) + ". " + x.label, R - L, 10.5).forEach(function (ln) { put(ln, 10.5, bold); y += 15; });
              wrap(x.text, R - L, 10.5).forEach(function (ln) { put(ln, 10.5, font); y += 14.5; });
              y += 12;
            });
            pg.drawText("Initial: " + clean(d.initials || ""), { x: 470, y: H - 770, size: 10, font: font, color: rgb(0, 0, 0) });
          }

          return doc.save();
        });
      });
    });
  }

  var api = { fill: fill, clean: clean };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.Z83Fill = api;
})(typeof window !== "undefined" ? window : this);
