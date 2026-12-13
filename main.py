
from fastapi import FastAPI
from controllers.ControllerAudio import router

app = FastAPI(
    title="VocalCut API",
    description="API para separar voces e instrumentos de canciones.",
    version="1.0.0"
)

app.include_router(router)


@app.get("/")
def inicio():
    return {
        "mensaje": "VocalCut API funcionando correctamente"
    }
