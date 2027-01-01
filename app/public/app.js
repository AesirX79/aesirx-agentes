// Núcleo Aesirx · pantallas. Firma: Aesirx
import { ESQUEMA } from './esquema.js';
import * as N from './nucleo.js';

// ---------------------------------------------------------------- utilidades
class Seguro { constructor(s) { this.s = s; } }
const esc = v => v instanceof Seguro ? v.s : Array.isArray(v) ? v.map(esc).join('') : v === null || v === undefined || v === false ? '' : String(v).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const h = (t, ...v) => new Seguro(t.reduce((a, s, i) => a + s + (i < v.length ? esc(v[i]) : ''), ''));
const $ = s => document.querySelector(s);
const ico = (d) => new Seguro(`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${d}"/></svg>`);
const I = {
  hoy: ico('M12 3v2M12 19v2M3 12h2M19 12h2M12 8a4 4 0 1 0 0 8a4 4 0 0 0 0-8'), agenda: ico('M5 6h14a1 1 0 0 1 1 1v12a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1M8 3.5V8M16 3.5V8M4 11h16'),
  finanzas: ico('M5 20v-6M12 20V9M19 20V4'), mas: ico('M5 5h5v5H5zM14 5h5v5h-5zM5 14h5v5H5zM14 14h5v5h-5z'), nuevo: ico('M12 5v14M5 12h14'), ok: ico('M5 12.5l4.5 4.5L19 7.5'),
  cierra: ico('M6 6l12 12M18 6L6 18'), nube: ico('M20 11a8 8 0 0 0-14.3-4L4 9M4 4v5h5M4 13a8 8 0 0 0 14.3 4L20 15M20 20v-5h-5'), izq: ico('M15 5l-7 7 7 7'), der: ico('M9 5l7 7-7 7'), envia: ico('M5 12h14M13 6l6 6-6 6'),
};
const dos = n => String(n).padStart(2, '0');
const iso = d => `${d.getFullYear()}-${dos(d.getMonth() + 1)}-${dos(d.getDate())}`;
const fecha = s => { const [a, m, d] = String(s).split('-').map(Number); return new Date(a, m - 1, d); };
const suma = (s, n) => { const d = fecha(s); d.setDate(d.getDate() + n); return iso(d); };
const hoy = () => iso(new Date()), ahora = () => { const d = new Date(); return `${dos(d.getHours())}:${dos(d.getMinutes())}`; };
const eur = n => new Intl.NumberFormat('es-ES', { style: 'currency', currency: 'EUR', useGrouping: 'always' }).format(n || 0);
const corta = f => fecha(f).toLocaleDateString('es-ES', { day: 'numeric', month: 'short' });
const mayus = s => s[0].toUpperCase() + s.slice(1);
const relativa = f => { if (!f) return 'Sin fecha'; const n = Math.round((fecha(f) - fecha(hoy())) / 864e5); return n === 0 ? 'Hoy' : n === 1 ? 'Mañana' : n === -1 ? 'Ayer' : mayus(fecha(f).toLocaleDateString('es-ES', { weekday: 'long', day: 'numeric', month: 'long', ...(f.slice(0, 4) !== hoy().slice(0, 4) && { year: 'numeric' }) })); };
const min = m => m >= 60 ? `${Math.floor(m / 60)} h${m % 60 ? ` ${Math.round(m % 60)} min` : ''}` : `${Math.round(m)} min`;
const sum = (l, f) => l.reduce((a, x) => a + (Number(f(x)) || 0), 0);
const orden = (a, b) => (a.datos.Fecha || '9').localeCompare(b.datos.Fecha || '9') || (a.datos.Hora || '99').localeCompare(b.datos.Hora || '99');
const enMes = (x, m) => (x.datos.Fecha || '').startsWith(m);

const SEC = {
  Agenda: { tono: 'gaia', uno: 'Cita o tarea', desc: 'Lo que tienes por hacer', principal: 'Título' }, Finanzas: { tono: 'demeter', uno: 'Movimiento', desc: 'Lo que entra y lo que sale', principal: 'Importe' },
  Logística: { tono: 'aloy', uno: 'Entrega', desc: 'Rutas, entregas e incidencias', principal: 'Referencia' }, Administración: { tono: 'avad', uno: 'Documento', desc: 'Facturas, trámites y vencimientos', principal: 'Descripción' },
  Diario: { tono: 'gaia', uno: 'Actividad', desc: 'Lo que has hecho', principal: 'Actividad' },
};
const E = { vista: 'Hoy', dia: hoy(), mes: hoy().slice(0, 7), filtro: 'Todas', tope: 40 };

// ------------------------------------------------------------------- piezas
function cab(titulo, sub, tono) {
  const f = N.estado.fase, p = N.pendientes();
  return h`<header class="cab">${tono && h`<img src="/emblemas/${tono}.svg" alt="">`}<div><h1>${titulo}</h1><p>${sub}</p></div>
    <button class="nube" data-a="sinc" data-f="${f}" aria-label="Sincronizar. ${textoFase()}">${I.nube}${p > 0 && h`<b>${p}</b>`}</button></header>`;
}
function textoFase() {
  const { fase, ultima, error } = N.estado, p = N.pendientes();
  if (fase === 'sincronizando') return 'Sincronizando';
  if (fase === 'sin-red') return p ? `Sin conexión: ${p === 1 ? '1 cambio se enviará' : p + ' cambios se enviarán'} después` : 'Sin conexión';
  if (fase === 'error') return error?.message || 'Error al sincronizar';
  return ultima ? 'Al día desde las ' + new Date(ultima).toLocaleTimeString('es-ES', { hour: '2-digit', minute: '2-digit' }) : 'Sin sincronizar';
}
const vacio = (t, hoja) => h`<div class="vacio"><p>${t}</p>${hoja && h`<button data-a="nuevo" data-h="${hoja}">Añadir ${SEC[hoja].uno.toLowerCase()}</button>`}</div>`;
function filaAgenda(x) {
  const d = x.datos, ok = d.Estado === 'Hecho', tarde = d.Estado === 'Pendiente' && d.Fecha < hoy();
  return h`<li class="${d.Estado !== 'Pendiente' && 'hecho'}"><button class="marca" data-a="hecho" data-u="${x.uid}" aria-pressed="${ok}" aria-label="Hecho: ${d.Título}"><i>${I.ok}</i></button>
    <button class="fila" data-a="editar" data-u="${x.uid}"><div><strong>${d.Título}</strong><small>${tarde && h`<span class="mal">${relativa(d.Fecha)}</span> · `}${[d.Hora, d.Minutos && min(d.Minutos), d.Tipo, d.Prioridad === 'Alta' && 'Prioridad alta', d.Estado === 'Cancelado' && 'Cancelado'].filter(Boolean).join(' · ')}</small></div></button></li>`;
}
const fila = (x, punto, titulo, sub, der) => h`<li><span class="pto ${punto}"><i></i></span><button class="fila" data-a="editar" data-u="${x.uid}"><div><strong>${titulo}</strong><small>${sub}</small></div>${der}</button></li>`;
function filaFin(x) {
  const d = x.datos, ing = d.Tipo === 'Ingreso', pen = d.Estado === 'Pendiente';
  return fila(x, pen ? 'a' : ing ? '' : 'g', d.Concepto, [d.Categoría, d.Fecha && corta(d.Fecha), pen && (ing ? 'Por cobrar' : 'Por pagar'), pen && d.Vencimiento && 'vence ' + corta(d.Vencimiento)].filter(Boolean).join(' · '), h`<span class="num ${ing && 'bien'}">${ing ? '+' : '−'}${eur(d.Importe)}</span>`);
}
const lista = (l, f) => h`<ul class="lista">${l.map(f)}</ul>`;
function grupos(l, clave, titulo, f) {
  const m = new Map(), corte = l.slice(0, E.tope);
  corte.forEach(x => { const k = clave(x); m.has(k) ? m.get(k).push(x) : m.set(k, [x]); });
  return [...[...m].map(([k, v]) => h`<h2>${titulo(k)}</h2>${lista(v, f)}`), l.length > E.tope && h`<button class="mas" data-a="mas">Ver más (${l.length - E.tope})</button>`];
}
const barra = (n, v, max, texto, clase) => h`<div class="barra ${clase}"><span>${n}</span><span class="num">${texto}</span><u><i style="width:${max ? Math.max(2, Math.round(v / max * 100)) : 0}%"></i></u></div>`;
const mes = () => { const t = fecha(E.mes + '-01').toLocaleDateString('es-ES', { month: 'long', year: 'numeric' }); return h`<div class="mes"><button data-a="mes" data-n="-1" aria-label="Mes anterior">${I.izq}</button><strong>${mayus(t)}</strong><button data-a="mes" data-n="1" aria-label="Mes siguiente">${I.der}</button></div>`; };

const pt = (r, g) => { const a = (g - 90) * Math.PI / 180; return [(130 + r * Math.cos(a)).toFixed(1), (130 + r * Math.sin(a)).toFixed(1)]; };
const arco = (r, a, b) => { const [x, y] = pt(r, a), [z, w] = pt(r, b); return `M${x} ${y}A${r} ${r} 0 ${b - a > 180 ? 1 : 0} 1 ${z} ${w}`; };
function anillo(citas, quedan) {
  const n = new Date(), g = (n.getHours() * 60 + n.getMinutes()) / 4, aMin = t => { const [a, b] = t.split(':').map(Number); return a * 60 + b; };
  const prox = citas.find(x => x.datos.Hora && x.datos.Estado === 'Pendiente' && x.datos.Hora >= ahora());
  const marcas = Array.from({ length: 48 }, (_, i) => { const f = i % 12 === 0, [a, b] = pt(f ? 91 : 95, i * 7.5), [c, d] = pt(99, i * 7.5); return h`<line class="m ${f && 'f'}" x1="${a}" y1="${b}" x2="${c}" y2="${d}"/>`; });
  const horas = [0, 6, 12, 18].map(t => { const [x, y] = pt(80, t * 15); return h`<text class="hh" x="${x}" y="${y}">${dos(t)}</text>`; });
  const ev = citas.filter(x => /^\d\d:\d\d$/.test(x.datos.Hora || '') && x.datos.Estado !== 'Cancelado').map(x => { const a = aMin(x.datos.Hora) / 4, b = Math.min(359.5, a + Math.max(4, (x.datos.Minutos || 30) / 4)); return h`<path class="ev ${x.datos.Estado === 'Hecho' && 'ok'}" d="${arco(114, a, b)}" data-a="editar" data-u="${x.uid}"><title>${x.datos.Hora} ${x.datos.Título}</title></path>`; });
  const [ax, ay] = pt(104, g), [bx, by] = pt(125, g);
  const txt = prox ? `Siguiente: ${prox.datos.Título}` : quedan ? (quedan === 1 ? 'cosa por hacer hoy' : 'cosas por hacer hoy') : 'Nada pendiente hoy';
  return h`<svg class="dia" viewBox="0 0 260 260" role="img" aria-label="${prox ? `${txt} a las ${prox.datos.Hora}` : quedan ? `${quedan} ${txt}` : txt}"><circle class="pista" cx="130" cy="130" r="114"/>${g > 1 && h`<path class="pas" d="${arco(114, 0, Math.min(g, 359.9))}"/>`}${marcas}${horas}${ev}
    <line class="aguja" x1="${ax}" y1="${ay}" x2="${bx}" y2="${by}"/><circle class="pt" cx="${bx}" cy="${by}" r="4"/>
    <text class="g" x="130" y="135">${prox ? prox.datos.Hora : quedan || '✓'}</text><text class="t" x="130" y="155">${txt.length > 24 ? txt.slice(0, 23) + '…' : txt}</text></svg>`;
}

// ----------------------------------------------------------------- pantallas
const V = {
  Hoy() {
    const f = hoy(), m = f.slice(0, 7), ag = N.de('Agenda').sort(orden), d = ag.filter(x => x.datos.Fecha === f), tarde = ag.filter(x => x.datos.Fecha < f && x.datos.Estado === 'Pendiente');
    const fin = N.de('Finanzas'), pag = fin.filter(x => enMes(x, m) && x.datos.Estado === 'Pagado'), bal = sum(pag, x => x.datos.Tipo === 'Ingreso' ? x.datos.Importe : -x.datos.Importe);
    const deber = sum(fin.filter(x => x.datos.Tipo === 'Gasto' && x.datos.Estado === 'Pendiente'), x => x.datos.Importe);
    const ven = N.de('Administración').filter(x => x.datos.Estado !== 'Cerrado' && x.datos.Vencimiento && x.datos.Vencimiento <= suma(f, 7)).length;
    const di = N.de('Diario').filter(x => x.datos.Fecha === f).sort((a, b) => orden(b, a)), H = new Date().getHours();
    return h`${cab(H < 6 || H >= 21 ? 'Buenas noches' : H < 14 ? 'Buenos días' : 'Buenas tardes', mayus(new Date().toLocaleDateString('es-ES', { weekday: 'long', day: 'numeric', month: 'long' })))}
      ${anillo(d, d.filter(x => x.datos.Estado === 'Pendiente').length)}
      <form class="anota" data-a="anotar"><input name="t" aria-label="Anotar en el diario" placeholder="¿Qué acabas de hacer?" autocomplete="off" enterkeyhint="send" maxlength="400"><button aria-label="Anotar">${I.envia}</button></form>
      ${tarde.length > 0 && h`<h2>Atrasado<small>${tarde.length}</small></h2>${lista(tarde.slice(0, 5), filaAgenda)}`}
      ${d.length > 0 && h`<h2>Para hoy</h2>${lista(d, filaAgenda)}`}
      <div class="cifras"><button data-a="ir" data-v="Finanzas"><span>Balance del mes</span><b class="num ${bal < 0 && 'mal'}">${eur(bal)}</b></button><button data-a="ir" data-v="Finanzas"><span>Por pagar</span><b class="num">${eur(deber)}</b></button>
      <button data-a="ir" data-v="Administración"><span>Vencen en 7 días</span><b class="num ${ven && 'mal'}">${ven}</b></button><button data-a="ir" data-v="Logística"><span>Efectividad del mes</span><b class="num">${efectividad(N.de('Logística').filter(x => enMes(x, m))).txt}</b></button></div>
      <h2>Tu diario de hoy<small>${di.length ? min(sum(di, x => x.datos.Minutos)) : ''}</small></h2>${di.length ? lista(di.slice(0, 6), filaDiario) : vacio('Aún no hay nada anotado. Escríbelo arriba y GAIA lo tendrá en tu Excel.')}`;
  },
  Agenda() {
    const l = N.de('Agenda').sort(orden), lun = suma(E.dia, -((fecha(E.dia).getDay() + 6) % 7)), con = new Set(l.filter(x => x.datos.Estado === 'Pendiente').map(x => x.datos.Fecha));
    const d = l.filter(x => x.datos.Fecha === E.dia), luego = l.filter(x => x.datos.Estado === 'Pendiente' && x.datos.Fecha !== E.dia && x.datos.Fecha >= hoy()), tarde = l.filter(x => x.datos.Estado === 'Pendiente' && x.datos.Fecha < hoy() && x.datos.Fecha !== E.dia);
    return h`${cab('Agenda', SEC.Agenda.desc, 'gaia')}<div class="mes"><button data-a="sem" data-n="-7" aria-label="Semana anterior">${I.izq}</button><strong>${mayus(fecha(E.dia).toLocaleDateString('es-ES', { month: 'long', year: 'numeric' }))}</strong><button data-a="sem" data-n="7" aria-label="Semana siguiente">${I.der}</button></div>
      <div class="semana">${Array.from({ length: 7 }, (_, i) => { const f = suma(lun, i); return h`<button data-a="dia" data-d="${f}" aria-pressed="${f === E.dia}" aria-label="${relativa(f)}" class="${con.has(f) && 'con'} ${f === hoy() && 'hoy'}">${'LMXJVSD'[i]}<span class="num">${fecha(f).getDate()}</span><i></i></button>`; })}</div>
      <h2>${relativa(E.dia)}</h2>${d.length ? lista(d, filaAgenda) : vacio('Día libre.', 'Agenda')}
      ${tarde.length > 0 && h`<h2>Atrasado<small>${tarde.length}</small></h2>${lista(tarde, filaAgenda)}`}${grupos(luego, x => x.datos.Fecha, relativa, filaAgenda)}`;
  },
  Finanzas() {
    const t = N.de('Finanzas'), l = t.filter(x => enMes(x, E.mes)).sort((a, b) => orden(b, a)), pag = l.filter(x => x.datos.Estado === 'Pagado');
    const ing = sum(pag.filter(x => x.datos.Tipo === 'Ingreso'), x => x.datos.Importe), gas = sum(pag.filter(x => x.datos.Tipo === 'Gasto'), x => x.datos.Importe), c = {};
    pag.filter(x => x.datos.Tipo === 'Gasto').forEach(x => { const k = x.datos.Categoría || 'Otros'; c[k] = (c[k] || 0) + x.datos.Importe; });
    const cat = Object.entries(c).sort((a, b) => b[1] - a[1]), resto = sum(cat.slice(5), x => x[1]), top = [...cat.slice(0, 5), ...(resto ? [['Resto', resto]] : [])], pen = t.filter(x => x.datos.Estado === 'Pendiente').sort((a, b) => (a.datos.Vencimiento || a.datos.Fecha || '9').localeCompare(b.datos.Vencimiento || b.datos.Fecha || '9'));
    return h`${cab('Finanzas', SEC.Finanzas.desc, 'demeter')}${mes()}<div class="saldo"><p class="suave">Balance</p><p class="num ${ing - gas < 0 && 'mal'}">${eur(ing - gas)}</p></div>
      <div class="pulso">${barra('Ingresos', ing, Math.max(ing, gas), eur(ing))}${barra('Gastos', gas, Math.max(ing, gas), eur(gas), 'g')}</div>
      ${pen.length > 0 && h`<h2>Pendiente<small>${pen.length}</small></h2>${lista(pen.slice(0, 8), filaFin)}`}
      ${top.length > 1 && h`<h2>En qué se va</h2><div class="pulso">${top.map(([k, v]) => barra(k, v, top[0][1], eur(v)))}</div>`}
      <h2>Movimientos<small>${pag.length || ''}</small></h2>${pag.length ? [lista(pag.slice(0, E.tope), filaFin), pag.length > E.tope && h`<button class="mas" data-a="mas">Ver más</button>`] : vacio('Sin movimientos este mes.', 'Finanzas')}`;
  },
  Logística() {
    const l = N.de('Logística').filter(x => enMes(x, E.mes)).sort((a, b) => orden(b, a)), e = efectividad(l), ops = ['Todas', ...ESQUEMA.Logística.find(c => c.n === 'Estado').v], v = E.filtro === 'Todas' ? l : l.filter(x => x.datos.Estado === E.filtro), L = 2 * Math.PI * 50;
    return h`${cab('Logística', SEC.Logística.desc, 'aloy')}${mes()}<div class="efe"><svg viewBox="0 0 120 120" role="img" aria-label="Efectividad ${e.txt}"><circle cx="60" cy="60" r="50" fill="none" stroke="var(--capa2)" stroke-width="11"/>${e.v !== null && h`<circle cx="60" cy="60" r="50" fill="none" stroke="var(--ac)" stroke-width="11" stroke-linecap="round" stroke-dasharray="${Math.max(.1, L * e.v)} ${L}" transform="rotate(-90 60 60)"/>`}<text x="60" y="61" text-anchor="middle" dominant-baseline="central" style="font:650 23px Sora;fill:var(--texto)">${e.txt}</text></svg>
      <dl><dt>${e.ok}</dt><dd>entregadas</dd><dt>${e.mal}</dt><dd>con incidencia</dd><dt>${l.length - e.ok - e.mal}</dt><dd>por cerrar</dd></dl></div>
      <div class="trozos">${ops.map(o => h`<button data-a="filtro" data-o="${o}" aria-pressed="${o === E.filtro}">${o}</button>`)}</div>
      ${v.length ? grupos(v, x => x.datos.Fecha, relativa, x => fila(x, { Entregado: 'b', Incidencia: 'r', Pendiente: 'g' }[x.datos.Estado] ?? 'a', x.datos.Referencia, [x.datos.Estado, x.datos.Cliente, x.datos.Incidencia, x.datos.Dirección, x.datos.Bultos && `${x.datos.Bultos} ${x.datos.Bultos === 1 ? 'bulto' : 'bultos'}`].filter(Boolean).join(' · '))) : [new Seguro('<br>'), vacio('Sin entregas con este filtro.', 'Logística')]}`;
  },
  Administración() {
    const l = N.de('Administración'), f = hoy(), ab = l.filter(x => x.datos.Estado !== 'Cerrado').sort((a, b) => (a.datos.Vencimiento || '9').localeCompare(b.datos.Vencimiento || '9')), ce = l.filter(x => x.datos.Estado === 'Cerrado').sort((a, b) => orden(b, a));
    const g = x => { const v = x.datos.Vencimiento; return !v ? 'Sin vencimiento' : v < f ? 'Vencido' : v <= suma(f, 7) ? 'Vence en 7 días' : 'Más adelante'; };
    const p = x => fila(x, x.datos.Estado === 'Cerrado' ? 'g' : g(x) === 'Vencido' ? 'r' : g(x) === 'Vence en 7 días' ? 'a' : 'g', x.datos.Descripción, [x.datos.Tipo, x.datos.Entidad, x.datos.Referencia].filter(Boolean).join(' · '), x.datos.Vencimiento && h`<span class="suave">${corta(x.datos.Vencimiento)}</span>`);
    return h`${cab('Administración', SEC.Administración.desc, 'avad')}${ab.length ? grupos(ab, g, k => k, p) : [new Seguro('<br>'), vacio('Nada abierto. Todo en orden.', 'Administración')]}${ce.length > 0 && h`<h2>Cerrado<small>${ce.length}</small></h2>${lista(ce.slice(0, 15), p)}`}`;
  },
  Diario() {
    const l = N.de('Diario').filter(x => enMes(x, E.mes)).sort((a, b) => orden(b, a)), p = {};
    l.forEach(x => { const k = x.datos.Proyecto || x.datos.Área || 'Otro'; p[k] = (p[k] || 0) + (Number(x.datos.Minutos) || 0); });
    const top = Object.entries(p).filter(x => x[1]).sort((a, b) => b[1] - a[1]).slice(0, 6);
    return h`${cab('Diario', SEC.Diario.desc, 'gaia')}${mes()}${top.length > 0 && h`<h2>Tu tiempo<small>${min(sum(top, x => x[1]))}</small></h2><div class="pulso">${top.map(([k, v]) => barra(k, v, top[0][1], min(v)))}</div>`}${l.length ? grupos(l, x => x.datos.Fecha, relativa, filaDiario) : [new Seguro('<br>'), vacio('Sin actividades este mes.', 'Diario')]}`;
  },
  Más() {
    return h`${cab('Más', textoFase())}<div class="puertas">${['Logística', 'Administración', 'Diario'].map(k => h`<button class="puerta" data-a="ir" data-v="${k}" data-tono="${SEC[k].tono}"><img src="/emblemas/${SEC[k].tono}.svg" alt=""><div><strong>${k}</strong><small>${SEC[k].desc}</small></div></button>`)}</div>
      <h2>Este móvil</h2><div class="panel"><div class="par"><span>Estado</span><b>${textoFase()}</b></div><div class="par"><span>Registros guardados</span><b class="num">${N.registros.size}</b></div><div class="par"><span>Cambios por enviar</span><b class="num">${N.pendientes()}</b></div>
      ${!instalada() && (esIOS ? h`<p>Para instalarla: pulsa Compartir y luego «Añadir a pantalla de inicio».</p>` : instalador && h`<button class="boton" data-a="instalar">Instalar en el móvil</button>`)}<button class="boton b" data-a="olvidar">Desconectar este móvil</button></div>
      <h2>Hablar con tus agentes</h2><div class="panel"><p>Aquí consultas y anotas. Para pedirle trabajo a GAIA o a los demás desde el móvil, escribe <code>/remote-control</code> en una sesión de Claude Code en tu PC y ábrela en la app de Claude. El PC debe estar encendido.</p></div><p class="suave" style="text-align:center;margin-top:2rem">Aesirx</p>`;
  },
};
const filaDiario = x => fila(x, x.datos.Estado === 'En curso' ? 'a' : String(x.datos.Origen || '').startsWith('Claude') ? 'g' : '', x.datos.Actividad, [x.datos.Hora, x.datos.Minutos && min(x.datos.Minutos), x.datos.Proyecto || x.datos.Área, x.datos.Resultado].filter(Boolean).join(' · '));
function efectividad(l) { const ok = l.filter(x => x.datos.Estado === 'Entregado').length, mal = l.filter(x => x.datos.Estado === 'Incidencia').length, v = ok + mal ? ok / (ok + mal) : null; return { ok, mal, v, txt: v === null ? '–' : Math.round(v * 100) + ' %' }; }

// ------------------------------------------------------------------ entrada
const esIOS = /iP(hone|ad|od)/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
const instalada = () => matchMedia('(display-mode: standalone)').matches || navigator.standalone === true;
let instalador = null, claveURL = null;
addEventListener('beforeinstallprompt', e => { e.preventDefault(); instalador = e; });
function entrada(error) {
  document.body.dataset.tono = 'gaia'; $('#barra').hidden = true;
  const ios = claveURL && esIOS && !instalada();
  $('#vista').innerHTML = h`<section class="entrada"><img src="/iconos/icono.svg" alt=""><h1>${ios ? 'Instálala en tu iPhone' : 'Conecta con tu núcleo'}</h1>
    ${ios ? h`<ol><li>Copia la clave con el botón.</li><li>Pulsa Compartir y «Añadir a pantalla de inicio».</li><li>Abre la app desde el icono y pega la clave.</li></ol><button class="boton" data-a="copiar">Copiar la clave</button><button class="boton b" data-a="aqui">Usarla solo en Safari</button>`
    : h`<p>En tu PC, ejecuta <code>nucleo.py emparejar</code> y escanea el QR con la cámara. Si ya tienes la clave, pégala aquí.</p><form data-a="emparejar"><label class="campo a"><span>Clave</span><input name="c" autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="AX1-…" value="${claveURL || ''}"></label><p class="error" role="alert">${error}</p><div class="pie"><button class="boton">Conectar</button></div></form>`}</section>`.s;
}
async function conectar(txt) {
  const c = (String(txt).match(/AX1-[\w-]{43}/) || [])[0];
  if (!N.claveValida(c)) return entrada('Esa clave está incompleta. Empieza por AX1- y tiene 47 caracteres.');
  const b = $('.entrada .boton'); if (b) { b.disabled = true; b.textContent = 'Conectando…'; }
  try { await N.emparejar(c); claveURL = null; pinta(); avisa('Conectado con tu núcleo'); } catch (e) { claveURL = c; entrada(e.message + '.'); }
}

// ------------------------------------------------------------------- pintar
function pinta() {
  if (!N.emparejado()) return entrada();
  const foco = document.activeElement?.closest?.('.anota') ? document.activeElement.value : null;
  document.body.dataset.tono = SEC[E.vista]?.tono || 'gaia';
  const v = $('#vista'), texto = v.querySelector('.anota input')?.value;
  v.innerHTML = V[E.vista]().s;
  const i = v.querySelector('.anota input'); if (i) { if (texto) i.value = texto; if (foco !== null) i.focus(); }
  if (N.estado.error?.tipo === 'clave') v.insertAdjacentHTML('afterbegin', h`<div class="panel" style="margin-bottom:1rem"><strong>Este móvil ya no tiene acceso</strong><p>La clave del núcleo cambió. Empareja de nuevo; tus cambios sin enviar se conservan.</p><button class="boton" data-a="reconectar">Emparejar de nuevo</button></div>`.s);
  const act = ['Hoy', 'Agenda', 'Finanzas'].includes(E.vista) ? E.vista : 'Más', bt = (k, i) => h`<button data-a="ir" data-v="${k}" ${k === act ? new Seguro('aria-current="page"') : ''}>${i}${k}</button>`;
  $('#barra').hidden = false;
  $('#barra').innerHTML = h`${bt('Hoy', I.hoy)}${bt('Agenda', I.agenda)}<button class="nuevo" data-a="nuevo" aria-label="Añadir">${I.nuevo}</button>${bt('Finanzas', I.finanzas)}${bt('Más', I.mas)}`.s;
}
function ir(v, empuja = true) { if (!V[v]) v = 'Hoy'; E.vista = v; E.tope = 40; E.filtro = 'Todas'; if (empuja) history.pushState({ v }, ''); pinta(); scrollTo(0, 0); }
let reloj;
function avisa(t, deshacer) {
  const a = $('#aviso'); a.innerHTML = h`<span>${t}</span>${deshacer && h`<button>Deshacer</button>`}`.s; a.classList.add('ve');
  a.querySelector('button')?.addEventListener('click', () => { deshacer(); a.classList.remove('ve'); });
  clearTimeout(reloj); reloj = setTimeout(() => a.classList.remove('ve'), deshacer ? 6000 : 2600);
}

// --------------------------------------------------------------- formularios
const dlg = $('#hoja');
let edita = null;
function abre(html, tono) { dlg.dataset.tono = tono || 'gaia'; dlg.innerHTML = html.s; if (!dlg.open) { dlg.showModal(); history.pushState({ v: E.vista, dlg: 1 }, ''); } dlg.scrollTop = 0; }
function cierra() { if (dlg.open) history.back(); }
const LARGOS = ['Notas', 'Resultado', 'Descripción', 'Actividad', 'Incidencia'];
const cabH = (t, tono) => h`<header>${tono && h`<img src="/emblemas/${tono}.svg" alt="">`}<h2 id="hoja-t">${t}</h2><button type="button" class="cierra" data-a="cierra" aria-label="Cerrar">${I.cierra}</button></header>`;
const elige = () => abre(h`<div class="hoja">${cabH('¿Qué quieres añadir?')}<div class="puertas" style="margin:0">${Object.entries(SEC).map(([k, s]) => h`<button class="puerta" data-a="nuevo" data-h="${k}" style="background:var(--capa2)"><img src="/emblemas/${s.tono}.svg" alt=""><div><strong>${s.uno}</strong><small>${s.desc}</small></div></button>`)}</div></div>`);
function campo(c, v, hoja) {
  const prin = SEC[hoja].principal === c.n, nom = c.n, ancho = prin || c.t === 'texto';
  if (c.t === 'opcion') { const vv = v && !c.v.includes(v) ? [...c.v, v] : c.v; return h`<fieldset class="campo a"><legend>${nom}</legend><div class="ops">${vv.map(o => h`<label><input type="radio" name="${c.n}" value="${o}" ${(v || c.v[0]) === o ? new Seguro('checked') : ''}><span>${o}</span></label>`)}</div></fieldset>`; }
  const req = c.o ? new Seguro('required') : '';
  if (LARGOS.includes(c.n)) return h`<label class="campo a"><span>${nom}</span><textarea name="${c.n}" rows="2" maxlength="2000" ${req}>${v}</textarea></label>`;
  const id = 'l-' + c.n, op = ['Categoría', 'Entidad', 'Cliente', 'Proyecto', 'Ruta', 'Método'].includes(c.n) && [...new Set(N.de(hoja).map(x => x.datos[c.n]).filter(Boolean))].slice(0, 60);
  const t = { fecha: 'type="date"', hora: 'type="time"', numero: 'type="text" inputmode="decimal"', importe: 'type="text" inputmode="decimal" placeholder="0,00 €"' }[c.t] || 'type="text" maxlength="500"';
  return h`<label class="campo ${ancho && 'a'}"><span>${nom}</span><input name="${c.n}" ${new Seguro(t)} ${prin && c.t === 'importe' ? new Seguro('data-g') : ''} ${req} value="${typeof v === 'number' ? String(v).replace('.', ',') : v}" autocomplete="off" ${op ? h`list="${id}"` : ''}>${op && h`<datalist id="${id}">${op.map(o => h`<option value="${o}">`)}</datalist>`}</label>`;
}
function form(hoja, x) {
  const base = { Fecha: hoja === 'Agenda' ? E.dia : hoy(), ...(hoja === 'Diario' && { Hora: ahora() }), ...(hoja === 'Finanzas' && { Tipo: 'Gasto' }) }, d = x ? x.datos : base, s = SEC[hoja];
  const peso = c => c.n === s.principal ? 0 : c.n === 'Tipo' ? 1 : LARGOS.includes(c.n) ? 5 : c.t === 'texto' ? 2 : c.t === 'opcion' ? 4 : 3;
  const cs = ESQUEMA[hoja].filter(c => c.n !== 'Origen').sort((a, b) => peso(a) - peso(b));
  edita = { hoja, uid: x?.uid || null };
  abre(h`<form class="hoja" data-a="guardar" novalidate>${cabH(s.uno, s.tono)}<div class="campos">${cs.map(c => campo(c, d[c.n], hoja))}</div><p class="error" role="alert"></p><div class="pie">${x && h`<button type="button" class="boton x" data-a="borrar">Borrar</button>`}<button class="boton">Guardar</button></div></form>`, s.tono);
}
const aNumero = t => { // 1.234,56 · 1234.56 · 62,4 €
  let s = t.replace(/[€\s]/g, ''); if (!/^\d[\d.,]*$/.test(s)) return NaN;
  if (s.includes(',')) s = s.replace(/\./g, '').replace(',', '.'); else if (/^\d{1,3}(\.\d{3})+$/.test(s)) s = s.replace(/\./g, '');
  return Math.round(Number(s) * 100) / 100;
};
async function guardar(f) {
  const { hoja, uid } = edita, x = uid && N.registros.get(uid), d = { ...(x ? x.datos : hoja === 'Diario' ? { Origen: 'Móvil' } : {}) }, mal = (n, t) => { f.querySelector('.error').textContent = t; f.elements[n]?.focus?.(); };
  for (const c of ESQUEMA[hoja]) {
    if (!f.elements[c.n]) continue;
    let v = f.elements[c.n].value.trim();
    if (!v && c.o) return mal(c.n, `Falta ${c.n.toLowerCase()}.`);
    if (v && (c.t === 'numero' || c.t === 'importe')) { v = aNumero(v); if (!Number.isFinite(v) || (c.t === 'importe' && v <= 0)) return mal(c.n, `${c.n}: escribe un número, por ejemplo 62,40.`); }
    if (v === '') delete d[c.n]; else d[c.n] = v;
  }
  await N.guardar(uid, hoja, d);
  cierra(); avisa(uid ? 'Cambios guardados' : `${SEC[hoja].uno} guardad${/^(Mov|Doc)/.test(SEC[hoja].uno) ? 'o' : 'a'}`);
}

// ------------------------------------------------------------------ acciones
const A = {
  ir: b => ir(b.dataset.v), sinc: async () => { await N.sincronizar(); avisa(textoFase()); }, cierra, mas: () => { E.tope += 60; pinta(); },
  dia: b => { E.dia = b.dataset.d; pinta(); }, sem: b => { E.dia = suma(E.dia, +b.dataset.n); pinta(); }, filtro: b => { E.filtro = b.dataset.o; pinta(); },
  mes: b => { const d = fecha(E.mes + '-01'); d.setMonth(d.getMonth() + +b.dataset.n); E.mes = iso(d).slice(0, 7); E.tope = 40; pinta(); },
  nuevo: b => b.dataset.h ? form(b.dataset.h) : SEC[E.vista] ? form(E.vista) : elige(), editar: b => { const x = N.registros.get(b.dataset.u); if (x) form(x.hoja, x); },
  hecho: b => { const x = N.registros.get(b.dataset.u); if (x) N.guardar(x.uid, x.hoja, { ...x.datos, Estado: x.datos.Estado === 'Hecho' ? 'Pendiente' : 'Hecho' }); },
  borrar: async () => { const x = N.registros.get(edita.uid), copia = { hoja: x.hoja, datos: { ...x.datos } }; await N.borrar(x.uid); cierra(); avisa('Borrado', () => N.recuperar(x.uid, copia)); },
  copiar: async b => { try { await navigator.clipboard.writeText(claveURL); b.textContent = 'Clave copiada'; } catch { prompt('Copia esta clave:', claveURL); } }, aqui: () => conectar(claveURL),
  instalar: async () => { await instalador.prompt(); instalador = null; pinta(); }, reconectar: () => entrada(),
  olvidar: () => abre(h`<div class="hoja">${cabH('¿Desconectar este móvil?')}<p>Se borran los datos de este móvil. En tu PC y en el núcleo siguen igual.${N.pendientes() > 0 && h` <b class="mal">Hay ${N.pendientes()} cambios sin enviar que se perderán.</b>`}</p><div class="pie"><button class="boton b" data-a="cierra">Cancelar</button><button class="boton" data-a="olvidarYa">Desconectar</button></div></div>`),
  olvidarYa: async () => { await N.olvidar(); cierra(); pinta(); },
};
document.addEventListener('click', e => { const b = e.target.closest('[data-a]'); if (b && b.tagName !== 'FORM') A[b.dataset.a]?.(b); else if (e.target === dlg) cierra(); });
document.addEventListener('submit', async e => {
  e.preventDefault(); const f = e.target, a = f.dataset.a;
  if (a === 'guardar') guardar(f);
  if (a === 'emparejar') conectar(f.elements.c.value);
  if (a === 'anotar') { const t = f.elements.t.value.trim(); if (!t) return; f.elements.t.value = ''; await N.guardar(null, 'Diario', { Fecha: hoy(), Hora: ahora(), Actividad: t, Área: 'Otro', Estado: 'Hecho', Origen: 'Móvil' }); avisa('Anotado en tu diario'); }
});
dlg.addEventListener('cancel', e => { e.preventDefault(); cierra(); });
addEventListener('popstate', e => { if (dlg.open) { dlg.close(); return; } if (e.state?.v && e.state.v !== E.vista) ir(e.state.v, false); });

// ------------------------------------------------------------------ arranque
let ultimoDia = hoy();
const refresca = () => { if (document.visibilityState !== 'visible') return; if (hoy() !== ultimoDia) { ultimoDia = hoy(); E.dia = ultimoDia; E.mes = ultimoDia.slice(0, 7); } N.sincronizar(); };
document.addEventListener('visibilitychange', refresca); addEventListener('online', refresca); setInterval(refresca, 60000);
const q = new URLSearchParams(location.search).get('nuevo');
claveURL = (location.hash.match(/clave=(AX1-[\w-]{43})/) || [])[1] || null;
history.replaceState({ v: 'Hoy' }, '', '/'); // la clave no se queda en el historial
try {
  await N.iniciar();
  let pend; N.alCambiar(() => { if (!pend) pend = requestAnimationFrame(() => { pend = null; pinta(); }); });
  if (claveURL && !(esIOS && !instalada())) await conectar(claveURL); else pinta();
  N.sincronizar(); if (q && SEC[q] && N.emparejado()) form(q);
} catch (e) { console.error(e); $('#vista').innerHTML = '<section class="entrada"><h1>No puedo abrir los datos</h1><p>Comprueba que no estás en modo privado y vuelve a entrar.</p></section>'; }
if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(() => {});
