import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { SplitText } from "gsap/SplitText";

gsap.registerPlugin(ScrollTrigger, SplitText);

/** Headlines rise letter by letter and sentences line by line, each out of its own mask. */
export function rises(calm: boolean): { show: (el: HTMLElement) => void } {
  if (calm) return { show: () => undefined };
  const play = (el: HTMLElement) => {
    const big = el.matches(".big, .title, .huge");
    // A number that keeps changing must stay whole.
    if (el.querySelector("span[id]")) {
      gsap.fromTo(el, { yPercent: 18, autoAlpha: 0 }, { yPercent: 0, autoAlpha: 1, duration: 1.1, ease: "expo.out" });
      return;
    }
    SplitText.create(el, {
      type: big ? "lines,words,chars" : "lines",
      mask: "lines",
      linesClass: "line",
      autoSplit: true,
      onSplit: (s) =>
        gsap.from(big ? s.chars : s.lines, {
          yPercent: 125,
          rotate: big ? 7 : 0,
          transformOrigin: "0 100%",
          duration: big ? 1.05 : 0.95,
          stagger: big ? { amount: Math.min(0.42, s.chars.length * 0.02) } : 0.08,
          ease: "expo.out",
        }),
    });
  };
  const made = new WeakMap<HTMLElement, boolean>();
  const once = (el: HTMLElement) => {
    if (made.get(el)) {
      const parts = el.querySelectorAll(el.matches(".big") ? ".line > div > div, .line > span > span" : ".line");
      if (parts.length) gsap.fromTo(parts, { yPercent: 125 }, { yPercent: 0, duration: 0.9, stagger: { amount: 0.3 }, ease: "expo.out", overwrite: true });
      return;
    }
    made.set(el, true);
    play(el);
  };
  for (const el of document.querySelectorAll<HTMLElement>(".page [data-rise]"))
    ScrollTrigger.create({ trigger: el, start: "top 82%", once: true, onEnter: () => play(el) });
  gsap.utils.toArray<HTMLElement>(".person, .cols p, .note").forEach((el) =>
    gsap.from(el, { y: 90, autoAlpha: 0, duration: 1.2, ease: "expo.out", scrollTrigger: { trigger: el, start: "top 88%", once: true } }),
  );
  return {
    show: (el) => {
      if (el.matches("[data-rise]")) once(el);
      for (const inner of el.querySelectorAll<HTMLElement>("[data-rise], h3, .card p")) once(inner);
    },
  };
}
