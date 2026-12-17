import os

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.cors import CORSMiddleware

from controllers import (
    auth_controller,
    gym_controller,
    signup_controller,
    user_controller,
    sport_profile_controller,
    routine_controller,
    payment_controller,
    exercise_controller,
    routine_exercise_controller,
)
from db import init_db
from services.media_storage import MEDIA_ROOT

app = FastAPI(title="Gym API", description="API para gestionar el gimnasio", version="1.0.0")

init_db()

app.include_router(auth_controller.router)
app.include_router(gym_controller.router)
app.include_router(signup_controller.router)
app.include_router(user_controller.router)
app.include_router(sport_profile_controller.router)
app.include_router(routine_controller.router)
app.include_router(payment_controller.router)
app.include_router(exercise_controller.router)
app.include_router(routine_exercise_controller.router)

# Imágenes subidas (ejercicios). Ver services/media_storage.py.
MEDIA_ROOT.mkdir(parents=True, exist_ok=True)
app.mount("/media", StaticFiles(directory=MEDIA_ROOT), name="media")

app.add_middleware(
    CORSMiddleware,
    # ALLOWED_ORIGINS="https://gymsystem.netlify.app,https://otro.dominio" en producción; sin definir: cualquiera
    allow_origins=[o.strip() for o in os.getenv("ALLOWED_ORIGINS", "*").split(",") if o.strip()],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Total-Count"],
)


@app.get("/")
def root():
    return {"message": "Api funcionando"}
