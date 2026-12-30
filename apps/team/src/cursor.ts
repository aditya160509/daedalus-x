import gsap from "gsap";

/** A small ring that follows the pointer, grows over things that can be pressed, and buttons that lean in. */
export function cursor(): void {
  const ring = document.createElement("div");
  ring.id = "ring";
  ring.setAttribute("aria-hidden", "true");
  document.body.append(ring);
  const x = gsap.quickTo(ring, "x", { duration: 0.45, ease: "power3" });
  const y = gsap.quickTo(ring, "y", { duration: 0.45, ease: "power3" });
  addEventListener("pointermove", (e) => {
    x(e.clientX);
    y(e.clientY);
    ring.classList.add("live");
    const over = e.target instanceof Element ? e.target.closest("a, button, .pill, input, .face, .photo-strip") : null;
    ring.classList.toggle("over", !!over && !over.matches(".photo-strip"));
    ring.classList.toggle("drag", !!over?.matches(".photo-strip"));
  }, { passive: true });
  document.documentElement.addEventListener("pointerleave", () => ring.classList.remove("live"));
  for (const b of document.querySelectorAll<HTMLElement>(".pill, header button, header a")) {
    const to = { x: gsap.quickTo(b, "x", { duration: 0.6, ease: "power3" }), y: gsap.quickTo(b, "y", { duration: 0.6, ease: "power3" }) };
    b.addEventListener("pointermove", (e) => {
      const r = b.getBoundingClientRect();
      to.x((e.clientX - r.left - r.width / 2) * 0.28);
      to.y((e.clientY - r.top - r.height / 2) * 0.34);
    });
    b.addEventListener("pointerleave", () => (to.x(0), to.y(0)));
  }
}
