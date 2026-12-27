const still = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

export function reveal(root = document) {
  document.documentElement.classList.add("js");
  const nodes = root.querySelectorAll(".reveal");
  if (still() || !("IntersectionObserver" in window)) {
    nodes.forEach((n) => n.classList.add("in"));
    return;
  }
  const io = new IntersectionObserver(
    (entries) => {
      for (const en of entries) {
        if (!en.isIntersecting) continue;
        en.target.classList.add("in");
        io.unobserve(en.target);
      }
    },
    { rootMargin: "0px 0px -8% 0px", threshold: 0.12 },
  );
  nodes.forEach((n) => io.observe(n));
}

export function tilt(nodes, max = 7) {
  if (still() || matchMedia("(hover: none)").matches) return;
  for (const node of nodes) {
    node.classList.add("tilt");
    node.addEventListener("pointermove", (e) => {
      const r = node.getBoundingClientRect();
      const x = (e.clientX - r.left) / r.width - 0.5;
      const y = (e.clientY - r.top) / r.height - 0.5;
      node.style.setProperty("--rx", `${(-y * max).toFixed(2)}deg`);
      node.style.setProperty("--ry", `${(x * max).toFixed(2)}deg`);
      node.style.setProperty("--gx", `${((x + 0.5) * 100).toFixed(1)}%`);
      node.style.setProperty("--gy", `${((y + 0.5) * 100).toFixed(1)}%`);
    });
    node.addEventListener("pointerleave", () => {
      node.style.setProperty("--rx", "0deg");
      node.style.setProperty("--ry", "0deg");
    });
  }
}
