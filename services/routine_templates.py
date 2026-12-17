"""Plantillas de rutina listas para asignar a un socio.

Cada ejercicio se busca por nombre en el catálogo global (seed_exercises.py). Si un nombre no existe
(el admin lo borró o lo renombró), ese ejercicio se saltea y la plantilla sigue sirviendo.
Formato de cada renglón: (nombre del ejercicio, series, repeticiones, descanso en segundos).
"""
from models.enums import DiaSemanaEnum as Dia

TEMPLATES: list[dict] = [
    {
        "id": "full-body-3",
        "name": "Full body 3 días",
        "description": "Todo el cuerpo en cada sesión, con los básicos. Ideal para empezar.",
        "level": "Principiante",
        "days": {
            Dia.LUNES: [("Sentadilla con barra", 3, "10", 90), ("Press de banca con barra", 3, "10", 90),
                        ("Remo con mancuerna", 3, "12", 75), ("Press con mancuernas", 3, "12", 75),
                        ("Plancha", 3, "30 s", 45)],
            Dia.MIERCOLES: [("Prensa 45 grados", 3, "12", 90), ("Jalón al pecho", 3, "12", 75),
                            ("Press inclinado con mancuernas", 3, "12", 75), ("Curl femoral", 3, "12", 60),
                            ("Crunch", 3, "15", 45)],
            Dia.VIERNES: [("Peso muerto convencional", 3, "8", 120), ("Fondos en banco", 3, "12", 60),
                          ("Remo en máquina", 3, "12", 75), ("Zancadas con mancuernas", 3, "10", 75),
                          ("Elevación de piernas", 3, "12", 45)],
        },
    },
    {
        "id": "torso-pierna-4",
        "name": "Torso / pierna 4 días",
        "description": "Dos días de torso y dos de pierna, alternados. Para quien ya entrena seguido.",
        "level": "Intermedio",
        "days": {
            Dia.LUNES: [("Press de banca con barra", 4, "8", 120), ("Remo con barra", 4, "8", 120),
                        ("Press militar con barra", 3, "10", 90), ("Jalón al pecho", 3, "10", 75),
                        ("Curl con barra", 3, "12", 60), ("Extensión en polea", 3, "12", 60)],
            Dia.MARTES: [("Sentadilla con barra", 4, "8", 120), ("Curl femoral", 3, "10", 75),
                         ("Prensa 45 grados", 3, "12", 90), ("Elevación de gemelos", 4, "15", 45),
                         ("Plancha", 3, "40 s", 45)],
            Dia.JUEVES: [("Press inclinado con mancuernas", 4, "10", 90), ("Remo con mancuerna", 4, "10", 75),
                         ("Elevaciones laterales", 3, "15", 60), ("Dominadas", 3, "8", 90),
                         ("Curl martillo", 3, "12", 60), ("Press francés", 3, "12", 60)],
            Dia.VIERNES: [("Peso muerto convencional", 4, "6", 150), ("Hip thrust", 3, "10", 90),
                          ("Zancadas con mancuernas", 3, "12", 75), ("Extensión de cuádriceps", 3, "12", 60),
                          ("Crunch", 3, "15", 45)],
        },
    },
    {
        "id": "push-pull-legs-3",
        "name": "Empuje / tirón / piernas",
        "description": "Un día para empujar (pecho, hombro, tríceps), uno para tirar (espalda, bíceps) y uno de piernas.",
        "level": "Intermedio",
        "days": {
            Dia.LUNES: [("Press de banca con barra", 4, "8", 120), ("Press militar con barra", 3, "10", 90),
                        ("Press inclinado con mancuernas", 3, "10", 90), ("Elevaciones laterales", 3, "15", 60),
                        ("Fondos en paralelas", 3, "10", 75), ("Extensión sobre la cabeza", 3, "12", 60)],
            Dia.MIERCOLES: [("Dominadas", 4, "8", 120), ("Remo con barra", 4, "8", 120),
                            ("Remo en máquina", 3, "12", 75), ("Face pull", 3, "15", 60),
                            ("Curl con barra", 3, "10", 60), ("Curl martillo", 3, "12", 60)],
            Dia.VIERNES: [("Sentadilla con barra", 4, "8", 120), ("Prensa 45 grados", 3, "12", 90),
                          ("Curl femoral", 3, "12", 75), ("Extensión de cuádriceps", 3, "12", 60),
                          ("Elevación de gemelos", 4, "15", 45)],
        },
    },
    {
        "id": "gluteos-piernas-3",
        "name": "Glúteos y piernas 3 días",
        "description": "Foco en glúteos y tren inferior, con un poco de tren superior y abdomen.",
        "level": "Intermedio",
        "days": {
            Dia.LUNES: [("Hip thrust", 4, "10", 90), ("Sentadilla búlgara", 3, "10", 75),
                        ("Abducción en máquina", 3, "15", 60), ("Patada de glúteo", 3, "15", 45),
                        ("Plancha", 3, "40 s", 45)],
            Dia.MIERCOLES: [("Sentadilla con barra", 4, "10", 90), ("Curl femoral", 3, "12", 75),
                            ("Prensa 45 grados", 3, "12", 90), ("Jalón al pecho", 3, "12", 75),
                            ("Press con mancuernas", 3, "12", 75)],
            Dia.VIERNES: [("Peso muerto convencional", 3, "8", 120), ("Puente de glúteo", 4, "15", 60),
                          ("Zancadas con mancuernas", 3, "12", 75), ("Elevación de gemelos", 3, "15", 45),
                          ("Russian twist", 3, "20", 45)],
        },
    },
    {
        "id": "hipertrofia-5",
        "name": "Hipertrofia 5 días",
        "description": "Un grupo muscular grande por día, más volumen. Para quien entrena hace tiempo.",
        "level": "Avanzado",
        "days": {
            Dia.LUNES: [("Press de banca con barra", 4, "8-10", 120), ("Press inclinado con mancuernas", 4, "10", 90),
                        ("Press declinado", 3, "10", 90), ("Aperturas en polea", 3, "12", 60),
                        ("Pec deck", 3, "15", 60)],
            Dia.MARTES: [("Dominadas", 4, "8", 120), ("Remo con barra", 4, "8-10", 120),
                         ("Jalón al pecho", 3, "10", 90), ("Remo con mancuerna", 3, "12", 75),
                         ("Face pull", 3, "15", 60)],
            Dia.MIERCOLES: [("Sentadilla con barra", 4, "8", 150), ("Prensa 45 grados", 4, "12", 90),
                            ("Curl femoral", 4, "12", 75), ("Extensión de cuádriceps", 3, "15", 60),
                            ("Elevación de gemelos", 4, "15", 45)],
            Dia.JUEVES: [("Press militar con barra", 4, "8", 120), ("Press con mancuernas", 3, "10", 90),
                         ("Elevaciones laterales", 4, "15", 60), ("Pájaros", 3, "15", 60),
                         ("Abdominal en polea alta", 3, "15", 45)],
            Dia.VIERNES: [("Curl con barra", 4, "10", 75), ("Press francés", 4, "10", 75),
                          ("Curl en banco Scott", 3, "12", 60), ("Extensión en polea", 3, "12", 60),
                          ("Curl martillo", 3, "12", 60), ("Patada de tríceps", 3, "12", 60)],
        },
    },
]

TEMPLATES_BY_ID = {t["id"]: t for t in TEMPLATES}
