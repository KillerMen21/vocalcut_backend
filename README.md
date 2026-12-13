# VocalCut Backend

## Ejecutar localmente en Windows

No requiere servidor, Redis, Docker ni almacenamiento externo. Los MP3 se
guardan en `uploads/` y los resultados en `results/`. El procesamiento usa
CPU y memoria de esta computadora; deja la terminal abierta mientras se usa.

Desde la carpeta del proyecto, inicia la API con el entorno existente:

```powershell
.\.venv312\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
```

La API estará en `http://127.0.0.1:8000` y la documentación en
`http://127.0.0.1:8000/docs`. Configura el frontend Flutter para usar
`http://127.0.0.1:8000` en vez de la URL de Render.

Si Flutter corre en otro dispositivo de la misma red Wi-Fi, inicia Uvicorn
con `--host 0.0.0.0` y usa la IP local de esta computadora en Flutter. Permite
el acceso en el firewall de Windows solo para redes privadas; no configures
port forwarding en el router.

El estado de cada procesamiento se guarda en memoria y se pierde al cerrar la
API. Los archivos MP3 y WAV permanecen en las carpetas locales.
