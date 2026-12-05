import { CalendarDays, Scissors } from 'lucide-react';

const CONTENT = {
  editor: {
    icon: Scissors, title: 'Editor', phase: 'Fase 2',
    intro: 'Un editor sencillo para retocar cada clip sin salir de ClipForge.',
    items: [
      'Ajustar el inicio y el final arrastrando sobre la línea de tiempo',
      'Corregir palabras de los subtítulos y cambiar su posición',
      'Reencuadrar a mano cuando el seguimiento automático falle',
      'Añadir título superpuesto, logo y barra de progreso',
    ],
  },
  calendario: {
    icon: CalendarDays, title: 'Calendario', phase: 'Fase 3',
    intro: 'Planifica cuándo publicar cada clip aprobado.',
    items: [
      'Vista semanal y mensual de tus publicaciones',
      'Arrastrar clips aprobados a un día y una hora',
      'Recordatorios para apuntar las visitas a los pocos días',
      'Sugerencia de huecos según lo que mejor te ha funcionado',
    ],
  },
};

export default function Soon({ kind }) {
  const c = CONTENT[kind];
  const Icon = c.icon;
  return (
    <div className="page narrow">
      <div className="card soon-card">
        <div className="empty-icon"><Icon size={30} /></div>
        <span className="soon-badge">Próximamente · {c.phase}</span>
        <h1 className="page-title">{c.title}</h1>
        <p className="muted">{c.intro}</p>
        <ul className="soon-list">{c.items.map((i) => <li key={i}>{i}</li>)}</ul>
      </div>
    </div>
  );
}
