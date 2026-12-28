// The downloadable PNG contains the same artwork, credits and disclosures as the preview.
const paper = "#fff7df", forest = "#134638", clay = "#a74325", honey = "#efb25e";
const handwriting = '"Kaiti SC", KaiTi, STKaiti, "Noto Serif CJK SC", "Microsoft YaHei", serif';
const pen = 'Georgia, "Palatino Linotype", "Times New Roman", ' + handwriting;
const sans = '"Microsoft YaHei", "PingFang SC", Arial, sans-serif';
const W = 1800;
const pending = new WeakMap();

function circle(c, x, y, r, color) {
  c.beginPath();
  c.arc(x, y, r, 0, Math.PI * 2);
  c.fillStyle = color;
  c.fill();
}

function text(c, value, x, y, font, color, max, align = "left") {
  c.font = font;
  c.fillStyle = color;
  c.textAlign = align;
  c.fillText(value, x, y, max);
}

// Keep a common size on all three ruled lines, even with device font fallback.
function fit(c, lines, size, max, family, weight = "") {
  c.font = weight + size + "px " + family;
  const width = Math.max(...lines.map(line => c.measureText(line).width));
  const px = Math.min(size, Math.floor(size * max / Math.max(width, 1)));
  return weight + Math.max(1, px) + "px " + family;
}

function paw(c, x, y, scale, color) {
  c.save();
  c.translate(x, y);
  c.scale(scale, scale);
  c.rotate(-0.22);
  c.fillStyle = color;
  for (const [u, v, angle] of [[-39, -9, -.52], [-14, -31, -.17], [14, -31, .17], [39, -9, .52]]) {
    c.beginPath();
    c.ellipse(u, v, 10, 15, angle, 0, 2 * Math.PI);
    c.fill();
  }
  c.beginPath();
  c.moveTo(0, 29);
  c.bezierCurveTo(-21, 29, -48, 47, -27, 10);
  c.bezierCurveTo(-10, -18, 10, -18, 27, 10);
  c.bezierCurveTo(48, 47, 21, 29, 0, 29);
  c.fill();
  c.restore();
}

function portrait(c, img, name) {
  c.save();
  c.translate(1398, 353);
  c.rotate(.073);
  c.shadowBlur = 25;
  c.shadowColor = "rgba(83,55,28,.17)";
  c.shadowOffsetY = 13;
  c.fillStyle = "#fffdf6";
  c.fillRect(-254, -267, 508, 534);
  c.shadowBlur = c.shadowOffsetY = 0;
  for (let i = -6; i <= 6; ++i) {
    for (const sign of [-1, 1]) {
      circle(c, sign * 254, i * 40, 11, paper);
      circle(c, i * 38, sign * 267, 11, paper);
    }
  }
  const side = Math.min(img.naturalWidth, img.naturalHeight);
  c.imageSmoothingQuality = "high";
  c.drawImage(img, (img.naturalWidth - side) / 2, (img.naturalHeight - side) / 2, side, side,
    -204, -222, 408, 408);
  text(c, name, 0, 238, "italic bold 48px Georgia,serif", forest, 408, "center");
  c.restore();
}

function postmark(c, species, issue) {
  c.save();
  c.translate(1065, 281);
  c.rotate(-.19);
  c.strokeStyle = clay;
  c.lineWidth = 6;
  for (const r of [117, 131]) {
    c.beginPath();
    c.arc(0, 0, r, 0, Math.PI * 2);
    c.stroke();
  }
  for (let i = -1; i <= 1; i++) {
    const y = 39 * i;
    c.beginPath();
    c.moveTo(-382, y);
    c.bezierCurveTo(-320, y - 52, -230, y + 52, -157, y);
    c.stroke();
  }
  paw(c, 0, -19, 1.25, clay);
  text(c, species.toUpperCase() + " · " + String(issue).padStart(2, "0"), 0, 68,
    "bold 33px Georgia,serif", clay, 162, "center");
  c.restore();
}

// Wrap the original attribution and both URLs without truncation or added hyphens.
function creditRows(c, values) {
  c.font = "30px " + sans;
  const rows = [];
  for (const value of values) {
    let row = "";
    for (const char of value) {
      if (c.measureText(row + char).width > W - 240) {
        rows.push(row);
        row = "";
      }
      row += char;
    }
    rows.push(row);
  }
  return rows;
}

// A simulated, reviewed category. No payment amount, order number or room ID.
function careBand(c, stamp, en, name) {
  const label = stamp === "both" ? (en ? "Food & daily care" : "口粮与日常护理") :
    stamp === "food" ? (en ? "Food" : "补充口粮") : (en ? "Daily care" : "日常护理");
  c.save();
  c.translate(0, 1465);
  c.fillStyle = "#cce4d7";
  c.fillRect(0, 0, W, 265);
  for (let i = 0; i <= W; i += 40) {
    circle(c, i, 0, 9, paper);
    circle(c, i, 265, 9, paper);
  }
  c.strokeStyle = forest;
  c.lineWidth = 4;
  c.setLineDash([8, 14]);
  c.beginPath();
  c.moveTo(1286, 30);
  c.lineTo(1286, 235);
  c.stroke();
  c.setLineDash([]);
  // The two symbols stay legible without relying on the color of the stamp.
  circle(c, 220, 133, 97, forest);
  circle(c, 220, 133, 87, paper);
  circle(c, 220, 133, 82, forest);
  paw(c, 220, stamp === "care" ? 133 : 109, stamp === "care" ? 1.07 : .76, honey);
  if (stamp !== "care") {
    c.fillStyle = paper;
    c.beginPath();
    c.moveTo(161, 144); c.lineTo(279, 144); c.lineTo(257, 184); c.lineTo(183, 184);
    c.closePath(); c.fill();
    c.fillStyle = honey;
    c.fillRect(155, 140, 130, 12);
  }
  text(c, en ? "CARE STAMP  /  SIMULATION" : "照护纪念邮戳  /  模拟体验", 370, 95,
    "bold 45px " + sans, forest, 846);
  text(c, en ? label + " for " + name : name + " · " + label, 367, 196,
    "bold 81px " + pen, forest, 853);
  text(c, en ? "Reviewed" : "已复核", 1483, 118, "italic bold 60px " + pen, forest, 290, "center");
  text(c, en ? "No payment" : "未付款", 1483, 189, "40px " + sans, forest, 290, "center");
  c.restore();
  return en ? " Simulated care stamp. Reviewed category. " + label + ". No payment." :
    " 模拟照护纪念邮戳。已复核类别为" + label + "。没有真实付款。";
}

export async function drawCard(canvas, {photo, name, to, lines, issue, species, credit, license, url, license_url, lang = "zh", bookmark = "", stamp = ""}) {
  if (!["", "food", "care", "both"].includes(stamp)) throw new Error("Invalid stamp");
  if (bookmark && !/^[A-Z]{2,16}-(PET|ME)-(0[1-9]|1[0-2])$/.test(bookmark)) throw new Error("Invalid bookmark");
  if (!/^\/photo\/[A-Za-z0-9_-]+\.jpg$/.test(photo) || !["dog", "cat"].includes(species) ||
      !["en", "zh", "zh-CN"].includes(lang) ||
      !Number.isSafeInteger(issue) || issue < 1 || !Array.isArray(lines) || lines.length !== 3 ||
      ![name, to, ...lines, credit, license, url, license_url].every(s => typeof s === "string" && s.trim())) {
    throw new Error("Incomplete letter or missing photo credits");
  }
  const img = new Image();
  // A late photo load must not overwrite a newly selected letter.
  pending.set(canvas, img);
  img.src = photo;
  await img.decode();
  if (pending.get(canvas) !== img) return false;
  const c = canvas.getContext("2d");
  const en = lang === "en";
  const salutation = en ? "Dear " + to + "," : "亲爱的 " + to + "，";
  const disclosure = en ? "Fictional letter  ·  No real update or donation" :
    "拟宠物创作  ·  模拟通信  ·  不代表真实近况或捐款";
  const rows = creditRows(c, [
    (en ? "Photo  " : "摄影  ") + credit + "  ·  " + license +
      (en ? "  ·  Cropped, resized and re-encoded" : "  ·  图片已裁切、缩放及转码"),
    url, license_url,
  ]);
  canvas.width = W;
  const extra = stamp ? 280 : 0;
  canvas.height = 1690 + 40 * rows.length + 60 + extra;
  c.fillStyle = paper;
  c.fillRect(0, 0, W, canvas.height);
  c.fillStyle = forest;
  c.fillRect(0, 0, W, 26);
  c.fillStyle = honey;
  c.fillRect(0, 26, W, 8);
  paw(c, 167, 188, .97, clay);
  text(c, "PawTwin", 235, 215, "bold 91px Georgia,serif", forest, 410);
  text(c, "P E N   P A L S", 127, 305, "bold 39px Georgia,serif", clay, 375);
  if (!en) text(c, "宠 物 笔 友", 467, 305, "36px " + sans, clay, 261);
  portrait(c, img, name);
  postmark(c, species, issue);
  const family = en ? pen : handwriting;
  text(c, salutation, 129, 558, fit(c, [salutation], 99, 950, family, "bold "), forest, 957);
  const body = fit(c, lines, 94, 1524, family);
  for (const [i, line] of lines.entries()) {
    const y = 779 + i * 187;
    text(c, line, 132, y, body, forest, 1536);
    c.fillStyle = "#e5d6b1";
    c.fillRect(132, y + 42, 1536, 4);
  }
  if (bookmark) {
    // The same public chapter label survives a fresh room. It grants no access.
    paw(c, 171, 1347, .70, clay);
    text(c, en ? "NEXT CHAPTER" : "新空间续读书签", 239, 1313, "bold 32px " + sans, clay, 485);
    text(c, bookmark, 238, 1391, "bold 57px " + sans, forest, 520);
  } else {
    paw(c, 182, 1393, .62, "#d8a968");
    paw(c, 280, 1312, .62, "#c78646");
  }
  if (en) text(c, "Your pen pal,", 810, 1390, "italic 64px " + pen, clay, 392);
  else text(c, "你的笔友", 917, 1390, "64px " + handwriting, clay, 302);
  text(c, name, 1660, 1390, "italic 95px Georgia,serif", clay, 433, "right");
  const stampLabel = stamp ? careBand(c, stamp, en, name) : "";
  c.save();
  c.translate(0, extra);
  c.fillStyle = forest;
  c.fillRect(0, 1500, W, 119);
  text(c, disclosure, W / 2, 1579,
    "51px " + sans, paper, W - 176, "center");
  rows.forEach((row, i) => text(c, row, 120, 1685 + i * 40, "30px " + sans, "#43584b", W - 240));
  c.restore();
  c.fillStyle = honey;
  c.fillRect(0, canvas.height - 16, W, 16);
  canvas.setAttribute("role", "img");
  canvas.setAttribute("lang", en ? "en" : "zh-CN");
  canvas.setAttribute("aria-label", en ?
    "Letter " + issue + ". " + salutation + " " + lines.join(" ") + " Your pen pal, " + name +
      ". Fictional letter. No real update or donation. Photo by " + credit + ", " + license + "." :
    "第 " + issue + " 封。" + salutation + lines.join("") +
      " 你的笔友 " + name + "。拟宠物创作，模拟通信，不代表真实近况或捐款。图片 " + credit + "，" + license + "。");
  if (stamp) canvas.setAttribute("aria-label", canvas.getAttribute("aria-label") + stampLabel);
  if (bookmark) canvas.setAttribute("aria-label", canvas.getAttribute("aria-label") +
    (en ? " Next chapter in a new room. " : " 新空间续读书签 ") + bookmark);
  return true;
}
