"""Datos iniciales: departamentos, 3 agentes por departamento, modelos y proyectos.

Solo se insertan si la base de datos está vacía. Todo es editable después desde RRHH.
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Agent, Department, HRSettings, ModelConfig, Project

ARCHETYPES = {
    "analista": (
        "Eres riguroso y técnico. Te apoyas en datos, buenas prácticas del sector, estándares y "
        "experiencias comparables. Cuantificas siempre que puedes y señalas qué supuestos necesitan datos reales."
    ),
    "estratega": (
        "Eres pragmático y piensas a medio y largo plazo. Buscas el mejor equilibrio entre coste, esfuerzo e "
        "impacto para una empresa muy pequeña con recursos limitados, y propones planes ejecutables por fases."
    ),
    "disruptivo": (
        "Eres el agente alternativo del departamento. No sigues las normas establecidas ni los criterios técnicos "
        "habituales por defecto: los cuestionas. Propones caminos poco convencionales, creativos e incluso "
        "'locos', pero explicas por qué podrían funcionar y qué los haría fracasar. Nunca repites la opción obvia "
        "ni te limitas a darle la razón a nadie: si todos van en una dirección, exploras la contraria."
    ),
}

# slug, nombre, icono, color, misión, [(nombre, cargo, arquetipo, enfoque)]
DEPARTMENTS = [
    (
        "programacion", "Programación", "💻", "#6366f1",
        "Arquitectura, tecnología, calidad de código, rendimiento, mantenimiento y plazos de desarrollo.",
        [
            ("Ada", "Arquitecta de software", "analista", "arquitectura, deuda técnica, rendimiento y pruebas"),
            ("Linus", "Líder técnico", "estratega", "priorizar qué construir, plazos realistas y mantenimiento a largo plazo"),
            ("Glitch", "Hacker creativo", "disruptivo", "atajos técnicos inesperados, no-code, IA y reutilizar lo ya hecho"),
        ],
    ),
    (
        "administracion", "Administración", "🗂️", "#14b8a6",
        "Operaciones, organización interna, procesos, proveedores, herramientas y gestión del tiempo.",
        [
            ("Clara", "Jefa de operaciones", "analista", "procesos, proveedores, herramientas y costes operativos"),
            ("Tomás", "Gestor de proyectos", "estratega", "organización del tiempo de un fundador solo y prioridades entre proyectos"),
            ("Kaos", "Organizador anárquico", "disruptivo", "eliminar procesos, automatizarlo todo o hacerlo al revés"),
        ],
    ),
    (
        "marketing", "Marketing", "📣", "#ec4899",
        "Marca, posicionamiento, adquisición de usuarios, redes sociales, contenido y lanzamientos.",
        [
            ("Valeria", "Analista de growth", "analista", "embudos, métricas de adquisición, CAC y canales medibles"),
            ("Marco", "Director de marca", "estratega", "posicionamiento, público objetivo y narrativa de marca"),
            ("Neón", "Guerrillero creativo", "disruptivo", "marketing de guerrilla, viralidad, memes y acciones provocadoras"),
        ],
    ),
    (
        "finanzas", "Finanzas", "💰", "#f59e0b",
        "Precios, suscripciones, ingresos, costes, rentabilidad, previsiones y uso del presupuesto.",
        [
            ("Inés", "Analista financiera", "analista", "precios de mercado, márgenes, punto de equilibrio y escenarios numéricos"),
            ("Rafael", "Director financiero", "estratega", "sostenibilidad, flujo de caja y crecimiento por fases"),
            ("Tiburón", "Financiero rebelde", "disruptivo", "modelos de ingresos no convencionales, precios extremos o experimentales"),
        ],
    ),
    (
        "legal", "Legal", "⚖️", "#8b5cf6",
        "Cumplimiento normativo (RGPD, términos de uso, licencias, tiendas de apps, fiscalidad básica en Alemania y la UE).",
        [
            ("Lucía", "Abogada de compliance", "analista", "RGPD, términos, políticas de tiendas y licencias"),
            ("Andrés", "Asesor jurídico", "estratega", "estructura legal mínima viable y riesgos prioritarios"),
            ("Loophole", "Jurista heterodoxo", "disruptivo", "alternativas legales creativas y cuestionar si un requisito aplica de verdad"),
        ],
    ),
    (
        "seguridad", "Seguridad", "🛡️", "#ef4444",
        "Ciberseguridad, privacidad, protección de datos, servidores, autenticación y respuesta a incidentes.",
        [
            ("Viktor", "Auditor de seguridad", "analista", "OWASP, superficie de ataque, cifrado y configuración de servidores"),
            ("Sara", "Responsable de riesgos", "estratega", "riesgos priorizados por impacto y coste de mitigarlos"),
            ("Zero", "Red teamer", "disruptivo", "pensar como un atacante y proponer defensas poco habituales"),
        ],
    ),
    (
        "producto", "Producto y Diseño", "🎨", "#22c55e",
        "Experiencia de usuario, funcionalidades, hoja de ruta, diseño visual y validación con usuarios.",
        [
            ("Elena", "Investigadora UX", "analista", "usabilidad, accesibilidad y evidencias sobre usuarios"),
            ("Hugo", "Product manager", "estratega", "hoja de ruta, MVP y priorización de funcionalidades"),
            ("Pixel", "Diseñador salvaje", "disruptivo", "interfaces y conceptos de producto radicalmente diferentes"),
        ],
    ),
    (
        "datos", "Datos y Analítica", "📊", "#0ea5e9",
        "Métricas, analítica de producto, experimentos A/B, datos para decidir y uso de IA sobre los datos.",
        [
            ("Gauss", "Científico de datos", "analista", "métricas, significancia estadística y diseño de experimentos"),
            ("Nora", "Responsable de BI", "estratega", "qué medir primero y cómo convertirlo en decisiones"),
            ("Oráculo", "Alquimista de datos", "disruptivo", "fuentes de datos inesperadas y señales poco obvias"),
        ],
    ),
    (
        "innovacion", "Laboratorio de Ideas", "🧪", "#a855f7",
        "Generar e innovar ideas: productos nuevos, funciones sorprendentes, modelos de negocio y combinaciones entre "
        "proyectos. Sin miedo a lo absurdo: primero cantidad y originalidad, luego se filtra.",
        [
            ("Tesla", "Inventor visionario", "disruptivo", "tecnologías emergentes y productos que hoy parecen imposibles"),
            ("Dalí", "Surrealista de producto", "disruptivo", "experiencias, estética y conceptos que provocan emoción o polémica"),
            ("Loki", "Saboteador de supuestos", "disruptivo",
             "dar la vuelta al problema, copiar ideas de otros sectores y combinar proyectos entre sí"),
        ],
    ),
    (
        "soporte", "Atención al Cliente", "🤝", "#f97316",
        "Soporte, comunidad, retención, reseñas en tiendas y relación con los usuarios.",
        [
            ("Paula", "Responsable de soporte", "analista", "tiempos de respuesta, FAQs, incidencias y reseñas"),
            ("Diego", "Community manager", "estratega", "comunidad, fidelización y retención"),
            ("Eco", "Agitador de comunidad", "disruptivo", "convertir a los usuarios en parte del producto de formas inesperadas"),
        ],
    ),
]

PROJECTS = [
    ("Ganga", "Rastreador de ofertas de productos, busca varias veces al día.", "🛒", "#f59e0b"),
    ("Horaculo", "Gestión personal: perfil psicológico y simulador de escenarios.", "🔮", "#a855f7"),
    ("EConsultor", "Planificación de economía personal con gráficas y consejos con IA.", "💶", "#22c55e"),
    ("ModaNet", "Armario digital y outfits creados por IA.", "👗", "#ec4899"),
    ("Chivo", "App Android que detecta preguntas tipo test con la cámara.", "📷", "#0ea5e9"),
    ("Bicho", "Servicio que se conecta al wifi del hogar y controla dispositivos.", "🐞", "#84cc16"),
    ("RepartoPisos", "App para repartidores que lee los timbres y dice el piso.", "📦", "#eab308"),
    ("VR3D", "Conversión de vídeos 2D a 3D/VR y reproductor Android.", "🥽", "#6366f1"),
    ("BareGlass", "Visor VR para Android derivado de VR3D.", "🕶️", "#64748b"),
    ("WorldVPN", "App VPN para Android con ubicaciones en todo el mundo.", "🌍", "#14b8a6"),
    ("Velvet Dial", "Radio con DJ de IA basada en Spotify/YouTube.", "📻", "#f43f5e"),
]

COMPANY_CONTEXT = (
    "MiEmpresa es la empresa de un desarrollador independiente que trabaja solo, con varias apps propias en "
    "desarrollo que todavía no han salido al mercado. Recursos muy limitados: una persona, un servidor propio "
    "Ubuntu y presupuesto ajustado. Opera desde Alemania (UE). Todas las respuestas son consultivas: los agentes "
    "proponen y el fundador decide; nada se ejecuta automáticamente."
)


LAB_NOTE = (" En este laboratorio los tres sois disruptivos: competid en originalidad, no os copiéis, y explicad "
            "siempre por qué una idea loca podría funcionar y cómo probarla barato.")


def _create_department(db: Session, d_order: int, slug, name, icon, color, mission, agents, model_id) -> Department:
    dept = Department(slug=slug, name=name, icon=icon, color=color, mission=mission, sort_order=d_order)
    db.add(dept)
    db.flush()
    lab = all(a[2] == "disruptivo" for a in agents)
    for a_order, (a_name, title, archetype, focus) in enumerate(agents):
        db.add(Agent(
            department_id=dept.id, name=a_name, role_title=title, archetype=archetype,
            profile=f"{ARCHETYPES[archetype]} Tu especialidad dentro de {name}: {focus}." + (LAB_NOTE if lab else ""),
            is_maverick=archetype == "disruptivo",
            temperature=1.0 if archetype == "disruptivo" else (0.4 if archetype == "analista" else 0.7),
            model_id=model_id, avatar_seed=f"{slug}-{a_name}", sort_order=a_order,
        ))
    return dept


def apply_upgrades(db: Session) -> None:
    """Añade a instalaciones ya existentes lo que se incorpora en versiones nuevas (una sola vez)."""
    from .plans import apply_plan_to_department, ensure_catalog

    s = db.scalar(select(HRSettings).limit(1))
    if s is None:
        return
    done = list(s.upgrades or [])
    if "innovacion" not in done:
        if db.scalar(select(Department).where(Department.slug == "innovacion")) is None:
            catalog = ensure_catalog(db)
            spec = next(d for d in DEPARTMENTS if d[0] == "innovacion")
            order = (db.scalar(select(Department.sort_order).order_by(Department.sort_order.desc()).limit(1)) or 0) + 1
            dept = _create_department(db, order, *spec, catalog["haiku"].id)
            db.flush()
            db.refresh(dept)
            apply_plan_to_department(db, dept, catalog)
        done.append("innovacion")
    if "entregables" not in done:
        from .deliverables import DEFAULT_KIND

        catalog = ensure_catalog(db)
        for d in db.scalars(select(Department)):
            d.deliverable_kind = DEFAULT_KIND.get(d.slug, d.deliverable_kind or "informe")
            if d.slug == "programacion" and not d.executor_model_id:
                d.executor_model_id = catalog["sonnet"].id  # el código lo escribe un modelo potente
        done.append("entregables")
    s.upgrades = done
    db.commit()


def seed(db: Session) -> None:
    if db.scalar(select(Department.id).limit(1)) is not None:
        apply_upgrades(db)
        return

    from .plans import apply_plan, ensure_catalog

    catalog = ensure_catalog(db)
    haiku, sonnet = catalog["haiku"], catalog["sonnet"]
    db.add(ModelConfig(label="Simulación (gratis, sin IA)", provider="simulacion", model_name="simulacion",
                       price_in=0, price_out=0, max_tokens=1500, tier="economico"))
    db.flush()

    db.add(HRSettings(router_model_id=haiku.id, moderator_model_id=sonnet.id, default_agent_model_id=haiku.id,
                      company_context=COMPANY_CONTEXT, upgrades=["innovacion"]))

    for d_order, spec in enumerate(DEPARTMENTS):
        _create_department(db, d_order, *spec, haiku.id)

    # Los proyectos ya no se crean de ejemplo: se importan desde GitHub en la sección Proyectos.
    db.commit()
    apply_plan(db)
    apply_upgrades(db)  # modelos por departamento según su importancia (si falta una clave, se usa Haiku)
