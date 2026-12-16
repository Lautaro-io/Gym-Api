from fastapi import HTTPException, UploadFile

from models import Exercise
from models.enums import GrupoMuscularEnum
from repositories.exercise_repository import ExerciseRepository
from schemas.exercise_schema import ExerciseCreate, ExerciseUpdate, join_muscles
from services.media_storage import delete_local_file, save_image


class ExerciseService:
    def __init__(self, exercise_repository: ExerciseRepository):
        self.exercise_repository = exercise_repository

    def get_exercise(self, exercise_id: int) -> Exercise | None:
        exercise = self.exercise_repository.get_by_id(exercise_id)
        if not exercise:
            raise HTTPException(status_code=404, detail="Exercise not found")
        return exercise

    def get_all_exercises(self, muscular_group: GrupoMuscularEnum | None = None) -> list[Exercise]:
        return self.exercise_repository.get_all_exercises(muscular_group)

    def create_exercise(self, exercise_data: ExerciseCreate) -> Exercise:
        if self.exercise_repository.get_by_name(exercise_data.name):
            raise HTTPException(status_code=409, detail=f"El ejercicio con el nombre '{exercise_data.name}' ya existe.")
        data = exercise_data.model_dump()
        for campo in ("primary_muscles", "secondary_muscles"):
            data[campo] = join_muscles(data[campo])
        exercise = Exercise(**data)
        return self.exercise_repository.create_new_exercise(exercise)

    def update_exercise(self, exercise_id: int, exercise_data: ExerciseUpdate) -> Exercise:
        exercise = self.exercise_repository.get_by_id(exercise_id)
        if not exercise:
            raise HTTPException(status_code=404, detail="Exercise not found")
        changes = exercise_data.model_dump(exclude_unset=True)
        for campo in ("primary_muscles", "secondary_muscles"):
            if campo in changes:
                changes[campo] = join_muscles(changes[campo])
        if "image_url" in changes and changes["image_url"] != exercise.image_url:
            delete_local_file(exercise.image_url)
        for campo, valor in changes.items():
            setattr(exercise, campo, valor)
        return self.exercise_repository.update_exercise(exercise)

    async def set_image(self, exercise_id: int, upload: UploadFile) -> Exercise:
        """Sube una imagen nueva y reemplaza la anterior (si era un archivo propio, lo borra)."""
        exercise = self.get_exercise(exercise_id)
        url = await save_image(upload, folder="exercises", prefix=f"exercise-{exercise.id}")
        delete_local_file(exercise.image_url)
        exercise.image_url = url
        return self.exercise_repository.update_exercise(exercise)

    def remove_image(self, exercise_id: int) -> Exercise:
        exercise = self.get_exercise(exercise_id)
        delete_local_file(exercise.image_url)
        exercise.image_url = None
        return self.exercise_repository.update_exercise(exercise)

    def delete_exercise(self, exercise_id: int) -> None:
        exercise = self.exercise_repository.get_by_id(exercise_id)
        if not exercise:
            raise HTTPException(status_code=404, detail="Exercise not found")
        image_url = exercise.image_url
        self.exercise_repository.delete_exercise(exercise)
        delete_local_file(image_url)
