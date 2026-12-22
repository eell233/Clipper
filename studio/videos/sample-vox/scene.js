// Short example of the Explainer Collage style (lib/vox.js)
import { W, H, lerp, prog, easeIO, easeOut, io, line, word, lineAt, groups } from '../../lib/kit.js';
import { view, fly } from '../../lib/atlas.js';
import { elephant, person, peaks, GOLD } from '../../lib/style.js';
import * as V from '../../lib/vox.js';
let gs; const pose = (t, sp) => Math.floor(t * sp) % 8;
const eleph = i => V.clip('e' + i, 900, 660, g => elephant(g, 410, 600, 1.2, { cloth: '#cf3f27', walk: i * Math.PI / 4, trunk: .5 }), { colour: .15, tint: '#ffe3d6' });
const hann = i => V.clip('h' + i, 560, 860, g => person(g, 270, 830, 2.6, { robe: '#7c2d3a', cape: '#cf3f27', hat: 'helmet', hatCol: GOLD, itemCol: '#cf3f27', beard: '#2b1a12', skin: '#b9794c', item: 'sword', still: true, arm: i }), { colour: .75 });
const alps = () => V.clip('alps', 1240, 760, g => { g.beginPath(); g.rect(30, 0, 1180, 730); g.clip(); g.translate(0, 60); peaks(g, 5, 640, 520, 330, '#8d8d8d', { snow: .45 }); });
export default {
  setup({ ctx }) { gs = groups(ctx, V.CAPTION.font, 860, 4); for (let i = 0; i < 8; i++) eleph(i); hann(0); hann(1); alps(); },
  draw(c, t) {
    const k = lineAt(t + .04), a = t - line(k).start + .1;
    if (k === 0) {
      V.desk(c); V.paste(c, alps(), 540, 960, prog(t, -.4, .3), { s: 1 + t * .015 }); const x = lerp(120, 520, easeOut(prog(t, 0, 2.6))); V.paste(c, eleph(pose(t, 9)), x, 1130, 1, { s: 1.05 });
      V.card(c, 70, 170, 930, 372, prog(t, -.5, .25), c => { V.marked(c, 'How do you get', 50, 104, 88); V.marked(c, 'almost 40 elephants', 50, 204, 88, prog(t, word(0, 5), word(0, 7))); V.marked(c, 'over a mountain?', 50, 304, 88); });
      V.ring(c, 545, 1090, 440, 330, prog(t, word(0, 6) + .5, word(0, 9) + .2));
    } else if (k === 1) {
      V.desk(c, '#efe6d2'); V.paste(c, hann(t > word(1, 3) + .25 ? 1 : 0), 520, 960, prog(a, 0, .3), { s: 1.12, rot: Math.sin(V.hold(t, 6) * 5) * .012 });
      V.card(c, 90, 210, 520, 200, prog(t, word(1, 1) - .1, word(1, 1) + .25), c => V.marked(c, '218 BC', 50, 140, 118, prog(t, word(1, 1) + .1, word(1, 1) + .6)), { seed: 8, rot: -.04 });
      V.note(c, 'HANNIBAL', 240, 640, prog(t, word(1, 3), word(1, 3) + .2), { size: 66, rot: .06 }); V.pen(c, [[200, 670], [205, 760], [330, 800]], prog(t, word(1, 3) + .15, word(1, 3) + .6));
    } else {
      const pr = view(fly({ lon: 4, lat: 42.5, zoom: 11 }, { lon: 5, lat: 42.9, zoom: 12.5 }, prog(a, 0, 4))); V.paperMap(c, pr, 12); const q = pr([7.4, 45.6]); V.paste(c, alps(), q[0], q[1] - 40, prog(a, .1, .4), { s: .36 });
      const p = [[-1, 38], [1, 41.4], [4.4, 43.9], [7, 45.6], [9, 44.9], [10.6, 44.3]].map(v => pr(v)), e = V.pen(c, p, io(t, word(2, 3), word(2, 10) + .2)); if (e) V.paste(c, eleph(pose(t, 9)), e[0], e[1] - 60, 1, { s: .26 });
      V.note(c, 'Spain', pr([-3.4, 40])[0], pr([-3.4, 40])[1], prog(t, word(2, 4) - .1, word(2, 4) + .15), { size: 64 }); V.note(c, 'The Alps', q[0] - 10, q[1] - 210, prog(t, word(2, 7) - .1, word(2, 7) + .15), { size: 58 }); V.note(c, 'Italy', pr([12.4, 42.9])[0], pr([12.4, 42.9])[1], prog(t, word(2, 10) - .1, word(2, 10) + .15), { size: 64, rot: .05 });
    }
    V.captions(c, t, gs);
  },
};
