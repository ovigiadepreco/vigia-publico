/* Leitura de PDF e Word (.docx) no próprio aparelho, sem biblioteca externa. Cópia das funções de claude/escolar.js (página do Vigia), 05/12/2026. */
async function escInflar(bytes, raw){
  const ds = new DecompressionStream(raw ? 'deflate-raw' : 'deflate');
  const w = ds.writable.getWriter(); w.write(bytes).catch(() => {}); w.close().catch(() => {});
  const r = ds.readable.getReader(), partes = []; let n = 0;
  try { for (;;){ const {done, value} = await r.read(); if (done) break; partes.push(value); n += value.length; } } catch(e){ if (!n) throw e; }
  const out = new Uint8Array(n); let o = 0; for (const p of partes){ out.set(p, o); o += p.length; } return out;
}
function escA85(b){
  const t = escLatin(b).replace(/\s/g, '').replace(/^<~/, ''), fim = t.indexOf('~>'), x = fim >= 0 ? t.slice(0, fim) : t, out = [];
  for (let i = 0; i < x.length;){
    if (x[i] === 'z'){ out.push(0, 0, 0, 0); i++; continue; }
    const g = x.slice(i, i + 5); i += 5; const n = g.length; if (n < 2) break;
    let v = 0; for (let k = 0; k < 5; k++) v = v * 85 + ((k < n ? g.charCodeAt(k) : 117) - 33);
    const bs = [(v >>> 24) & 255, (v >>> 16) & 255, (v >>> 8) & 255, v & 255]; out.push(...bs.slice(0, n - 1));
  }
  return new Uint8Array(out);
}
const escLatin = b => { let s = ''; for (let i = 0; i < b.length; i += 8192) s += String.fromCharCode.apply(null, b.subarray(i, i + 8192)); return s; };
const escXmlTxt = s => s.replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&apos;/g, "'").replace(/&#(x?)([0-9a-f]+);/gi, (_, x, n) => String.fromCodePoint(parseInt(n, x ? 16 : 10))).replace(/&amp;/g, '&');
/* .docx: um zip; lê word/document.xml e devolve um parágrafo por linha */
async function escLerDocx(buf){
  const b = new Uint8Array(buf), dv = new DataView(buf);
  let eocd = -1; for (let i = b.length - 22; i >= Math.max(0, b.length - 66000); i--) if (dv.getUint32(i, true) === 0x06054b50){ eocd = i; break; }
  if (eocd < 0) throw new Error('zip');
  let p = dv.getUint32(eocd + 16, true); const total = dv.getUint16(eocd + 10, true);
  for (let k = 0; k < total; k++){
    if (dv.getUint32(p, true) !== 0x02014b50) break;
    const metodo = dv.getUint16(p + 10, true), tam = dv.getUint32(p + 20, true), nl = dv.getUint16(p + 28, true), el = dv.getUint16(p + 30, true), cl = dv.getUint16(p + 32, true), loc = dv.getUint32(p + 42, true);
    const nome = new TextDecoder().decode(b.subarray(p + 46, p + 46 + nl));
    if (nome === 'word/document.xml'){
      const ini = loc + 30 + dv.getUint16(loc + 26, true) + dv.getUint16(loc + 28, true), dados = b.subarray(ini, ini + tam);
      const xml = new TextDecoder().decode(metodo === 8 ? await escInflar(dados, true) : dados);
      return xml.replace(/<w:tr[\s>][\s\S]*?<\/w:tr>/g, tr => tr.replace(/<\/w:p>/g, ' ') + '</w:p>').split(/<\/w:p>/).map(par => escXmlTxt(par.replace(/<w:tab\/>/g, ' ').replace(/<w:br[^>]*\/>/g, '\n').replace(/<w:t(?:\s[^>]*)?>([^<]*)<\/w:t>|<[^>]+>/g, (_, t) => t || ''))).join('\n').replace(/\n{3,}/g, '\n\n').trim();
    }
    p += 46 + nl + el + cl;
  }
  throw new Error('docx');
}
/* PDF: texto das páginas (com ToUnicode) ou, se for digitalizado, as fotos JPEG das páginas */
async function escLerPdf(buf){
  const b = new Uint8Array(buf), s = escLatin(b), objs = new Map(), jpgs = [];
  const re = /(\d+)\s+(\d+)\s+obj\b/g; let m;
  const lerStream = async (dict, ini) => {
    let i = ini; if (s[i] === '\r') i++; if (s[i] === '\n') i++;
    const lm = /\/Length\s+(\d+)(?!\s+\d+\s+R)/.exec(dict); let fim = lm ? i + +lm[1] : -1;
    if (fim < 0 || s.slice(fim, fim + 20).indexOf('endstream') < 0) fim = s.indexOf('endstream', i);
    const raw = b.subarray(i, fim);
    const fm = /\/Filter\s*(\[[^\]]*\]|\/\w+)/.exec(dict), filtros = fm ? fm[1].match(/\/\w+/g) : [];
    let d = raw;
    try {
      for (const f of filtros){
        if (f === '/DCTDecode' || f === '/DCT') return {raw: d, jpg: true};
        if (f === '/FlateDecode' || f === '/Fl') d = await escInflar(d);
        else if (f === '/ASCII85Decode' || f === '/A85') d = escA85(d);
        else if (f === '/ASCIIHexDecode' || f === '/AHx'){ const h = escLatin(d).replace(/[^0-9a-fA-F]/g, ''); d = new Uint8Array(h.length >> 1).map((_, k) => parseInt(h.substr(k * 2, 2), 16)); }
        else return {dados: null};
      }
    } catch(e){ return {dados: null}; }
    return {dados: d};
  };
  while ((m = re.exec(s))){
    const ini = m.index + m[0].length; let fimObj = s.indexOf('endobj', ini); if (fimObj < 0) break;
    const st = s.slice(ini, fimObj).search(/\bstream[\r\n]/);
    const o = {dict: s.slice(ini, st >= 0 ? ini + st : fimObj)};
    if (st >= 0){
      const r = await lerStream(o.dict, ini + st + 6);
      if (r.jpg){ const w = /\/Width\s+(\d+)/.exec(o.dict); if (w && +w[1] >= 500) jpgs.push(r.raw); } else o.stream = r.dados;
      const es = s.indexOf('endstream', ini + st); if (es > 0){ const e2 = s.indexOf('endobj', es); if (e2 > 0) fimObj = e2; }
    }
    objs.set(+m[1], o); re.lastIndex = fimObj;
  }
  for (const [, o] of [...objs]){ // objetos dentro de /ObjStm
    if (!/\/Type\s*\/ObjStm/.test(o.dict) || !o.stream) continue;
    const t = escLatin(o.stream), first = +(/\/First\s+(\d+)/.exec(o.dict) || [0, 0])[1], nums = t.slice(0, first).trim().split(/\s+/).map(Number);
    for (let k = 0; k < nums.length; k += 2){ const a = first + nums[k + 1], z = k + 3 < nums.length ? first + nums[k + 3] : t.length; if (!objs.has(nums[k])) objs.set(nums[k], {dict: t.slice(a, z)}); }
  }
  // fontes: nome do recurso (/F1) → mapa ToUnicode
  const cmaps = new Map(), fontes = new Map();
  const cmapDe = ref => {
    if (cmaps.has(ref)) return cmaps.get(ref);
    const o = objs.get(ref), mapa = {map: new Map(), tam: 1};
    if (o && o.stream){
      const t = escLatin(o.stream), hx = h => h.length ? parseInt(h, 16) : 0, uni = h => { let r = ''; for (let i = 0; i + 4 <= h.length; i += 4) r += String.fromCharCode(parseInt(h.slice(i, i + 4), 16)); return r; };
      const cs = /begincodespacerange\s*<([0-9a-fA-F]+)>/.exec(t); if (cs) mapa.tam = cs[1].length / 2;
      for (const bl of t.split('beginbfchar').slice(1)) for (const x of bl.split('endbfchar')[0].matchAll(/<([0-9a-fA-F]+)>\s*<([0-9a-fA-F]+)>/g)) mapa.map.set(hx(x[1]), uni(x[2]));
      for (const bl of t.split('beginbfrange').slice(1)) for (const x of bl.split('endbfrange')[0].matchAll(/<([0-9a-fA-F]+)>\s*<([0-9a-fA-F]+)>\s*(<[0-9a-fA-F]+>|\[[^\]]*\])/g)){
        const a = hx(x[1]), z = hx(x[2]);
        if (x[3][0] === '<'){ const base = x[3].slice(1, -1), u0 = hx(base.slice(-4)); for (let c = a; c <= z && c - a < 5000; c++) mapa.map.set(c, uni(base.slice(0, -4)) + String.fromCharCode(u0 + c - a)); }
        else [...x[3].matchAll(/<([0-9a-fA-F]+)>/g)].forEach((y, k) => mapa.map.set(a + k, uni(y[1])));
      }
    }
    cmaps.set(ref, mapa); return mapa;
  };
  const dictDe = txt => { const r = /^\s*(\d+)\s+\d+\s+R/.exec(txt); return r ? (objs.get(+r[1]) || {}).dict || '' : txt; };
  for (const [, o] of objs){
    const fm = /\/Font\s*(<<[\s\S]*?>>|\d+\s+\d+\s+R)/.exec(o.dict); if (!fm) continue;
    const fd = fm[1][0] === '<' ? fm[1] : dictDe(fm[1]);
    for (const x of fd.matchAll(/\/([^\s\/<>\[\]()]+)\s+(\d+)\s+\d+\s+R/g)){
      if (fontes.has(x[1])) continue;
      const fdict = (objs.get(+x[2]) || {}).dict || '', tu = /\/ToUnicode\s+(\d+)\s+\d+\s+R/.exec(fdict);
      fontes.set(x[1], tu ? cmapDe(+tu[1]) : {map: null, tam: /Identity-H/.test(fdict) ? 2 : 1});
    }
  }
  // conteúdo das páginas, na ordem das páginas quando der
  const paginas = [...objs.values()].filter(o => /\/Type\s*\/Page(?!s)/.test(o.dict));
  const conteudos = [];
  for (const pg of paginas){
    const c = /\/Contents\s*(\[[^\]]*\]|\d+\s+\d+\s+R)/.exec(pg.dict); if (!c) continue;
    for (const r of c[1].matchAll(/(\d+)\s+\d+\s+R/g)){ const o = objs.get(+r[1]); if (o && o.stream) conteudos.push(o.stream); }
  }
  if (!conteudos.length) for (const o of objs.values()) if (o.stream && /\bBT\b/.test(escLatin(o.stream.subarray(0, 4000)))) conteudos.push(o.stream);
  let texto = '';
  for (const c of conteudos) texto += escTextoPdf(escLatin(c), fontes) + '\n';
  texto = texto.replace(/[ \t]+\n/g, '\n').replace(/\n{3,}/g, '\n\n').trim();
  const fotos = jpgs.sort((a, z) => z.length - a.length).slice(0, 4).map(j => new Blob([j], {type: 'image/jpeg'}));
  return {texto, fotos};
}
const ESC_WIN = {0x80: '€', 0x91: '‘', 0x92: '’', 0x93: '“', 0x94: '”', 0x95: '•', 0x96: '–', 0x97: '—', 0x85: '…'};
function escTextoPdf(c, fontes){
  // 06/12/2026: lê a posição de cada texto (Td, TD, Tm, T*, cm) e monta as linhas pela altura na página, da esquerda para a
  // direita. Assim a tabela de um orçamento ou lista feita em sistema de loja (cada célula num BT/ET) sai linha a linha, não célula a célula.
  let fonte = {map: null, tam: 1}, i = 0, TL = 0, ctm = [1, 0, 0, 1, 0, 0], tm = [1, 0, 0, 1, 0, 0], tlm = [1, 0, 0, 1, 0, 0], cur = null, ord = 0;
  const pilha = [], pilhaG = [], frags = [];
  const dec = bytes => {
    if (!fonte.map){ if (fonte.tam === 2) return ''; return bytes.replace(/[\x00-\x1f]/g, '').replace(/[\x80-\x9f]/g, ch => ESC_WIN[ch.charCodeAt(0)] || ''); }
    let r = ''; for (let k = 0; k + fonte.tam <= bytes.length; k += fonte.tam){ let code = 0; for (let j = 0; j < fonte.tam; j++) code = code * 256 + bytes.charCodeAt(k + j); r += fonte.map.get(code) || ''; } return r;
  };
  const mult = (m, n) => [m[0] * n[0] + m[1] * n[2], m[0] * n[1] + m[1] * n[3], m[2] * n[0] + m[3] * n[2], m[2] * n[1] + m[3] * n[3], m[4] * n[0] + m[5] * n[2] + n[4], m[4] * n[1] + m[5] * n[3] + n[5]];
  const escreve = s => {
    if (!s) return;
    if (!cur){ const m = mult(tm, ctm); cur = {x: m[4], y: m[5], t: '', o: ord++}; frags.push(cur); }
    cur.t += s;
  };
  const move = (tx, ty) => { tlm = mult([1, 0, 0, 1, tx, ty], tlm); tm = tlm.slice(); cur = null; };
  const lerStr = () => { // depois de '('
    let r = '', prof = 1; i++;
    while (i < c.length){
      const ch = c[i++];
      if (ch === '\\'){ const n = c[i++]; const esc = {n: '\n', r: '\r', t: '\t', b: '\b', f: '\f'}[n];
        if (esc) r += esc; else if (/[0-7]/.test(n)){ let o = n; while (o.length < 3 && /[0-7]/.test(c[i])) o += c[i++]; r += String.fromCharCode(parseInt(o, 8) & 255); } else if (n === '\r'){ if (c[i] === '\n') i++; } else if (n !== '\n') r += n; }
      else if (ch === '('){ prof++; r += ch; } else if (ch === ')'){ if (!--prof) break; r += ch; } else r += ch;
    }
    return r;
  };
  const lerHex = () => { const z = c.indexOf('>', i); const h = c.slice(i + 1, z).replace(/\s/g, ''); i = z + 1; let r = ''; for (let k = 0; k < h.length; k += 2) r += String.fromCharCode(parseInt((h.slice(k, k + 2) + '0').slice(0, 2), 16)); return r; };
  while (i < c.length){
    const ch = c[i];
    if (/\s/.test(ch)){ i++; continue; }
    if (ch === '%'){ while (i < c.length && c[i] !== '\n' && c[i] !== '\r') i++; continue; }
    if (ch === '('){ pilha.push({s: lerStr()}); continue; }
    if (ch === '<' && c[i + 1] === '<'){ i += 2; pilha.push({d: 1}); continue; }
    if (ch === '>' && c[i + 1] === '>'){ i += 2; continue; }
    if (ch === '<'){ pilha.push({s: lerHex()}); continue; }
    if (ch === '['){ i++; pilha.push({ini: 1}); continue; }
    if (ch === ']'){ i++; const arr = []; while (pilha.length && !pilha[pilha.length - 1].ini) arr.unshift(pilha.pop()); pilha.pop(); pilha.push({a: arr}); continue; }
    if (ch === '/'){ let j = i + 1; while (j < c.length && !/[\s\/\[\]<>()%{}]/.test(c[j])) j++; pilha.push({n: c.slice(i + 1, j)}); i = j; continue; }
    let j = i; while (j < c.length && !/[\s\/\[\]<>()%{}]/.test(c[j])) j++; if (j === i) j++;
    const tok = c.slice(i, j); i = j;
    if (/^[-+.\d]/.test(tok)){ pilha.push({v: +tok}); continue; }
    const arg = k => pilha[pilha.length - k] || {}, num = k => +arg(k).v || 0;
    switch (tok){
      case 'BI': { const z = c.indexOf('EI', i); i = z < 0 ? c.length : z + 2; break; }
      case 'q': pilhaG.push(ctm.slice()); break;
      case 'Q': if (pilhaG.length) ctm = pilhaG.pop(); cur = null; break;
      case 'cm': ctm = mult([num(6), num(5), num(4), num(3), num(2), num(1)], ctm); cur = null; break;
      case 'BT': tm = [1, 0, 0, 1, 0, 0]; tlm = tm.slice(); cur = null; break;
      case 'ET': cur = null; break;
      case 'Tf': fonte = fontes.get(arg(2).n) || {map: null, tam: 1}; break;
      case 'TL': TL = num(1); break;
      case 'Td': move(num(2), num(1)); break;
      case 'TD': TL = -num(1); move(num(2), num(1)); break;
      case 'Tm': tlm = [num(6), num(5), num(4), num(3), num(2), num(1)]; tm = tlm.slice(); cur = null; break;
      case 'T*': move(0, -TL); break;
      case 'Tj': escreve(dec(arg(1).s || '')); break;
      case "'": case '"': move(0, -TL); escreve(dec(arg(1).s || '')); break;
      case 'TJ': for (const x of arg(1).a || []){ if (x.s != null) escreve(dec(x.s)); else if (x.v < -180 && cur && !cur.t.endsWith(' ')) cur.t += ' '; } break;
    }
    pilha.length = 0;
  }
  // linhas: textos na mesma altura (folga de 3 pontos), de cima para baixo; na linha, da esquerda para a direita
  const fs = frags.filter(f => f.t.trim()).sort((a, b) => b.y - a.y || a.o - b.o), linhas = [];
  for (const f of fs){ const l = linhas[linhas.length - 1]; if (l && Math.abs(l.y - f.y) <= 3) l.fs.push(f); else linhas.push({y: f.y, fs: [f]}); }
  let out = '', ant = null;
  for (const l of linhas){
    if (ant != null && ant - l.y > 30) out += '\n';   // espaço grande entre blocos vira linha em branco
    out += l.fs.sort((a, b) => a.x - b.x || a.o - b.o).map(f => f.t.trim()).join(' ').replace(/ {2,}/g, ' ').trim() + '\n'; ant = l.y;
  }
  return out;
}
async function escLerArquivo(file){
  const nome = (file.name || '').toLowerCase();
  if (/\.doc$/.test(nome) || file.type === 'application/msword') return {erro: 'Arquivo .doc antigo. Salve como .docx ou PDF e tente de novo.'};
  const buf = await file.arrayBuffer(), ini = new Uint8Array(buf.slice(0, 5));
  const ehPdf = ini[0] === 0x25 && ini[1] === 0x50 && ini[2] === 0x44 && ini[3] === 0x46, ehZip = ini[0] === 0x50 && ini[1] === 0x4b;
  if (ehZip) return {texto: await escLerDocx(buf)};
  if (ehPdf){ const r = await escLerPdf(buf); return r.texto.replace(/\s/g, '').length >= 15 ? {texto: r.texto} : r.fotos.length ? {fotos: r.fotos} : {erro: 'Não achamos texto neste PDF. Tire uma foto da lista ou cole o texto.'}; }
  return {erro: 'Esse arquivo não é PDF nem Word (.docx).'};
}
