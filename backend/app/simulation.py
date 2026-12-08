"""Respuestas simuladas (sin IA ni coste) para probar la app y la interfaz de punta a punta."""
from __future__ import annotations

import random
import unicodedata

KEYWORDS = {
    "finanzas": ["precio", "cobro", "suscripcion", "ingreso", "coste", "dinero", "rentab", "presupuesto", "€", "$"],
    "marketing": ["marketing", "redes", "tiktok", "instagram", "lanzamiento", "usuarios", "marca", "publicidad", "anuncio"],
    "programacion": ["codigo", "app", "servidor", "bug", "arquitectura", "api", "desarroll", "backend", "android"],
    "legal": ["legal", "rgpd", "gdpr", "terminos", "licencia", "contrato", "impuesto", "ley"],
    "seguridad": ["seguridad", "hack", "vulnerab", "contraseña", "cifrado", "ataque", "privacidad"],
    "producto": ["diseño", "ux", "funcionalidad", "pantalla", "interfaz", "roadmap", "mvp"],
    "datos": ["metrica", "dato", "analitica", "kpi", "experimento", "a/b"],
    "soporte": ["cliente", "soporte", "reseña", "queja", "comunidad", "retencion"],
    "administracion": ["proceso", "organiz", "proveedor", "tiempo", "gestion", "herramienta"],
}

ANGLES = {
    "analista": ("Plan basado en datos", "Comparar con referencias del mercado y validar con una prueba medible antes de decidir."),
    "estratega": ("Plan por fases", "Empezar con una versión mínima, medir dos o tres semanas y escalar solo lo que funcione."),
    "disruptivo": ("Camino alternativo", "Hacer justo lo contrario de lo habitual y convertir esa diferencia en el argumento principal."),
}


def _n(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


def best_dept(text: str, departments):
    t = _n(text)
    scored = sorted(departments, key=lambda d: -sum(t.count(k) for k in KEYWORDS.get(d.slug, [])))
    return scored[0]


def route(text: str, departments, maxd: int) -> dict:
    d = best_dept(text, departments)
    return {"departamentos": [d.slug], "motivo": f"(Simulación) El desafío encaja sobre todo con {d.name}."}


def proposal(title: str, dept, agent) -> dict:
    base_title, idea = ANGLES.get(agent.archetype, ANGLES["estratega"])
    other = random.choice([d for d in ["legal", "seguridad", "finanzas", "marketing"] if d != dept.slug])
    return {
        "titulo": f"{base_title} de {agent.name}",
        "resumen": f"(Simulación) Desde {dept.name}, {agent.name} propone: {idea}",
        "propuesta": (
            f"## Enfoque\n{idea}\n\n## Pasos\n1. Definir el objetivo concreto de «{title}».\n"
            "2. Preparar la primera versión en una semana.\n3. Medir resultados y decidir si seguir.\n\n"
            "_Esta es una respuesta simulada para probar la interfaz. Activa un modelo real en RRHH para análisis de verdad._"
        ),
        "pros": ["Rápido de probar", "Bajo coste inicial"] if agent.archetype != "disruptivo" else ["Diferenciación clara", "Potencial viral"],
        "contras": ["Necesita datos reales", "Resultados a medio plazo"] if agent.archetype != "disruptivo" else ["Más arriesgado", "Puede no entenderse"],
        "riesgos": ["Supuestos sin validar"],
        "confianza": random.randint(45, 85),
        "solicitudes": [{"departamento": other, "pregunta": f"¿Qué implicaciones tiene «{title}» para vuestro área?",
                         "motivo": "Puede condicionar la propuesta", "prioridad": random.choice(["alta", "media", "baja"])}]
        if random.random() < 0.5 else [],
    }


def debate(agent, own_pid: int, labels: dict, proposals, turn: int = 0, rnd: int = 1) -> dict:
    criticas = []
    others = [(a, pid, d) for a, pid, d in proposals if pid != own_pid]
    for _, pid, d in others:
        criticas.append({"propuesta": labels[pid], "puntuacion": random.randint(4, 9),
                         "comentario": f"«{d.get('titulo')}» tiene puntos fuertes, pero le faltan datos que lo respalden."})
    target = others[(turn + rnd) % len(others)][0] if others else agent
    kind = ["critica", "pregunta", "mezcla", "apoyo", "replica"][(turn + rnd) % 5]
    frases = {
        "critica": f"{target.name}, no me convence tu enfoque: asume que los usuarios pagarán sin haberlo probado.",
        "pregunta": f"{target.name}, ¿cómo mediríamos en dos semanas si tu idea funciona?",
        "mezcla": f"{target.name}, ¿y si juntamos tu primer paso con mi experimento? Saldría más barato.",
        "apoyo": f"Tengo que reconocerlo, {target.name}: tu propuesta es la más realista de las tres.",
        "replica": f"{target.name}, entiendo la crítica, pero mi propuesta ya contempla ese riesgo en el paso 2.",
    }
    pref = random.choice(list(labels.values()))
    return {"mensaje": "(Simulación) " + frases[kind] + " Aun así, creo que deberíamos validar antes de gastar.",
            "responde_a": target.name, "tipo": kind, "criticas": criticas,
            "autocritica": "Mi propuesta depende de supuestos que no he validado.", "preferida": pref,
            "cambia_de_opinion": kind == "apoyo"}


def moderation(labels: dict, proposals, peer_scores: dict) -> dict:
    ranking = []
    for _, pid, d in proposals:
        ranking.append({
            "propuesta": labels[pid], "puntuacion": round(random.uniform(5, 9), 1),
            "razon": f"(Simulación) Equilibrio razonable para «{d.get('titulo')}».",
            "criterios": {k: random.randint(3, 10) for k in ["viabilidad", "coste", "impacto", "riesgo", "originalidad"]},
        })
    return {"ranking": ranking,
            "sintesis": "(Simulación) Los tres caminos son complementarios: uno prioriza datos, otro la ejecución por fases y otro la diferenciación.",
            "recomendacion": "(Simulación) Combinar el plan por fases con un experimento pequeño del camino alternativo.",
            "proximos_pasos": ["Definir la métrica de éxito", "Probar durante dos semanas", "Volver a plantear el desafío con los datos"]}
