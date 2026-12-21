import assert from "node:assert/strict";
import { createRequire } from "node:module";
import test from "node:test";

const require = createRequire(import.meta.url);
const ShareQrCard = require("../../static/js/qr_share_card.js");

test("encodeTextToMatrix generates valid ISO QR dimensions and finder patterns", () => {
  const shortUrl = "https://campus.example/u/alice123";
  const matrix = ShareQrCard.encodeTextToMatrix(shortUrl);

  assert.ok(Array.isArray(matrix));
  assert.ok(matrix.length >= 25, "long share URL should select Version >= 2");
  assert.equal((matrix.length - 17) % 4, 0);
  for (const row of matrix) {
    assert.equal(row.length, matrix.length);
  }

  // Top-left 7x7 finder pattern border & 3x3 center
  for (let i = 0; i < 7; i++) {
    assert.equal(matrix[0][i], 1);
    assert.equal(matrix[6][i], 1);
    assert.equal(matrix[i][0], 1);
    assert.equal(matrix[i][6], 1);
  }
  assert.equal(matrix[3][3], 1);
  assert.equal(matrix[1][1], 0);

  // Dark module at (size - 8, 8)
  assert.equal(matrix[matrix.length - 8][8], 1);
});

test("encodeTextToMatrix scales up to Version >= 10 with 16-bit byte length header", () => {
  const longUrl = "https://placement.example.edu/shared/report/" + "a".repeat(160);
  const matrix = ShareQrCard.encodeTextToMatrix(longUrl);
  assert.ok(matrix.length >= 57, "200+ byte URL should select Version >= 10");
});

test("encodeTextToMatrix rejects empty input", () => {
  assert.throws(() => ShareQrCard.encodeTextToMatrix("   "), /share URL/i);
});

test("renderSvgString and buildCardMarkup escape text and embed the exact link", () => {
  const shareUrl = "https://example.org/shared/report/tok-987?view=1&src=qr";
  const svg = ShareQrCard.renderSvgString(shareUrl, { size: 180 });
  assert.match(svg, /^<svg\b/);
  assert.match(svg, /<path d="M/);

  const cardHtml = ShareQrCard.buildCardMarkup({
    url: shareUrl,
    title: "Alice <B.Tech>",
    subtitle: "Backend Portfolio",
    warning: "Public link & revocable anytime",
  });
  assert.match(cardHtml, /class="qr-print-card"/);
  assert.match(cardHtml, /Alice &lt;B\.Tech&gt;/);
  assert.match(cardHtml, /https:\/\/example\.org\/shared\/report\/tok-987\?view=1&amp;src=qr/);
});
