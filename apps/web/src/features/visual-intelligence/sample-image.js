// TEMPORARY placeholder image for Lesson 01: a rocket drawn with Canvas shapes.
// Authored by the team in code (no licence needed). Replace with an approved,
// interest-based image from T05 once the dataset library is ready.

export const SOURCE_SIZE = 128;

/** Returns an opaque SOURCE_SIZE × SOURCE_SIZE canvas. Pixel numbers are read from this canvas. */
export function createRocketCanvas(doc = document) {
  const canvas = doc.createElement('canvas');
  canvas.width = SOURCE_SIZE;
  canvas.height = SOURCE_SIZE;
  const ctx = canvas.getContext('2d', { willReadFrequently: true });
  ctx.scale(SOURCE_SIZE / 64, SOURCE_SIZE / 64); // draw on a 64-unit grid

  // Night sky
  const sky = ctx.createLinearGradient(0, 0, 0, 64);
  sky.addColorStop(0, '#0b1d3a');
  sky.addColorStop(1, '#27477e');
  ctx.fillStyle = sky;
  ctx.fillRect(0, 0, 64, 64);

  // Moon and stars
  ctx.fillStyle = '#f5d76e';
  ctx.beginPath(); ctx.arc(11, 11, 5.5, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = '#ffffff';
  for (const [x, y] of [[50, 6], [56, 18], [8, 30], [20, 52], [54, 40], [45, 56], [26, 8], [5, 46]]) {
    ctx.fillRect(x, y, 1, 1);
  }

  // Flame
  ctx.fillStyle = '#ff8a1c';
  ctx.beginPath(); ctx.moveTo(26.5, 47); ctx.quadraticCurveTo(32, 66, 37.5, 47); ctx.closePath(); ctx.fill();
  ctx.fillStyle = '#ffe14d';
  ctx.beginPath(); ctx.moveTo(29, 47); ctx.quadraticCurveTo(32, 58, 35, 47); ctx.closePath(); ctx.fill();

  // Fins
  ctx.fillStyle = '#d62839';
  ctx.beginPath(); ctx.moveTo(25, 34); ctx.lineTo(17, 48); ctx.lineTo(26, 45); ctx.closePath(); ctx.fill();
  ctx.beginPath(); ctx.moveTo(39, 34); ctx.lineTo(47, 48); ctx.lineTo(38, 45); ctx.closePath(); ctx.fill();

  // Body
  ctx.fillStyle = '#eef1f5';
  ctx.beginPath(); ctx.ellipse(32, 29, 8.5, 19, 0, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = '#c5ccd6';
  ctx.beginPath(); ctx.ellipse(35, 31, 3, 15, 0, 0, Math.PI * 2); ctx.fill(); // shade

  // Nose cone (top of the body, painted red)
  ctx.save();
  ctx.beginPath(); ctx.ellipse(32, 29, 8.5, 19, 0, 0, Math.PI * 2); ctx.clip();
  ctx.fillStyle = '#d62839';
  ctx.fillRect(20, 8, 24, 10);
  ctx.restore();

  // Window
  ctx.fillStyle = '#1f3b57';
  ctx.beginPath(); ctx.arc(32, 26, 4.5, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = '#5ec8f2';
  ctx.beginPath(); ctx.arc(32, 26, 3.2, 0, Math.PI * 2); ctx.fill();

  return canvas;
}
