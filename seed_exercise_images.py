"""Carga imágenes de free-exercise-db en los ejercicios del catálogo (seed_exercises.py).

Uso (desde la raíz del proyecto, con la API apagada o prendida, da igual):

    .\\.venv\\Scripts\\python.exe seed_exercise_images.py            # solo los que no tienen imagen
    .\\.venv\\Scripts\\python.exe seed_exercise_images.py --dry-run  # muestra qué haría

Fuente: https://github.com/yuhonas/free-exercise-db (datos Unlicense).
OJO: el proyecto aclara que las IMÁGENES no son de dominio público. Sirven para
pruebas y para el proyecto escolar; antes de cobrar el sistema hay que
reemplazarlas por imágenes propias o con licencia comercial.

- Se usa la primera foto de cada ejercicio (0.jpg).
- Se guarda en MEDIA_ROOT igual que una subida del admin (/media/exercises/...).
- Idempotente: no toca ejercicios que ya tengan imagen (por ejemplo, una cargada a mano).
"""
import argparse
import urllib.request

from db import SessionLocal
from models import Exercise
from services.media_storage import save_image_bytes

SOURCE = "https://raw.githubusercontent.com/yuhonas/free-exercise-db/main/exercises/{id}/0.jpg"

# Nombre en el catálogo → id en free-exercise-db (equivalente más cercano).
MAPPING = {
    "Press de banca con barra": "Barbell_Bench_Press_-_Medium_Grip",
    "Press inclinado con mancuernas": "Incline_Dumbbell_Press",
    "Press declinado": "Decline_Barbell_Bench_Press",
    "Aperturas en polea": "Cable_Crossover",
    "Fondos en paralelas": "Dips_-_Chest_Version",
    "Pec deck": "Butterfly",
    "Dominadas": "Pullups",
    "Remo con barra": "Bent_Over_Barbell_Row",
    "Remo con mancuerna": "One-Arm_Dumbbell_Row",
    "Jalón al pecho": "Wide-Grip_Lat_Pulldown",
    "Peso muerto convencional": "Barbell_Deadlift",
    "Remo en máquina": "Seated_Cable_Rows",
    "Sentadilla con barra": "Barbell_Full_Squat",
    "Prensa 45 grados": "Leg_Press",
    "Zancadas con mancuernas": "Dumbbell_Lunges",
    "Extensión de cuádriceps": "Leg_Extensions",
    "Curl femoral": "Lying_Leg_Curls",
    "Elevación de gemelos": "Standing_Calf_Raises",
    "Press militar con barra": "Standing_Military_Press",
    "Press con mancuernas": "Dumbbell_Shoulder_Press",
    "Elevaciones laterales": "Side_Lateral_Raise",
    "Pájaros": "Reverse_Flyes",
    "Face pull": "Face_Pull",
    "Curl con barra": "Barbell_Curl",
    "Curl alterno con mancuernas": "Dumbbell_Alternate_Bicep_Curl",
    "Curl martillo": "Hammer_Curls",
    "Curl en banco Scott": "Preacher_Curl",
    "Curl en polea": "Standing_Biceps_Cable_Curl",
    "Extensión en polea": "Triceps_Pushdown",
    "Press francés": "Lying_Triceps_Press",
    "Fondos en banco": "Bench_Dips",
    "Patada de tríceps": "Tricep_Dumbbell_Kickback",
    "Extensión sobre la cabeza": "Cable_Rope_Overhead_Triceps_Extension",
    "Crunch": "Crunches",
    "Plancha": "Plank",
    "Elevación de piernas": "Hanging_Leg_Raise",
    "Russian twist": "Russian_Twist",
    "Abdominal en polea alta": "Cable_Crunch",
    "Hip thrust": "Barbell_Hip_Thrust",
    "Patada de glúteo": "Glute_Kickback",
    "Puente de glúteo": "Butt_Lift_Bridge",
    "Sentadilla búlgara": "Split_Squat_with_Dumbbells",
    "Abducción en máquina": "Thigh_Abductor",
    "Burpees": "Burpees",
    "Clean and press": "Clean_and_Press",
    "Kettlebell swing": "One-Arm_Kettlebell_Swings",
    "Thruster": "Kettlebell_Thruster",
    "Remo renegado": "Alternating_Renegade_Row",
}


def download(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "gymapi-seed"})
    with urllib.request.urlopen(request, timeout=20) as response:
        return response.read()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    db = SessionLocal()
    loaded, skipped, missing, failed = 0, 0, [], []
    try:
        for exercise in db.query(Exercise).order_by(Exercise.id).all():
            source_id = MAPPING.get(exercise.name)
            if source_id is None:
                missing.append(exercise.name)
                continue
            if exercise.image_url:
                skipped += 1
                continue
            url = SOURCE.format(id=source_id)
            if args.dry_run:
                print(f"  {exercise.name:<34} ← {source_id}")
                continue
            try:
                exercise.image_url = save_image_bytes(download(url), "exercises", f"exercise-{exercise.id}")
                db.commit()
                loaded += 1
                print(f"  ✓ {exercise.name}")
            except Exception as error:  # una imagen caída no frena el resto
                db.rollback()
                failed.append(f"{exercise.name} ({error})")
    finally:
        db.close()

    print(f"\nCargadas: {loaded} · ya tenían imagen: {skipped}")
    if missing:
        print("Sin equivalente (cargalas a mano desde el panel):", ", ".join(missing))
    if failed:
        print("Fallaron:", "; ".join(failed))


if __name__ == "__main__":
    main()
