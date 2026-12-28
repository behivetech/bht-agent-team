# The audit script and the link checks

Read this when you run the audit before a handoff (and in setup mode, `setup.md`, step 6): it holds the read-only script that counts the findings, how to read its result, and the link checks to run after it.

## Before handoff

Then prove the links hold, and revert each test: change one Theme value in one mode and confirm frames on several pages follow while another brand's frame does not; set the page of one screen to another mode and confirm that every layout on it follows (colors, mark, lockup and fonts), then set it back; with `darkFirst` off, set a copy of one screen to another mode instead, and delete the copy. Compare before and after renders pixel by pixel (ImageMagick `compare -metric AE`) when a change is meant to be invisible.

Replace `__PAGE__` with the page id, `__ART__` with a regular expression that matches the names of the locked brand artwork mains (for example `^(BrandA|BrandB)\/`), and `__COMPIDS__` with a JSON array of the kit's main component ids. Read-only.

```js
const page = await figma.getNodeByIdAsync('__PAGE__');
await figma.setCurrentPageAsync(page);
const ART = /__ART__/;
const COMP_IDS = __COMPIDS__;
const sig = n => ('children' in n && n.children.length >= 3) ? n.children.map(ch => ch.type[0] + ':' + ch.name.toLowerCase().trim()).join('|') : null;
const compNames = new Set(), compSigs = new Map();
for (const id of COMP_IDS) {
  const m = await figma.getNodeByIdAsync(id);
  if (!m) continue;
  compNames.add(m.name.trim().toLowerCase());
  for (const v of (m.type === 'COMPONENT_SET' ? m.children : [m])) { const s = sig(v); if (s) compSigs.set(s, m.name); }
}
const c = { rawFillText: 0, rawFillOther: 0, rawStroke: 0, rawEffect: 0, unstyledText: 0, textTotal: 0, detached: 0, mains: 0, mainsArtwork: 0, artworkPaints: 0, imageFills: 0, ownMode: 0 };
const samples = { raw: [], unstyled: [], detached: [], mains: [], ownMode: [] };
const push = (k, s) => { if (samples[k].length < 12) samples[k].push(s); };
const used = new Set();
const noteVars = bv => { if (!bv) return; for (const k in bv) { const v = bv[k]; (Array.isArray(v) ? v : [v]).forEach(a => a && a.id && used.add(a.id)); } };
const paintBound = p => p.type === 'SOLID' ? !!(p.boundVariables && p.boundVariables.color) : (p.gradientStops ? p.gradientStops.every(s => s.boundVariables && s.boundVariables.color) : true);
function paints(list, styled, kind, isText, art, id) {
  if (!Array.isArray(list)) return;
  for (const p of list) {
    if (p.visible === false) continue;
    if (p.type === 'IMAGE' || p.type === 'VIDEO') { if (kind === 'fill') c.imageFills++; continue; }
    if (p.type === 'SOLID') noteVars(p.boundVariables); else if (p.gradientStops) p.gradientStops.forEach(s => noteVars(s.boundVariables));
    if (styled || paintBound(p)) continue;
    if (art) { c.artworkPaints++; continue; }
    if (kind === 'fill') { if (isText) c.rawFillText++; else c.rawFillOther++; } else c.rawStroke++;
    push('raw', id + ' ' + kind);
  }
}
function visit(n, ctx) {
  if ('boundVariables' in n) noteVars(n.boundVariables);
  if (n.type === 'INSTANCE') { try { for (const p of Object.values(n.componentProperties)) noteVars(p.boundVariables); } catch (e) {} }
  const name = n.name || '';
  const isMain = n.type === 'COMPONENT_SET' || (n.type === 'COMPONENT' && n.parent.type !== 'COMPONENT_SET');
  const art = ctx.art || ((n.type === 'COMPONENT' || n.type === 'COMPONENT_SET') && (ART.test(name) || (n.parent.type === 'COMPONENT_SET' && ART.test(n.parent.name))));
  if (n.type === 'FRAME' && (n.parent.type === 'PAGE' || n.parent.type === 'SECTION') && Object.keys(n.explicitVariableModes || {}).length) { c.ownMode++; push('ownMode', n.id + ' ' + name.slice(0, 40)); }
  if (isMain && !ctx.inComp) { c.mains++; if (art) c.mainsArtwork++; else push('mains', n.id + ' ' + name.slice(0, 40)); }
  if (!ctx.inInstance) {
    if (n.type === 'TEXT') {
      c.textTotal++;
      const segs = n.getStyledTextSegments(['fills', 'textStyleId', 'fillStyleId', 'boundVariables']);
      if (!art && segs.some(s => !s.textStyleId)) { c.unstyledText++; push('unstyled', n.id + ' ' + n.characters.slice(0, 24)); }
      for (const s of segs) { noteVars(s.boundVariables); paints(s.fills, !!s.fillStyleId, 'fill', true, art, n.id); }
    } else if ('fills' in n) paints(n.fills, typeof n.fillStyleId === 'string' && !!n.fillStyleId, 'fill', false, art, n.id);
    if ('strokes' in n) paints(n.strokes, typeof n.strokeStyleId === 'string' && !!n.strokeStyleId, 'stroke', n.type === 'TEXT', art, n.id);
    if ('effects' in n && n.effects.length) {
      const styled = typeof n.effectStyleId === 'string' && !!n.effectStyleId;
      for (const e of n.effects) {
        if (e.visible === false || !e.color) continue;
        noteVars(e.boundVariables);
        if (styled || (e.boundVariables && e.boundVariables.color)) continue;
        if (art) c.artworkPaints++; else { c.rawEffect++; push('raw', n.id + ' effect'); }
      }
    }
    if ((n.type === 'FRAME' || n.type === 'GROUP') && n.parent.type !== 'COMPONENT_SET') {
      const s = sig(n);
      const bySig = !!(s && compSigs.has(s));
      if (bySig || compNames.has(name.trim().toLowerCase())) { c.detached++; push('detached', n.id + ' ' + name.slice(0, 30) + (bySig ? ' ~' + compSigs.get(s) : '')); }
    }
  }
  if ('children' in n) {
    const next = { art, inInstance: ctx.inInstance || n.type === 'INSTANCE', inComp: ctx.inComp || n.type === 'COMPONENT' || n.type === 'COMPONENT_SET' };
    for (const ch of n.children) visit(ch, next);
  }
}
for (const top of page.children) visit(top, { art: false, inInstance: false, inComp: false });
return { page: page.name, counts: c, samples, usedVariableIds: [...used] };
```

Paints inside instances are not counted: they belong to the main, which is counted on its kit page. A name match in `detached` can be a false positive (an inner layer called "card"); a structure match rarely is. `ownMode` counts the frames directly on the page or in a section that set a variable mode themselves: clear the mode on a screen among them so it follows its page, and list a preview tile that pins a scheme as an exception. The union of `usedVariableIds` over all pages, plus the variables that styles and other variables reference, tells which variables are unused: keep the ones that mirror a code token, delete the rest only after `get_libraries` shows no other file consumes this one.
