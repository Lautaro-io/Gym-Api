"""Carga los músculos principales y secundarios de cada ejercicio desde free-exercise-db.

Uso (desde la raíz del proyecto):

    .\\.venv\\Scripts\\python.exe seed_exercise_muscles.py
    .\\.venv\\Scripts\\python.exe seed_exercise_muscles.py --dry-run

Los DATOS de free-exercise-db (nombres, músculos, instrucciones) son Unlicense:
dominio público, se pueden usar comercialmente. Solo se consulta el JSON una vez;
después todo queda en la base.

Usa el mismo mapeo de ejercicios que seed_exercise_images.py.
Idempotente: no toca ejercicios que ya tengan músculos cargados (ej. editados a mano).
"""
import argparse
import json
import urllib.request

from db import SessionLocal
from models import Exercise
from models.enums import MusculoEnum
from schemas.exercise_schema import join_muscles
from seed_exercise_images import MAPPING

DATASET_URL = "https://raw.githubusercontent.com/yuhonas/free-exercise-db/main/dist/exercises.json"

# Músculo en free-exercise-db → MusculoEnum
MUSCLES = {
    "abdominals": MusculoEnum.ABDOMINALES,
    "abductors": MusculoEnum.ABDUCTORES,
    "adductors": MusculoEnum.ADUCTORES,
    "biceps": MusculoEnum.BICEPS,
    "calves": MusculoEnum.GEMELOS,
    "chest": MusculoEnum.PECHO,
    "forearms": MusculoEnum.ANTEBRAZOS,
    "glutes": MusculoEnum.GLUTEOS,
    "hamstrings": MusculoEnum.ISQUIOTIBIALES,
    "lats": MusculoEnum.DORSALES,
    "lower back": MusculoEnum.LUMBARES,
    "middle back": MusculoEnum.ESPALDA_MEDIA,
    "neck": MusculoEnum.CUELLO,
    "quadriceps": MusculoEnum.CUADRICEPS,
    "shoulders": MusculoEnum.HOMBROS,
    "traps": MusculoEnum.TRAPECIOS,
    "triceps": MusculoEnum.TRICEPS,
}


def load_dataset() -> dict[str, dict]:
    request = urllib.request.Request(DATASET_URL, headers={"User-Agent": "gymapi-seed"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return {item["id"]: item for item in json.load(response)}


def convert(names: list[str]) -> list[MusculoEnum]:
    return [MUSCLES[n] for n in names if n in MUSCLES]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    dataset = load_dataset()
    db = SessionLocal()
    loaded, skipped, missing = 0, 0, []
    try:
        for exercise in db.query(Exercise).order_by(Exercise.id).all():
            source = dataset.get(MAPPING.get(exercise.name, ""))
            if source is None:
                missing.append(exercise.name)
                continue
            if exercise.primary_muscles:
                skipped += 1
                continue
            primary = convert(source.get("primaryMuscles", []))
            # Un secundario que ya es principal no se repite.
            secondary = [m for m in convert(source.get("secondaryMuscles", [])) if m not in primary]
            print(f"  {exercise.name:<34} {[m.value for m in primary]} + {[m.value for m in secondary]}")
            if not args.dry_run:
                exercise.primary_muscles = join_muscles(primary)
                exercise.secondary_muscles = join_muscles(secondary)
                loaded += 1
        if not args.dry_run:
            db.commit()
    finally:
        db.close()

    print(f"\nCargados: {loaded} · ya tenían músculos: {skipped}")
    if missing:
        print("Sin equivalente (cargalos a mano desde el panel):", ", ".join(missing))


if __name__ == "__main__":
    main()
