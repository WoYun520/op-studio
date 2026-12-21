// Audit live text on solid surfaces. Artwork lettering belongs to manual proof review.
() => {
  const issues = [], ratios = [], boxes = [];
  const modal = document.querySelector("dialog[open]");
  const nodes = Array.from((modal || document.body).querySelectorAll("*"));
  const visible = el => el.checkVisibility({opacityProperty:true, visibilityProperty:true}) &&
    el.getClientRects().length && !el.closest("[hidden],figure[aria-hidden=true]");
  const rgb = css => css.match(/[\d.]+/g).map(Number);
  const light = color => color.slice(0,3).reduce((total,c,i) => {
    const v = c/255;
    return total+[.2126,.7152,.0722][i]*(v<=.04045 ? v/12.92 : ((v+.055)/1.055)**2.4);
  },0);
  function contrast(el, css) {
    let p=el;
    while (p) {
      const style=getComputedStyle(p), bg=rgb(style.backgroundColor);
      if (style.backgroundImage!=="none" || Number(style.opacity)!==1 ||
          (bg[3]!==undefined && bg[3]!==0 && bg[3]!==1)) {
        issues.push("Unsupported text surface on "+el.tagName);
        return 0;
      }
      if (bg[3]!==0) {
        const fg=rgb(css.color);
        if (fg.length>3 && fg[3]<1) issues.push("Transparent type on "+el.tagName);
        const a=light(fg), b=light(bg);
        return (Math.max(a,b)+.05)/(Math.min(a,b)+.05);
      }
      p=p.parentElement;
    }
    issues.push("No opaque background for "+el.tagName);
    return 0;
  }
  for (const el of nodes) {
    if (!visible(el) || el.matches("option,script,style")) continue;
    const rect=el.getBoundingClientRect(), css=getComputedStyle(el);
    const text=Array.from(el.childNodes).filter(n=>n.nodeType===3 && n.textContent.trim());
    if (el.matches("button,a,summary,select,input") && (rect.height<43.9 || rect.width<43.9)) {
      issues.push("Small target "+el.outerHTML.slice(0,60));
    }
    if (text.length || el.matches("input,select")) {
      const fg=contrast(el,css);
      const required=parseFloat(css.fontSize)>=24 ||
        (parseFloat(css.fontSize)>=18.667 && Number(css.fontWeight)>=700) ? 3 : 4.5;
      const label=text.map(n=>n.textContent.trim()).join(" ") || el.name;
      if (fg<required) issues.push("Low contrast "+label);
      ratios.push(fg);
      for (const node of text) {
        const range=document.createRange();
        range.selectNodeContents(node);
        for (const box of range.getClientRects()) {
          if (box.width<1) continue;
          if (box.left < -1 || box.right > innerWidth+1) issues.push("Outside viewport "+label);
          for(const other of boxes) {
            if (other.el===el || other.el.contains(el) || el.contains(other.el)) continue;
            const overlap=Math.min(box.bottom,other.box.bottom)-Math.max(box.top,other.box.top);
            if (overlap>Math.min(box.height,other.box.height)*.30 &&
                Math.min(box.right,other.box.right)-Math.max(box.left,other.box.left)>2)
              issues.push("Text overlap "+label+" / "+other.label);
          }
          boxes.push({box,el,label});
        }
      }
    }
    const children = Array.from(el.children).filter(child=>visible(child) &&
      child.querySelector("p") && child.querySelector("h2,h3,h4,svg,img"));
    if (children.length>=3) {
      const bounds=children.map(child=>child.getBoundingClientRect());
      for(const b of bounds) {
        if (bounds.filter(c=>Math.abs(c.y-b.y)<4 && Math.abs(c.width-b.width)<4).length>=3) {
          issues.push("Equal card row in "+el.className);
          break;
        }
      }
    }
  }
  const checks = document.documentElement;
  if (checks.scrollWidth > checks.clientWidth) issues.push("Horizontal overflow");
  if (!ratios.length) issues.push("No text checked");
  return {width:checks.clientWidth,scrollWidth:checks.scrollWidth,issues,
          checked:ratios.length,minContrast:+Math.min(...ratios).toFixed(3)};
}
