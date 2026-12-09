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
🧪 Laboratorio de Ideas (tres agentes ⚡ disruptivos de proveedores distintos) · 💻 Programación · 🗂️ Administración · 📣 Marketing · 💰 Finanzas · ⚖️ Legal · 🛡️ Seguridad · 🎨 Producto y Diseño · 📊 Datos y Analítica · 🤝 Atención al Cliente

Cada uno tiene un analista, un estratega y un disruptivo ⚡.

### RRHH controla
- **Plantilla**: crear o quitar departamentos, contratar o despedir agentes, perfiles, arquetipos, creatividad (temperatura), activar o desactivar.
- **Solicitudes** entre departamentos: aprobar (lanza una consulta solo a ese departamento) o rechazar.
- **Modelos**: Claude Haiku, Sonnet y Opus 5.5 ya configurados, más cualquier API compatible con OpenAI (OpenAI, DeepSeek, Groq, OpenRouter, Ollama…). Cada modelo tiene su precio para calcular el gasto.
- **Claves API**: bóveda cifrada en el servidor. Una clave no se vuelve a mostrar después de guardarla y los agentes no tienen acceso a esta sección. Cada agente puede usar su propia clave.
- **Ajustes**: modelo de la dirección, del moderador y por defecto, rondas de debate, número máximo de departamentos, **presupuesto mensual** (al llegar al límite no se lanzan más análisis) y contexto de la empresa.


## Modelos por departamento

En **RRHH → Modelos → Plan recomendado** se asigna un modelo a cada agente según la importancia del departamento. Se mezclan proveedores dentro de cada uno para que no piensen todos igual.

| Departamento | Importancia | Analista | Estratega | ⚡ Disruptivo | Moderador |
|---|---|---|---|---|---|
| Programación | alta | Claude Sonnet 5.5 | Claude Haiku 5.5 | DeepSeek V4 Pro | Sonnet 5.5 |
| Finanzas | alta | GPT-6.1 Terra | Claude Haiku 5.5 | Gemini 3.8 Flash | Sonnet 5.5 |
| Legal | alta | Claude Sonnet 5.5 | Gemini 3.1 Flash-Lite | GPT-6 Luna | Sonnet 5.5 |
| Seguridad | alta | Claude Sonnet 5.5 | GPT-6 Luna | DeepSeek V4 Pro | Sonnet 5.5 |
| Producto y Diseño | media | Gemini 3.1 Flash-Lite | Claude Haiku 5.5 | Gemini 3.8 Flash | Haiku 5.5 |
| Marketing | media | GPT-6 Luna | Claude Haiku 5.5 | Gemini 3.8 Flash | Haiku 5.5 |
| Datos y Analítica | media | DeepSeek V4 Pro | Claude Haiku 5.5 | Gemini 3.1 Flash-Lite | Haiku 5.5 |
| Administración | baja | Claude Haiku 5.5 | GPT-6 Luna | DeepSeek Flash | Haiku 5.5 |
| Atención al Cliente | baja | Claude Haiku 5.5 | Gemini 2.5 Flash-Lite | DeepSeek Flash | Haiku 5.5 |
| 🧪 Laboratorio de Ideas | media | ⚡ Tesla: GPT-6.1 Terra | ⚡ Dalí: Gemini 3.8 Flash | ⚡ Loki: Claude Sonnet 5.5 | Sonnet 5.5 |

Si falta la clave de un proveedor, ese agente usa el modelo por defecto (Claude Haiku) y el desafío lo avisa. Las claves se añaden en **RRHH → Claves API**:
- Anthropic: console.anthropic.com
- OpenAI: platform.openai.com
- Google (Gemini): aistudio.google.com
- DeepSeek: platform.deepseek.com

El esfuerzo de razonamiento de cada modelo se ajusta en su ficha: más esfuerzo da respuestas más pensadas y más caras.

## Entregables: de la idea a la acción (con tu aprobación)

Cuando un departamento termina un desafío, la solución ganadora queda como **entregable propuesto**. Hasta ese momento no ha costado nada. Tú decides:

1. **Aprobar**: puedes elegir otra de las tres soluciones, cambiar el formato y añadir indicaciones. El servidor lo genera en segundo plano.
2. **Descartar**: no se hace nada.

| Formato | Qué obtienes | Por defecto en |
|---|---|---|
| 📄 Informe | Word (.docx) y markdown | Legal, Seguridad, Producto, Administración, Soporte, Laboratorio |
| 📊 Hoja de cálculo | Excel (.xlsx) con fórmulas e informe explicativo | Finanzas, Datos, Marketing |
| 🧩 Código | Rama nueva y **Pull Request** en el repo del proyecto, más un .zip | Programación |

- El código **nunca se fusiona solo**. Se sube a una rama `miempresa/entregable-…` y se abre un Pull Request: lo revisas y lo aceptas tú en GitHub. Para eso, el token de GitHub de RRHH necesita permiso **Contents: Read and write** y **Pull requests: Read and write** en ese repo. Si el desafío no tiene proyecto con repo, el código se entrega como .zip.
- Los demás formatos solo crean archivos para descargar: no se envía ni se publica nada.
- En RRHH → departamento puedes cambiar qué entrega cada uno y qué modelo lo elabora. Por defecto es el moderador; en Programación, Sonnet.
- Las descargas usan enlaces firmados que caducan a los 10 minutos, también desde Android.

## Proyectos: que los agentes lean tu código

Los agentes no leen el repositorio entero en cada desafío, porque sería caro. El servidor lee cada proyecto **una vez**, en modo **solo lectura**, y genera una **ficha técnica**: qué es, estado, tecnología, funcionalidades, datos personales, monetización y riesgos. Cuando eliges un proyecto en un desafío, los agentes reciben esa ficha.

1. **GitHub** (recomendado): en **Proyectos → Importar de GitHub**, escribe tu usuario y marca los repos. Los que se llamen igual que un proyecto existente se enlazan a él.
   - Repos **públicos**: no hace falta nada más.
   - Repos **privados** o para evitar el límite de 60 peticiones por hora: crea un *fine-grained token* en github.com → Settings → Developer settings, con acceso a tus repos y solo permisos de lectura (*Contents: Read*, *Metadata: Read*). Guárdalo en **RRHH → Claves API** con el proveedor "GitHub".
2. **Carpeta del servidor**: pon `MIEMPRESA_PROYECTOS=/ruta/con/tus/proyectos` en `.env` (una subcarpeta por proyecto) y ejecuta `docker compose up -d`. Se monta **solo lectura**. En cada proyecto elige su carpeta.

Cada 12 horas el servidor comprueba si hay commits nuevos. Solo vuelve a generar la ficha si los hay, y cuesta unas décimas de céntimo con Haiku. Nunca se leen `.env`, claves ni keystores, y los valores con pinta de secreto se tapan.

## Coste
Solo pagas el consumo de la API. Por defecto los agentes usan **Claude Haiku 5.5** (0,10 $ / 0,50 $ por millón de tokens de entrada / salida) y el moderador usa **Sonnet 5.5**. Además, el prompt de sistema se guarda en caché para abaratar la entrada. Un desafío de un departamento ronda **unos céntimos**. El **modo simulación** sirve para probar la app gratis, sin IA.

## Instalación en el servidor Ubuntu

```bash
git clone https://github.com/bratneytg/MiEmpresa.git && cd MiEmpresa
bash scripts/servidor.sh instalar     # crea .env con claves nuevas, arranca y activa las actualizaciones cada 10 min
bash scripts/servidor.sh usuario      # crea tu usuario y contraseña
bash scripts/servidor.sh publicar     # la publica en https://hub.<tu-red>.ts.net:8443 (Tailscale Funnel)
bash scripts/servidor.sh estado       # comprobar que todo va bien
```

| Comando | Qué hace |
|---|---|
| `bash scripts/servidor.sh actualizar` | Descarga cambios de GitHub y reconstruye si los hay. Si la versión nueva no arranca, vuelve sola a la anterior |
| `bash scripts/servidor.sh actualizaciones` | Programa `actualizar` cada 10 minutos (cron); `actualizaciones off` para quitarlo |
| `bash scripts/servidor.sh estado` | Resumen: API, worker, Funnel, actualizaciones y últimas alertas |
| `bash scripts/servidor.sh logs` | Últimas líneas de la API y del worker |
| `bash scripts/servidor.sh copia` | Copia de seguridad (base de datos + `.env`) en `~/miempresa-copias` |
| `docker compose exec api python -m app.cli cerrar-sesiones` | Cierra todas las sesiones abiertas |

Si una actualización llega mientras hay análisis en marcha, el worker espera a que terminen (hasta 10 min). Si aun así se cortan, vuelven a empezar solos.

**Puertos de Tailscale en `hub`:** 443 → EConsultor, 10000 → ModaNet, **8443 → MiEmpresa**, 8444 → panel de EConsultor (solo Tailscale). Ojo: los comandos `panel` y `direccion` de EConsultor y `limpiar` de Horaculo vuelven a poner el panel de EConsultor en el 8443. Si eso pasa, `actualizar` deja una alerta en el registro y se arregla con `bash scripts/servidor.sh publicar`.

Sin `MIEMPRESA_VAULT_KEY` (en `.env`) no se pueden descifrar las claves guardadas: guarda una copia.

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
