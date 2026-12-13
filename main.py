
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from controllers.ControllerAudio import router

app = FastAPI(
    title="VocalCut API",
    description="API para separar voces e instrumentos de canciones.",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)


@app.get("/")
def inicio():
    return {
        "mensaje": "VocalCut API funcionando correctamente"
    }
