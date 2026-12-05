// Static sample data used when the local server is unreachable (demo mode).
// No external images or videos: thumbnails are CSS gradients (clip.demo_gradient).

export const options = {
  durations: {
    auto: { min: 15, max: 90 }, corto: { min: 10, max: 30 }, medio: { min: 30, max: 60 },
    largo: { min: 60, max: 90 }, extra: { min: 90, max: 180 },
  },
  styles: { impacto: 'Impacto', neon: 'Neón', karaoke: 'Karaoke', caja: 'Caja', minimal: 'Minimal', ninguno: 'Sin subtítulos' },
  discard_reasons: {
    gancho: 'Gancho flojo', contexto: 'No se entiende solo', valor: 'Aburrido o poco valor',
    tema: 'El tema no me interesa', largo: 'Demasiado largo', corto: 'Demasiado corto',
    calidad: 'Mala calidad de audio o imagen', otro: 'Otro motivo',
  },
  layouts: {
    auto: 'Automático', follow: 'Una persona', split: 'Dos personas',
    screencam: 'Pantalla + cámara', fit: 'Encajar completo',
  },
  aspects: ['9:16', '1:1', '16:9'],
};

const GRADIENTS = [
  'linear-gradient(160deg,#ff7a45 0%,#7a1f5c 55%,#1b1030 100%)',
  'linear-gradient(170deg,#2be3c4 0%,#145a7a 50%,#0c1424 100%)',
  'linear-gradient(150deg,#c6ff3d 0%,#3a7d2c 45%,#0f1a12 100%)',
  'linear-gradient(165deg,#ffd23d 0%,#c2452d 55%,#2a0f12 100%)',
  'linear-gradient(155deg,#7aa2ff 0%,#3b2f8f 50%,#0e0c22 100%)',
  'linear-gradient(175deg,#ff5f8f 0%,#5b2a86 55%,#120a1e 100%)',
  'linear-gradient(160deg,#9cf0ff 0%,#2f6f8f 50%,#0b1720 100%)',
];

let n = 0;
function clip(projectId, d) {
  const i = n++;
  const dur = d.end - d.start;
  return {
    id: `demo-clip-${i + 1}`, project_id: projectId,
    start: d.start, end: d.end, duration: dur,
    hook_start: d.start, hook_end: d.start + 3.5,
    score: d.score, scores: d.scores,
    explanations: d.explanations,
    context_note: d.context_note || '',
    title: d.title, description: d.description, hashtags: d.hashtags,
    text: d.text, keywords: d.keywords || [], layout: d.layout || 'auto',
    exports: {}, status: d.status || 'nuevo', discard_reason: d.discard_reason || null,
    views: d.views || [], demo_gradient: GRADIENTS[i % GRADIENTS.length],
  };
}

const ex = (g, f, v, t, a = '') => ({ gancho: g, fluidez: f, valor: v, tendencia: t, aprendizaje: a });

const podcastClips = [
  clip('demo-1', {
    start: 312, end: 358, score: 91, scores: { gancho: 95, fluidez: 88, valor: 92, tendencia: 84 },
    title: 'El error que casi hunde mi primera empresa',
    description: 'Contratar rápido y despedir tarde: la lección que me costó 40.000 € y dos años de sueño.',
    hashtags: ['#emprendimiento', '#negocios', '#errores', '#startup'],
    text: 'Te voy a contar el error que casi hunde mi primera empresa. Contraté a cinco personas en un mes porque creía que crecer era eso, contratar. Y en realidad lo que hice fue multiplicar los problemas. Tardé un año en darme cuenta y otro en arreglarlo.',
    explanations: ex(
      'Empieza con una promesa clara y personal en la primera frase («el error que casi hunde…»).',
      'Habla seguido, sin muletillas largas ni silencios; las frases cierran bien.',
      'Deja una enseñanza concreta y aplicable: no escalar el equipo antes que el proceso.',
      'Los relatos de fracaso emprendedor funcionan bien en formato corto.',
      'Se parece a clips que aprobaste antes con historias personales.'),
    views: [{ platform: 'TikTok', views: 48200, date: '2026-11-12' }, { platform: 'Instagram Reels', views: 9100, date: '2026-11-13' }],
    status: 'aprobado',
  }),
  clip('demo-1', {
    start: 1490, end: 1544, score: 84, scores: { gancho: 86, fluidez: 80, valor: 88, tendencia: 79 },
    title: 'Por qué nadie te dice la verdad sobre facturar 10.000 € al mes',
    description: 'Facturar no es ganar. Desgranamos gastos, impuestos y lo que realmente queda.',
    hashtags: ['#finanzas', '#autonomos', '#dinero'],
    text: 'Todo el mundo presume de facturar diez mil euros al mes, pero nadie te enseña la otra columna. Quita IVA, quita IRPF, quita la cuota, quita herramientas… y de repente son tres mil y pico. Que está bien, pero no es lo que te venden.',
    explanations: ex(
      'Pregunta provocadora con cifra concreta: genera curiosidad inmediata.',
      'Ritmo ágil con una enumeración que mantiene la atención.',
      'Desmonta un mito con números fáciles de entender.',
      'Temas de dinero y autónomos tienen buena tracción en España.'),
    context_note: 'Se añadió la frase anterior para que se entienda a qué cifra se refiere.',
    views: [{ platform: 'YouTube Shorts', views: 12500, date: '2026-11-15' }],
  }),
  clip('demo-1', {
    start: 2210, end: 2281, score: 76, scores: { gancho: 70, fluidez: 82, valor: 80, tendencia: 68 },
    title: 'La regla de los 3 clientes antes de dejar tu trabajo',
    description: 'Una regla simple para saber si tu proyecto está listo para que te lances.',
    hashtags: ['#emprender', '#trabajo', '#consejos'],
    text: 'Mi regla es muy sencilla: no dejes tu trabajo hasta tener tres clientes que te paguen de forma recurrente. No uno, que puede ser casualidad. Tres. Con tres ya hay un patrón y puedes empezar a planificar.',
    explanations: ex(
      'El gancho es correcto pero tarda unos segundos en llegar a la idea.',
      'Muy buena dicción y estructura de principio a fin.',
      'Regla memorable y fácil de aplicar.',
      'Consejos de carrera rinden de forma estable, sin picos.'),
    views: [{ platform: 'TikTok', views: 6100, date: '2026-11-20' }],
  }),
  clip('demo-1', {
    start: 3020, end: 3104, score: 58, scores: { gancho: 48, fluidez: 66, valor: 62, tendencia: 55 },
    title: 'Así negocié mi primer contrato grande',
    description: 'Lo que aprendí de sentarme frente a un cliente diez veces más grande que yo.',
    hashtags: ['#negociacion', '#ventas'],
    text: 'Bueno, eh, esto fue hace ya unos años. Teníamos una reunión con una empresa enorme y yo iba con la idea de bajar el precio. Y mi socio me dijo: ni se te ocurra. Y tenía razón, al final cerramos al precio original.',
    explanations: ex(
      'Arranca con muletillas («bueno, eh…») antes de entrar en materia.',
      'Algunas pausas largas en la mitad del fragmento.',
      'La moraleja llega al final y es interesante.',
      'Historias de negociación tienen interés medio.',
      'Penalizado: descartaste clips con arranques lentos por «Gancho flojo».'),
  }),
];

const vlogClips = [
  clip('demo-2', {
    start: 145, end: 178, score: 88, scores: { gancho: 92, fluidez: 85, valor: 84, tendencia: 88 },
    title: 'El mirador de Lisboa que no sale en ninguna guía',
    description: 'Sin colas, sin turistas y con la mejor puesta de sol de la ciudad.',
    hashtags: ['#lisboa', '#viajes', '#portugal', '#travel'],
    text: 'Este mirador no sale en ninguna guía y no entiendo por qué. Mira esto. Sin colas, sin nadie, y el sol cayendo justo sobre el puente. Si vienes a Lisboa, apúntatelo.',
    explanations: ex(
      'Promesa de secreto local en la primera frase: muy efectivo.',
      'Narración fluida acompañada de la imagen.',
      'Información útil y concreta para quien viaje.',
      'Contenido de viajes con «sitios secretos» suele tener mucho alcance.'),
    views: [{ platform: 'TikTok', views: 31000, date: '2026-11-22' }],
    layout: 'follow',
  }),
  clip('demo-2', {
    start: 602, end: 668, score: 69, scores: { gancho: 72, fluidez: 64, valor: 74, tendencia: 66 },
    title: 'Cuánto cuesta de verdad una semana en Lisboa',
    description: 'Alojamiento, comida y transporte: el presupuesto real, sin trampas.',
    hashtags: ['#lisboa', '#presupuesto', '#viajarbarato'],
    text: 'Vale, hagamos cuentas. El piso nos salió a sesenta euros la noche entre dos. Comer, unos quince por cabeza si no vas a sitios turísticos. Y el abono de transporte, nada, seis euros al día.',
    explanations: ex(
      'Buen arranque con una pregunta que todo el mundo se hace.',
      'Algo de ruido de calle en algunos tramos.',
      'Cifras concretas que aportan valor práctico.',
      'Los presupuestos de viaje funcionan, pero hay mucha competencia.'),
    views: [{ platform: 'Instagram Reels', views: 3400, date: '2026-11-25' }],
  }),
  clip('demo-2', {
    start: 905, end: 1012, score: 47, scores: { gancho: 38, fluidez: 55, valor: 50, tendencia: 46 },
    title: 'Pastel de nata: probé cinco y este es el mejor',
    description: 'Ranking rápido de pastelerías.',
    hashtags: ['#pasteldenata', '#comida'],
    text: 'Y aquí estamos en la tercera pastelería, a ver qué tal. Pues… está bien, está bien. Un poco más tostado que el anterior. Vamos a la siguiente.',
    explanations: ex(
      'Empieza a mitad de la historia, sin presentar el reto.',
      'Muchos cortes y frases sin terminar.',
      'El veredicto final queda fuera del fragmento.',
      'El tema es popular, pero el clip no lo aprovecha.'),
    status: 'descartado', discard_reason: 'gancho',
  }),
];

const projects = [
  {
    id: 'demo-1', name: 'Podcast «Emprender sin humo» · Ep. 42', status: 'listo', progress: 1, message: 'Listo',
    error: null, duration: 3725, width: 1920, height: 1080, created: '2026-11-10T18:24:00',
    settings: {
      language: 'es', duration: 'auto', video_type: 'podcast', keywords: 'emprender, dinero', hook: true,
      caption_style: 'impacto', layout: 'split', learning: { count: 3, reasons: { gancho: 2, largo: 1 }, ai: 'qwen2.5:7b (local)' },
    },
    transcript_info: { language: 'es', device: 'cuda', seconds: 94, words: 10840 },
    video_url: null, clips: podcastClips,
  },
  {
    id: 'demo-2', name: 'Vlog · Una semana en Lisboa', status: 'listo', progress: 1, message: 'Listo',
    error: null, duration: 1124, width: 3840, height: 2160, created: '2026-11-21T10:05:00',
    settings: {
      language: 'auto', duration: 'medio', video_type: 'vlog', keywords: 'lisboa, viajes', hook: false,
      caption_style: 'neon', layout: 'follow', learning: { count: 4, reasons: { gancho: 2, contexto: 1, largo: 1 }, ai: null },
    },
    transcript_info: { language: 'es', device: 'cpu', seconds: 212, words: 2930 },
    video_url: null, clips: vlogClips,
  },
];

export function projectList() {
  return projects.map(({ clips, ...p }) => ({ ...p, clip_count: clips.length, thumb: null, demo_gradient: clips[0]?.demo_gradient }));
}

export function getProject(id) {
  const p = projects.find((x) => x.id === id);
  if (!p) throw new Error('Proyecto no encontrado en los datos de demostración');
  return p;
}

export function insights() {
  const all = projects.flatMap((p) => p.clips);
  const points = all
    .filter((c) => c.views.length)
    .map((c) => ({ id: c.id, title: c.title, score: c.score, views: c.views.reduce((a, v) => a + v.views, 0) }));
  const xs = points.map((p) => p.score), ys = points.map((p) => Math.log10(p.views + 1));
  const mean = (a) => a.reduce((s, v) => s + v, 0) / a.length;
  const mx = mean(xs), my = mean(ys);
  let num = 0, dx = 0, dy = 0;
  xs.forEach((x, i) => { num += (x - mx) * (ys[i] - my); dx += (x - mx) ** 2; dy += (ys[i] - my) ** 2; });
  const correlation = points.length >= 3 ? Math.round((num / Math.sqrt(dx * dy)) * 100) / 100 : null;
  return { points, correlation, discards: { gancho: 3, contexto: 2, largo: 1, valor: 1 } };
}
