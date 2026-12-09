// A lightweight generative wire surface; it is decorative, never analysis telemetry.
export function startMesh(canvas, animated = false) {
  const ctx = canvas.getContext("2d");
  if (!ctx) return () => {};
  let frame = 0,
    stopped = false;
  const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
  function draw(t = 0) {
    if (stopped || !canvas.isConnected) return;
    const box = canvas.getBoundingClientRect(),
      dpr = Math.min(devicePixelRatio, 2);
    if (
      canvas.width !== Math.round(box.width * dpr) ||
      canvas.height !== Math.round(box.height * dpr)
    ) {
      canvas.width = box.width * dpr;
      canvas.height = box.height * dpr;
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const w = box.width,
      h = box.height;
    ctx.clearRect(0, 0, w, h);
    const phase = animated && !reduced ? t / 6000 : 0;
    function project(x, z) {
      const y =
        Math.sin(x * 2.5 + phase) * Math.cos(z * 2 + phase * 0.6) * 0.19 +
        Math.exp(-((x + 0.48) ** 2 + (z - 0.05) ** 2) * 5) * 0.65;
      return [
        w * 0.5 + (x - z * 0.42) * w * 0.33,
        h * 0.68 + z * h * 0.2 - y * h * 0.46,
      ];
    }
    const glow = ctx.createRadialGradient(
      w * 0.47,
      h * 0.52,
      0,
      w * 0.47,
      h * 0.52,
      w * 0.45,
    );
    glow.addColorStop(0, "rgba(201,164,140,.11)");
    glow.addColorStop(1, "rgba(201,164,140,0)");
    ctx.fillStyle = glow;
    ctx.fillRect(0, 0, w, h);
    for (let axis = 0; axis < 2; axis++)
      for (let i = 0; i <= 44; i++) {
        const v = -1 + i / 22;
        ctx.beginPath();
        for (let j = 0; j <= 70; j++) {
          const u = -1 + j / 35;
          const [px, py] = axis ? project(v, u) : project(u, v);
          j ? ctx.lineTo(px, py) : ctx.moveTo(px, py);
        }
        ctx.strokeStyle = `rgba(209,194,179,${0.08 + (1 - Math.abs(v)) * 0.2})`;
        ctx.lineWidth = 0.55;
        ctx.stroke();
      }
    if (animated) {
      const [x, y] = project(0.1, 0.1);
      const beam = ctx.createLinearGradient(x, y - h * 0.42, x, y);
      beam.addColorStop(0, "rgba(235,218,197,.8)");
      beam.addColorStop(1, "rgba(235,218,197,0)");
      ctx.strokeStyle = beam;
      ctx.beginPath();
      ctx.moveTo(x, y);
      ctx.lineTo(x, y - h * 0.42);
      ctx.stroke();
      ctx.shadowColor = "#e6c8af";
      ctx.shadowBlur = 16;
      ctx.fillStyle = "#fff1df";
      ctx.beginPath();
      ctx.arc(x, y - h * 0.42, 2, 0, Math.PI * 2);
      ctx.fill();
      ctx.shadowBlur = 0;
    }
    if (animated && !reduced) frame = requestAnimationFrame(draw);
  }
  const resize = new ResizeObserver(() => {
    if (!animated || reduced) draw();
  });
  resize.observe(canvas);
  draw();
  return () => {
    stopped = true;
    cancelAnimationFrame(frame);
    resize.disconnect();
  };
}
