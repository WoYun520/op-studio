// A cold navigation. Measure the DOM before scrolling, 50 ms after it is parsed.
document.addEventListener("DOMContentLoaded", () => {
  const start = performance.now();
  setTimeout(() => {
    const fields = {};
    for (const [name, selector] of Object.entries({
      headline:"h1", value:"#pitch", action:".prime", proof:".screens figure[aria-hidden=false] img"
    })) {
      const node = document.querySelector(selector);
      if (!node) { fields[name] = {visible:false}; continue; }
      const {left,top,right,bottom,width,height} = node.getBoundingClientRect();
      const hit = document.elementFromPoint(left + width / 2, top + height / 2);
      const visible = node.checkVisibility({opacityProperty:true,visibilityProperty:true})
        && node.contains(hit) && left >= 0 && top >= 0 && bottom <= innerHeight
        && right <= innerWidth && width > 0 && height > 0
        && (name === "proof" ? (node.naturalWidth > 0 && width >= innerWidth * .30
           && height >= innerHeight * .18) : node.innerText.trim().length > 0);
      fields[name] = {visible, rect:[left,top,width,height].map(Math.round)};
    }
    window.firstView = {afterDomMs:Math.round(performance.now()-start),
      navigationMs:Math.round(performance.now()), scrollY, fields};
  },50);
});
