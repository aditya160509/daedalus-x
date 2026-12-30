import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { SplitText } from "gsap/SplitText";

gsap.registerPlugin(ScrollTrigger, SplitText);

/** Headlines rise line by line, each line out of its own mask. */
export function rises(calm: boolean): { show: (el: HTMLElement) => void } {
  if (calm) return { show: () => undefined };
  const play = (el: HTMLElement) => {
    const big = el.matches(".big, .title");
    // A number that keeps changing must stay whole.
    if (el.querySelector("span[id]")) {
      gsap.fromTo(el, { yPercent: 18, autoAlpha: 0 }, { yPercent: 0, autoAlpha: 1, duration: 1.1, ease: "expo.out" });
      return;
    }
    SplitText.create(el, {
      type: "lines",
      mask: "lines",
      linesClass: "line",
      autoSplit: true,
      onSplit: (s) =>
        gsap.from(s.lines, {
          yPercent: 118,
          duration: big ? 1 : 0.9,
          stagger: 0.08,
          ease: "expo.out",
        }),
    });
  };
  const made = new WeakMap<HTMLElement, boolean>();
  const once = (el: HTMLElement) => {
    if (made.get(el)) {
      const parts = el.querySelectorAll(".line");
      if (parts.length) gsap.fromTo(parts, { yPercent: 118 }, { yPercent: 0, duration: 0.9, stagger: 0.08, ease: "expo.out", overwrite: true });
      return;
    }
    made.set(el, true);
    play(el);
  };
  for (const el of document.querySelectorAll<HTMLElement>(".page [data-rise]"))
    ScrollTrigger.create({ trigger: el, start: "top 82%", once: true, onEnter: () => play(el) });
  // Feathers fall as feathers do: from side to side, turning against the way they swing, and settle.
  gsap.utils.toArray<HTMLElement>(".feather").forEach((el, i) => {
    const side = i % 2 ? 1 : -1;
    const fall = gsap.timeline({ scrollTrigger: { trigger: el.parentElement, start: "top 90%", once: true }, delay: 0.12 * i });
    fall
      .fromTo(el, { y: -innerHeight * 0.5, opacity: 0 }, { y: 0, opacity: 1, duration: 3.1, ease: "power1.out" }, 0)
      .fromTo(el, { x: side * 120, rotation: side * 34 }, { keyframes: [{ x: side * -80, rotation: side * -26 }, { x: side * 46, rotation: side * 17 }, { x: side * -16, rotation: side * -7 }, { x: 0, rotation: 0 }], duration: 3.1, ease: "sine.inOut" }, 0);
  });
  gsap.utils.toArray<HTMLElement>(".what .body, #people li, .seal > *").forEach((el) =>
    gsap.from(el, { y: 16, opacity: 0, duration: 0.8, ease: "expo.out", scrollTrigger: { trigger: el, start: "top 88%", once: true } }),
  );
  return {
    show: (el) => {
      if (el.matches("[data-rise]")) once(el);
      for (const inner of el.querySelectorAll<HTMLElement>("[data-rise]")) once(inner);
    },
  };
}
