# 🏢 MiEmpresa

Una empresa virtual de agentes de IA para gestionar tus proyectos. Le planteas un desafío, por ejemplo «¿cuánto cobro por la suscripción de Ganga?», y pasa esto:

1. **La dirección** elige solo los departamentos **estrictamente necesarios** (normalmente uno).
2. Los **3 agentes** de cada departamento proponen **3 caminos distintos**. Cada agente ve lo que han propuesto los anteriores para no repetirlo. Uno de ellos es siempre el **⚡ disruptivo**: no sigue normas establecidas y busca alternativas poco convencionales.
3. Los agentes **debaten**: critican y puntúan las propuestas de los demás y hacen autocrítica de la suya. Las instrucciones les piden expresamente evitar el sesgo de confirmación.
4. Un **moderador neutral** evalúa cada propuesta con 5 criterios. Junto con la votación entre agentes sale la **clasificación**: podio, radar y gráfica de votos.
5. Si un departamento necesita la opinión de otro (por ejemplo Finanzas → Legal), **no la pide por su cuenta**. Crea una **solicitud** en RRHH y tú decides si se consulta.

Todo es **consultivo**: ningún agente tiene herramientas para ejecutar nada. Los análisis se hacen **en el servidor, en segundo plano**, aunque cierres la app.

## Qué incluye

| Parte | Tecnología | Dónde |
|---|---|---|
| Servidor (API + worker) | Python, FastAPI, SQLAlchemy (SQLite → PostgreSQL) | `backend/` |
| Web (muy visual, adaptable a móvil) | React, Vite, Recharts, Framer Motion | `frontend/` |
| App Android con huella | Capacitor + biometría + almacén seguro | `frontend/android/` |
| App Windows | Electron (instalador y versión portable) | `desktop/` |
| Despliegue | Docker Compose + Tailscale Funnel | raíz y `deploy/` |

### Departamentos por defecto (todos editables en RRHH)
💻 Programación · 🗂️ Administración · 📣 Marketing · 💰 Finanzas · ⚖️ Legal · 🛡️ Seguridad · 🎨 Producto y Diseño · 📊 Datos y Analítica · 🤝 Atención al Cliente

Cada uno tiene un analista, un estratega y un disruptivo ⚡.

### RRHH controla
- **Plantilla**: crear o quitar departamentos, contratar o despedir agentes, perfiles, arquetipos, creatividad (temperatura), activar o desactivar.
- **Solicitudes** entre departamentos: aprobar (lanza una consulta solo a ese departamento) o rechazar.
- **Modelos**: Claude Haiku, Sonnet y Opus 5.5 ya configurados, más cualquier API compatible con OpenAI (OpenAI, DeepSeek, Groq, OpenRouter, Ollama…). Cada modelo tiene su precio para calcular el gasto.
- **Claves API**: bóveda cifrada en el servidor. Una clave no se vuelve a mostrar después de guardarla y los agentes no tienen acceso a esta sección. Cada agente puede usar su propia clave.
- **Ajustes**: modelo de la dirección, del moderador y por defecto, rondas de debate, número máximo de departamentos, **presupuesto mensual** (al llegar al límite no se lanzan más análisis) y contexto de la empresa.

## Coste
Solo pagas el consumo de la API. Por defecto los agentes usan **Claude Haiku 5.5** (0,10 $ / 0,50 $ por millón de tokens de entrada / salida) y el moderador usa **Sonnet 5.5**. Además, el prompt de sistema se guarda en caché para abaratar la entrada. Un desafío de un departamento ronda **unos céntimos**. El **modo simulación** sirve para probar la app gratis, sin IA.

## Instalación en el servidor Ubuntu

```bash
git clone https://github.com/bratneytg/MiEmpresa.git && cd MiEmpresa
bash deploy/instalar.sh          # crea .env con claves nuevas, arranca con Docker y te deja crear el usuario
```

Para crear o cambiar el usuario y la contraseña cuando quieras:
```bash
docker compose exec api python -m app.cli crear-usuario
docker compose exec api python -m app.cli cerrar-sesiones   # cierra todas las sesiones abiertas
```

Para publicarlo en internet con **Tailscale Funnel** (solo admite los puertos 443, 8443 y 10000):
```bash
sudo tailscale funnel --bg --https=10000 http://127.0.0.1:8750
```
La dirección será `https://hub.<tu-red>.ts.net:10000`. Es la que pondrás en el móvil y en Windows.

Para actualizar: `git pull && docker compose up -d --build`.
Para hacer copia de seguridad: guarda el volumen `miempresa-data` y tu `.env`. Sin `MIEMPRESA_VAULT_KEY` no se pueden descifrar las claves guardadas.

## Apps

GitHub Actions las compila en cada cambio. Las encontrarás en **Actions → (App Android | App Windows) → última ejecución → Artifacts**.

- **Android** (`MiEmpresa.apk`): al abrirla te pide la dirección del servidor. Después entras con tu usuario y contraseña y te ofrece activar la huella. La sesión queda cifrada en el almacén seguro del móvil y solo se abre con la huella. Si la app pasa más de 5 minutos en segundo plano, vuelve a pedirla.
  *Opcional:* para una APK de producción firmada, añade los secretos `ANDROID_KEYSTORE_BASE64`, `ANDROID_KEYSTORE_PASSWORD`, `ANDROID_KEY_ALIAS` y `ANDROID_KEY_PASSWORD`. Sin ellos se genera una APK de depuración, que se instala igual.
- **Windows** (`MiEmpresa Setup.exe` o la versión portable): la primera vez te pide la dirección del servidor. Para cambiarla después: menú **MiEmpresa → Cambiar servidor**.
- **Web**: abre la dirección del servidor en cualquier navegador. Se puede instalar como app desde el navegador.

## Seguridad
- Contraseña con bcrypt. Sesión con token de acceso de 15 minutos y token de renovación rotativo: si alguien reutiliza uno robado, se cierran todas las sesiones.
- Bloqueo tras 5 intentos fallidos de inicio de sesión en 15 minutos.
- Claves API cifradas con Fernet, que nunca se devuelven al cliente.
- Cabeceras de seguridad (CSP, HSTS, frame-deny…) y CORS restringido.
- Contenedores sin privilegios: sistema de archivos de solo lectura, sin capacidades y usuario no root. La API solo escucha en `127.0.0.1`.
- Los agentes solo generan texto: no tienen acceso a la red, a archivos ni a RRHH.

## Desarrollo local
```bash
cd backend && pip install -r requirements.txt
uvicorn app.main:app --port 8750 --reload      # API
python -m app.worker                           # worker (en otra terminal)
python -m app.cli crear-usuario
cd ../frontend && npm install && npm run dev   # web en http://localhost:5173
cd ../backend && python -m pytest -q           # pruebas (flujo completo en simulación)
```

## Escalar
- **Base de datos**: pon `DATABASE_URL=postgresql+psycopg://…` en `.env`.
- **Más workers**: `docker compose up -d --scale worker=3`, con PostgreSQL. Cada worker reclama los desafíos de forma atómica.
- **Más departamentos o agentes**: desde RRHH, sin tocar código.
