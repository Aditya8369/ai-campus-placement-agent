(function () {
  "use strict";

  // ISO/IEC 18004 Error Correction Level M parameters for Versions 1..12:
  // [version, g1Blocks, g1DataCw, g2Blocks, g2DataCw, ecCwPerBlock, alignmentCenters]
  const VERSION_SPECS = [
    [1, 1, 16, 0, 0, 10, []],
    [2, 1, 28, 0, 0, 16, [6, 18]],
    [3, 1, 44, 0, 0, 26, [6, 22]],
    [4, 2, 32, 0, 0, 18, [6, 26]],
    [5, 2, 43, 0, 0, 24, [6, 30]],
    [6, 4, 27, 0, 0, 16, [6, 34]],
    [7, 4, 31, 0, 0, 18, [6, 22, 38]],
    [8, 2, 38, 2, 39, 22, [6, 24, 42]],
    [9, 3, 36, 2, 37, 22, [6, 26, 46]],
    [10, 4, 43, 1, 44, 26, [6, 28, 50]],
    [11, 1, 50, 4, 51, 30, [6, 30, 54]],
    [12, 6, 36, 2, 37, 22, [6, 32, 58]],
  ];

  // 15-bit BCH format info for ECC Level M (00) + mask patterns 0..7, XOR 0x5412
  const FORMAT_INFO_M = [0x5412, 0x5125, 0x5e7c, 0x5b4b, 0x45f9, 0x40ce, 0x4f97, 0x4aa0];

  function encodeUtf8(text) {
    const str = String(text || "");
    if (typeof TextEncoder !== "undefined") {
      return Array.from(new TextEncoder().encode(str));
    }
    const bytes = [];
    for (let i = 0; i < str.length; i++) {
      let code = str.charCodeAt(i);
      if (code < 0x80) {
        bytes.push(code);
      } else if (code < 0x800) {
        bytes.push(0xc0 | (code >> 6), 0x80 | (code & 0x3f));
      } else if (code >= 0xd800 && code <= 0xdbff && i + 1 < str.length) {
        const next = str.charCodeAt(i + 1);
        if (next >= 0xdc00 && next <= 0xdfff) {
          code = 0x10000 + ((code - 0xd800) << 10) + (next - 0xdc00);
          bytes.push(
            0xf0 | (code >> 18),
            0x80 | ((code >> 12) & 0x3f),
            0x80 | ((code >> 6) & 0x3f),
            0x80 | (code & 0x3f)
          );
          i += 1;
        }
      } else {
        bytes.push(0xe0 | (code >> 12), 0x80 | ((code >> 6) & 0x3f), 0x80 | (code & 0x3f));
      }
    }
    return bytes;
  }

  function gfMul(a, b) {
    let x = a;
    let y = b;
    let r = 0;
    while (y > 0) {
      if (y & 1) {
        r ^= x;
      }
      x <<= 1;
      if (x & 0x100) {
        x ^= 0x11d;
      }
      y >>= 1;
    }
    return r;
  }

  function rsGeneratorPoly(degree) {
    let poly = [1];
    let root = 1;
    for (let i = 0; i < degree; i++) {
      const next = new Array(poly.length + 1).fill(0);
      for (let j = 0; j < poly.length; j++) {
        next[j] ^= poly[j];
        next[j + 1] ^= gfMul(poly[j], root);
      }
      poly = next;
      root = gfMul(root, 2);
    }
    return poly;
  }

  function rsComputeRemainder(data, ecLen) {
    const gen = rsGeneratorPoly(ecLen);
    const rem = new Array(ecLen).fill(0);
    for (let i = 0; i < data.length; i++) {
      const factor = data[i] ^ rem[0];
      rem.shift();
      rem.push(0);
      for (let j = 0; j < ecLen; j++) {
        rem[j] ^= gfMul(gen[j + 1], factor);
      }
    }
    return rem;
  }

  function selectVersionSpec(byteLength) {
    for (let i = 0; i < VERSION_SPECS.length; i++) {
      const spec = VERSION_SPECS[i];
      const totalDataCw = spec[1] * spec[2] + spec[3] * spec[4];
      const lenBits = spec[0] >= 10 ? 16 : 8;
      const maxBytes = Math.floor((totalDataCw * 8 - 4 - lenBits) / 8);
      if (byteLength <= maxBytes) {
        return spec;
      }
    }
    throw new Error("Share URL is too long to encode into a QR card.");
  }

  function appendBits(bitArray, value, bitLength) {
    for (let i = bitLength - 1; i >= 0; i--) {
      bitArray.push((value >> i) & 1);
    }
  }

  function buildCodewords(bytes, spec) {
    const version = spec[0];
    const totalDataCw = spec[1] * spec[2] + spec[3] * spec[4];
    const totalDataBits = totalDataCw * 8;
    const lenBits = version >= 10 ? 16 : 8;

    const bits = [];
    appendBits(bits, 0x4, 4); // Byte mode indicator
    appendBits(bits, bytes.length, lenBits);
    for (let i = 0; i < bytes.length; i++) {
      appendBits(bits, bytes[i], 8);
    }

    const terminatorLen = Math.min(4, totalDataBits - bits.length);
    for (let i = 0; i < terminatorLen; i++) {
      bits.push(0);
    }
    while (bits.length % 8 !== 0) {
      bits.push(0);
    }

    const dataCw = [];
    for (let i = 0; i < bits.length; i += 8) {
      let cw = 0;
      for (let b = 0; b < 8; b++) {
        cw = (cw << 1) | bits[i + b];
      }
      dataCw.push(cw);
    }

    let padIdx = 0;
    while (dataCw.length < totalDataCw) {
      dataCw.push(padIdx % 2 === 0 ? 0xec : 0x11);
      padIdx += 1;
    }

    const g1Blocks = spec[1];
    const g1Data = spec[2];
    const g2Blocks = spec[3];
    const g2Data = spec[4];
    const ecPerBlock = spec[5];

    const blocks = [];
    const ecBlocks = [];
    let offset = 0;

    for (let b = 0; b < g1Blocks; b++) {
      const slice = dataCw.slice(offset, offset + g1Data);
      offset += g1Data;
      blocks.push(slice);
      ecBlocks.push(rsComputeRemainder(slice, ecPerBlock));
    }
    for (let b = 0; b < g2Blocks; b++) {
      const slice = dataCw.slice(offset, offset + g2Data);
      offset += g2Data;
      blocks.push(slice);
      ecBlocks.push(rsComputeRemainder(slice, ecPerBlock));
    }

    const interleaved = [];
    const maxDataLen = Math.max(g1Data, g2Data);
    for (let i = 0; i < maxDataLen; i++) {
      for (let b = 0; b < blocks.length; b++) {
        if (i < blocks[b].length) {
          interleaved.push(blocks[b][i]);
        }
      }
    }
    for (let i = 0; i < ecPerBlock; i++) {
      for (let b = 0; b < ecBlocks.length; b++) {
        interleaved.push(ecBlocks[b][i]);
      }
    }

    const bitStream = [];
    for (let i = 0; i < interleaved.length; i++) {
      appendBits(bitStream, interleaved[i], 8);
    }
    return bitStream;
  }

  function createEmptyGrid(size, fill) {
    const grid = new Array(size);
    for (let r = 0; r < size; r++) {
      grid[r] = new Array(size).fill(fill);
    }
    return grid;
  }

  function setFinderPattern(modules, isFunction, top, left) {
    const size = modules.length;
    for (let dr = -1; dr <= 7; dr++) {
      for (let dc = -1; dc <= 7; dc++) {
        const r = top + dr;
        const c = left + dc;
        if (r < 0 || r >= size || c < 0 || c >= size) {
          continue;
        }
        const inOuter = dr >= 0 && dr <= 6 && (dc === 0 || dc === 6);
        const inTopBottom = dc >= 0 && dc <= 6 && (dr === 0 || dr === 6);
        const inCore = dr >= 2 && dr <= 4 && dc >= 2 && dc <= 4;
        modules[r][c] = inOuter || inTopBottom || inCore ? 1 : 0;
        isFunction[r][c] = true;
      }
    }
  }

  function setAlignmentPattern(modules, isFunction, centerR, centerC) {
    for (let dr = -2; dr <= 2; dr++) {
      for (let dc = -2; dc <= 2; dc++) {
        const dist = Math.max(Math.abs(dr), Math.abs(dc));
        modules[centerR + dr][centerC + dc] = dist !== 1 ? 1 : 0;
        isFunction[centerR + dr][centerC + dc] = true;
      }
    }
  }

  function computeVersionBch(version) {
    let rem = version;
    for (let i = 0; i < 12; i++) {
      rem = (rem << 1) ^ ((rem >> 11) * 0x1f25);
    }
    return (version << 12) | rem;
  }

  function drawFunctionPatterns(modules, isFunction, spec) {
    const version = spec[0];
    const alignCenters = spec[6];
    const size = modules.length;

    setFinderPattern(modules, isFunction, 0, 0);
    setFinderPattern(modules, isFunction, 0, size - 7);
    setFinderPattern(modules, isFunction, size - 7, 0);

    for (let i = 8; i < size - 8; i++) {
      const bit = i % 2 === 0 ? 1 : 0;
      modules[6][i] = bit;
      modules[i][6] = bit;
      isFunction[6][i] = true;
      isFunction[i][6] = true;
    }

    for (let i = 0; i < alignCenters.length; i++) {
      for (let j = 0; j < alignCenters.length; j++) {
        const r = alignCenters[i];
        const c = alignCenters[j];
        if ((r === 6 && c === 6) || (r === 6 && c === size - 7) || (r === size - 7 && c === 6)) {
          continue;
        }
        setAlignmentPattern(modules, isFunction, r, c);
      }
    }

    // Reserve format info coordinates (filled after mask evaluation)
    for (let i = 0; i <= 8; i++) {
      if (i !== 6) {
        isFunction[8][i] = true;
        isFunction[i][8] = true;
      }
    }
    for (let i = size - 8; i < size; i++) {
      isFunction[8][i] = true;
      isFunction[i][8] = true;
    }
    modules[size - 8][8] = 1; // Dark module

    if (version >= 7) {
      const vBits = computeVersionBch(version);
      for (let i = 0; i < 18; i++) {
        const bit = (vBits >> i) & 1;
        const a = Math.floor(i / 3);
        const b = size - 11 + (i % 3);
        modules[a][b] = bit;
        modules[b][a] = bit;
        isFunction[a][b] = true;
        isFunction[b][a] = true;
      }
    }
  }

  function placeDataBits(modules, isFunction, bitStream) {
    const size = modules.length;
    let bitIdx = 0;
    let right = size - 1;
    let upward = true;

    while (right >= 1) {
      if (right === 6) {
        right -= 1;
      }
      for (let step = 0; step < size; step++) {
        const r = upward ? size - 1 - step : step;
        for (let dx = 0; dx < 2; dx++) {
          const c = right - dx;
          if (!isFunction[r][c]) {
            modules[r][c] = bitIdx < bitStream.length ? bitStream[bitIdx] : 0;
            bitIdx += 1;
          }
        }
      }
      right -= 2;
      upward = !upward;
    }
  }

  function shouldInvertMask(maskIdx, r, c) {
    switch (maskIdx) {
      case 0:
        return (r + c) % 2 === 0;
      case 1:
        return r % 2 === 0;
      case 2:
        return c % 3 === 0;
      case 3:
        return (r + c) % 3 === 0;
      case 4:
        return (Math.floor(r / 2) + Math.floor(c / 3)) % 2 === 0;
      case 5:
        return ((r * c) % 2) + ((r * c) % 3) === 0;
      case 6:
        return (((r * c) % 2) + ((r * c) % 3)) % 2 === 0;
      case 7:
        return (((r + c) % 2) + ((r * c) % 3)) % 2 === 0;
      default:
        return false;
    }
  }

  function applyMaskAndFormat(modules, isFunction, maskIdx) {
    const size = modules.length;
    const masked = modules.map((row) => row.slice());
    for (let r = 0; r < size; r++) {
      for (let c = 0; c < size; c++) {
        if (!isFunction[r][c] && shouldInvertMask(maskIdx, r, c)) {
          masked[r][c] ^= 1;
        }
      }
    }

    const fmt = FORMAT_INFO_M[maskIdx];
    for (let i = 0; i < 6; i++) {
      masked[8][i] = (fmt >> i) & 1;
    }
    masked[8][7] = (fmt >> 6) & 1;
    masked[8][8] = (fmt >> 7) & 1;
    masked[7][8] = (fmt >> 8) & 1;
    for (let i = 9; i < 15; i++) {
      masked[14 - i][8] = (fmt >> i) & 1;
    }

    for (let i = 0; i < 8; i++) {
      masked[8][size - 1 - i] = (fmt >> i) & 1;
    }
    for (let i = 8; i < 15; i++) {
      masked[size - 15 + i][8] = (fmt >> i) & 1;
    }
    masked[size - 8][8] = 1;
    return masked;
  }

  function scoreMaskPenalty(grid) {
    const size = grid.length;
    let penalty = 0;
    let darkCount = 0;

    for (let r = 0; r < size; r++) {
      let runLen = 1;
      for (let c = 0; c < size; c++) {
        darkCount += grid[r][c];
        if (c > 0 && grid[r][c] === grid[r][c - 1]) {
          runLen += 1;
        } else {
          if (runLen >= 5) {
            penalty += 3 + (runLen - 5);
          }
          runLen = 1;
        }
      }
      if (runLen >= 5) {
        penalty += 3 + (runLen - 5);
      }
    }

    for (let c = 0; c < size; c++) {
      let runLen = 1;
      for (let r = 0; r < size; r++) {
        if (r > 0 && grid[r][c] === grid[r - 1][c]) {
          runLen += 1;
        } else {
          if (runLen >= 5) {
            penalty += 3 + (runLen - 5);
          }
          runLen = 1;
        }
      }
      if (runLen >= 5) {
        penalty += 3 + (runLen - 5);
      }
    }

    for (let r = 0; r < size - 1; r++) {
      for (let c = 0; c < size - 1; c++) {
        const val = grid[r][c];
        if (val === grid[r][c + 1] && val === grid[r + 1][c] && val === grid[r + 1][c + 1]) {
          penalty += 3;
        }
      }
    }

    const total = size * size;
    const pctDiff = Math.abs((darkCount * 100) / total - 50);
    penalty += Math.floor(pctDiff / 5) * 10;
    return penalty;
  }

  function encodeTextToMatrix(text) {
    const cleanText = String(text || "").trim();
    if (!cleanText) {
      throw new Error("A valid share URL is required to generate a QR code.");
    }
    const bytes = encodeUtf8(cleanText);
    const spec = selectVersionSpec(bytes.length);
    const size = 17 + 4 * spec[0];
    const modules = createEmptyGrid(size, 0);
    const isFunction = createEmptyGrid(size, false);

    drawFunctionPatterns(modules, isFunction, spec);
    const bitStream = buildCodewords(bytes, spec);
    placeDataBits(modules, isFunction, bitStream);

    let bestGrid = null;
    let bestPenalty = Infinity;
    for (let maskIdx = 0; maskIdx < 8; maskIdx++) {
      const candidate = applyMaskAndFormat(modules, isFunction, maskIdx);
      const score = scoreMaskPenalty(candidate);
      if (score < bestPenalty) {
        bestPenalty = score;
        bestGrid = candidate;
      }
    }
    return bestGrid;
  }

  function escapeXml(value) {
    return String(value || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function renderSvgString(url, options) {
    const opts = options || {};
    const sizePx = Number(opts.size) || 200;
    const quietZone = Number(opts.quietZone) || 4;
    const matrix = encodeTextToMatrix(url);
    const count = matrix.length;
    const totalModules = count + quietZone * 2;
    let pathData = "";

    for (let r = 0; r < count; r++) {
      for (let c = 0; c < count; c++) {
        if (matrix[r][c]) {
          pathData += `M${c + quietZone},${r + quietZone}h1v1h-1z`;
        }
      }
    }

    const label = escapeXml(opts.ariaLabel || "QR code for " + url);
    return (
      `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${totalModules} ${totalModules}" ` +
      `width="${sizePx}" height="${sizePx}" shape-rendering="crispEdges" ` +
      `role="img" aria-label="${label}">` +
      `<rect width="${totalModules}" height="${totalModules}" fill="#ffffff"/>` +
      `<path d="${pathData}" fill="#000000"/>` +
      "</svg>"
    );
  }

  function renderToCanvas(canvas, url, options) {
    if (!canvas || !canvas.getContext) {
      return null;
    }
    const opts = options || {};
    const targetPx = Number(opts.size) || 320;
    const quietZone = Number(opts.quietZone) || 4;
    const matrix = encodeTextToMatrix(url);
    const count = matrix.length;
    const totalModules = count + quietZone * 2;
    const scale = Math.max(4, Math.floor(targetPx / totalModules));
    const dim = totalModules * scale;

    canvas.width = dim;
    canvas.height = dim;
    const ctx = canvas.getContext("2d");
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(0, 0, dim, dim);
    ctx.fillStyle = "#000000";

    for (let r = 0; r < count; r++) {
      for (let c = 0; c < count; c++) {
        if (matrix[r][c]) {
          ctx.fillRect((c + quietZone) * scale, (r + quietZone) * scale, scale, scale);
        }
      }
    }
    return canvas;
  }

  function buildPngDataUrl(url, options) {
    if (typeof document === "undefined") {
      return "";
    }
    const canvas = document.createElement("canvas");
    renderToCanvas(canvas, url, options || { size: 360 });
    return canvas.toDataURL("image/png");
  }

  function sanitizeFilename(filename) {
    const clean = String(filename || "share-link-qr")
      .toLowerCase()
      .replace(/[^a-z0-9_-]+/g, "-")
      .replace(/^-+|-+$/g, "");
    return (clean || "share-link-qr") + ".png";
  }

  function downloadPng(url, filename, options) {
    if (typeof document === "undefined") {
      return false;
    }
    const dataUrl = buildPngDataUrl(url, options || { size: 360 });
    if (!dataUrl) {
      return false;
    }
    const anchor = document.createElement("a");
    anchor.href = dataUrl;
    anchor.download = sanitizeFilename(filename);
    anchor.rel = "noopener";
    document.body.appendChild(anchor);
    anchor.click();
    document.body.removeChild(anchor);
    return true;
  }

  function buildCardMarkup(details) {
    const info = details || {};
    const url = String(info.url || "").trim();
    const title = escapeXml(info.title || "Career Fair Resume & Readiness Link");
    const subtitle = escapeXml(
      info.subtitle || "Scan with your phone camera to open the shared link directly."
    );
    const note = escapeXml(
      info.warning ||
        "Public while sharing is enabled. Revoking or unpublishing stops this QR code immediately."
    );
    const svg = renderSvgString(url, {
      size: 220,
      ariaLabel: "Printable QR code for " + url,
    });

    return (
      "<article class=\"qr-print-card\" aria-label=\"Printable Career Fair QR Card\">" +
      "<div class=\"qr-print-card-header\">" +
      "<div class=\"qr-print-card-kicker\">CAREER FAIR SHARE CARD</div>" +
      `<h2 class="qr-print-card-title">${title}</h2>` +
      `<p class="qr-print-card-subtitle">${subtitle}</p>` +
      "</div>" +
      `<div class="qr-print-card-code">${svg}</div>` +
      `<div class="qr-print-card-url">${escapeXml(url)}</div>` +
      `<p class="qr-print-card-note">${note}</p>` +
      "</article>"
    );
  }

  function printCard(details) {
    if (typeof document === "undefined" || typeof window === "undefined") {
      return false;
    }
    let sheet = document.getElementById("qrPrintCardSheet");
    if (!sheet) {
      sheet = document.createElement("div");
      sheet.id = "qrPrintCardSheet";
      sheet.className = "qr-print-card-sheet";
      document.body.appendChild(sheet);
    }
    sheet.innerHTML = buildCardMarkup(details);
    document.body.classList.add("qr-printing-active");

    const cleanup = function () {
      document.body.classList.remove("qr-printing-active");
      window.removeEventListener("afterprint", cleanup);
    };
    window.addEventListener("afterprint", cleanup);
    window.print();
    setTimeout(cleanup, 1500);
    return true;
  }

  function renderIntoContainer(container, url, options) {
    if (!container) {
      return false;
    }
    container.innerHTML = renderSvgString(url, options || { size: 168 });
    return true;
  }

  const api = {
    encodeTextToMatrix: encodeTextToMatrix,
    renderSvgString: renderSvgString,
    renderToCanvas: renderToCanvas,
    renderIntoContainer: renderIntoContainer,
    buildPngDataUrl: buildPngDataUrl,
    downloadPng: downloadPng,
    buildCardMarkup: buildCardMarkup,
    printCard: printCard,
  };

  if (typeof window !== "undefined") {
    window.ShareQrCard = api;
  }
  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  }
})();
