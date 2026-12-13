# Guía de Despliegue en Producción — Get Idiomas

> **Manual técnico paso a paso** para llevar **Get Idiomas** desde cero (compra de dominio y contratación de servidor) hasta un entorno de producción seguro, con HTTPS, automatizaciones activas, copias de seguridad y cumplimiento RGPD/LOPDGDD.

---

## Índice

1. [Arquitectura de producción y costes orientativos](#1-arquitectura-de-producción-y-costes-orientativos)
2. [Paso 1: Compra del dominio y configuración DNS](#2-paso-1-compra-del-dominio-y-configuración-dns)
3. [Paso 2: Contratación y dimensionamiento del servidor (VPS)](#3-paso-2-contratación-y-dimensionamiento-del-servidor-vps)
4. [Paso 3: Preparación y seguridad inicial del servidor](#4-paso-3-preparación-y-seguridad-inicial-del-servidor)
5. [Paso 4: Configuración de servicios externos (IA con ZDR y SMTP)](#5-paso-4-configuración-de-servicios-externos-ia-con-zdr-y-smtp)
6. [Paso 5: Clonar el proyecto y preparar archivos de producción](#6-paso-5-clonar-el-proyecto-y-preparar-archivos-de-producción)
7. [Paso 6: Variables de entorno y generación de secretos](#7-paso-6-variables-de-entorno-y-generación-de-secretos)
8. [Paso 7: Proxy inverso y certificados SSL/HTTPS](#8-paso-7-proxy-inverso-y-certificados-sslhttps)
9. [Paso 8: Despliegue, migraciones e inicialización de datos](#9-paso-8-despliegue-migraciones-e-inicialización-de-datos)
10. [Paso 9: Verificación post-despliegue (Checklist de pruebas)](#10-paso-9-verificación-post-despliegue-checklist-de-pruebas)
11. [Paso 10: Copias de seguridad (Backups), monitorización y actualizaciones](#11-paso-10-copias-de-seguridad-backups-monitorización-y-actualizaciones)
12. [Paso 11: Cumplimiento RGPD / LOPDGDD para academias con menores](#12-paso-11-cumplimiento-rgpd--lopdgdd-para-academias-con-menores)
13. [Resolución de problemas frecuentes](#13-resolución-de-problemas-frecuentes)

---

## 1. Arquitectura de producción y costes orientativos

En producción, **solo los puertos 80 y 443** (HTTP/HTTPS) quedan expuestos a Internet a través de un proxy inverso (Caddy o Nginx). Todos los servicios internos se comunican únicamente dentro de una red privada de Docker:

```mermaid
flowchart LR
    User["Navegador / Móvil<br/>(Docentes, Alumnos, Familias)"] -->|HTTPS 443| Proxy["Proxy Inverso + TLS<br/>(Caddy / Nginx)"]
    Proxy -->|"/"| FE["Frontend SPA<br/>(Nginx + React Build)"]
    Proxy -->|"/api/* y /health"| BE["Backend API<br/>(FastAPI / Uvicorn)"]
    BE -->|SQL async| PG[("PostgreSQL 16<br/>(volumen persistente)")]
    BE -->|Cola / Cache| RD[("Redis 7<br/>(volumen persistente)")]
    BE -->|HTTP interno + API Key| AI["AI Service<br/>(FastAPI + LangGraph)"]
    CW["Celery Worker"] --> RD
    CW --> PG
    CW --> AI
    CB["Celery Beat<br/>(Europe/Madrid)"] --> RD
    AI -->|HTTPS + ZDR| LLM["Proveedor LLM<br/>(Gemini / OpenAI / Anthropic)"]
    BE -->|SMTP TLS 587| SMTP["Proveedor Correo<br/>(Brevo / Resend / Postmark)"]
```

### Servicios que corren en el servidor
| Servicio | Rol | Expuesto a Internet |
|---|---|---|
| **Proxy inverso (Caddy / Nginx)** | Terminación TLS/HTTPS, compresión, cabeceras de seguridad y enrutado | Sí (`80`, `443`) |
| `frontend` | Sirve los estáticos compilados de React (Vite) | No (solo vía proxy) |
| `backend` | API REST académica (`/api/v1/*`) | No (solo vía proxy) |
| `ai_service` | Microservicio interno de IA (deberes, ingesta curricular, OCR, *Writing*) | **Nunca** (solo red Docker) |
| `celery_worker` | Ejecución asíncrona de packs IA, alertas, ingesta PDF y correos | **Nunca** |
| `celery_beat` | Planificador horario (`Europe/Madrid`): 03:00 Mar–Vie, Mié 20:00, Sáb 10:00, Dom 11:00 | **Nunca** |
| `postgres` | Base de datos relacional PostgreSQL 16 | **Nunca** |
| `redis` | Broker de Celery y caché Redis 7 | **Nunca** |

### Estimación de costes mensuales (academia de 50 a 400 alumnos)
- **Dominio (`.es` o `.com`):** ~10–15 €/año (~1 €/mes).
- **Servidor VPS en la UE (4 vCPU, 8 GB RAM, 80 GB NVMe):** ~8–18 €/mes (p. ej. Hetzner Cloud `CPX31` o `CX32` en Alemania/Finlandia).
- **Almacenamiento de backups externos (S3 / Backblaze B2 / Hetzner Storage Box):** ~1–4 €/mes.
- **Correo transaccional SMTP (envío de resúmenes a familias):** 0 €/mes en capa gratuita (hasta ~300 correos/día en Brevo o 3.000/mes en Resend) o ~10–15 €/mes en plan de pago.
- **API de IA (LLM):** variable según uso (~5–25 €/mes para 100–300 alumnos usando modelos rápidos tipo Gemini Flash / GPT-4o-mini para deberes y resúmenes).
- **Certificados SSL/HTTPS (Let's Encrypt):** 0 € (gratuito y automático).

---

## 2. Paso 1: Compra del dominio y configuración DNS

### 2.1. Comprar el dominio
1. Elige un registrador fiable y transparente en precios de renovación:
   - **Cloudflare Registrar** (precio de coste, incluye DNS rápidos y gratuitos).
   - **Porkbun** o **Namecheap**.
   - **OVHcloud** o **DonDominio** (muy habituales para dominios `.es`).
2. Registra el dominio de la academia (ejemplo usado en esta guía: `getidiomas.es`) o utiliza un subdominio si ya tienes web corporativa (por ejemplo: **`app.getidiomas.es`**).
   > **Recomendación:** Si la academia ya tiene una web informativa en `getidiomas.es`, despliega la plataforma en `app.getidiomas.es`. Así no interfieres con la web actual ni con el correo corporativo existente.

### 2.2. Configurar los registros DNS
Una vez tengas la **IP pública IPv4** (y opcionalmente IPv6) de tu servidor del Paso 2, entra al panel DNS de tu dominio y crea:

| Tipo | Nombre / Host | Valor | TTL | Notas |
|---|---|---|---|---|
| `A` | `app` *(o `@` si es raíz)* | `<IPv4_DE_TU_SERVIDOR>` | `300` | Apunta `app.getidiomas.es` al VPS |
| `AAAA` | `app` *(opcional)* | `<IPv6_DE_TU_SERVIDOR>` | `300` | Solo si tu VPS tiene IPv6 activo |
| `CAA` | `@` | `0 issue "letsencrypt.org"` | `3600` | Autoriza solo Let's Encrypt a emitir certificados |

> **Nota si usas Cloudflare DNS:** Al principio deja la nube en **gris ("Solo DNS")** mientras emites los certificados SSL y validas el despliegue. Si luego activas el proxy naranja, configura el modo SSL/TLS de Cloudflare en **"Full (strict)"**.

### 2.3. Registros DNS de correo (para los informes familiares)
Cuando configures tu proveedor SMTP en el Paso 4, deberás añadir en el DNS los registros que te indique el proveedor para evitar que los correos a familias caigan en spam:
- **SPF** (`TXT`): autoriza al servidor SMTP a enviar en nombre de tu dominio.
- **DKIM** (`CNAME` o `TXT`): firma criptográfica de los correos.
- **DMARC** (`TXT` en `_dmarc`): política de autenticación (p. ej. `v=DMARC1; p=quarantine; rua=mailto:admin@getidiomas.es`).

Puedes comprobar que el DNS ya propagó desde tu terminal local:
```bash
dig +short app.getidiomas.es A
```

---

## 3. Paso 2: Contratación y dimensionamiento del servidor (VPS)

### 3.1. Proveedores recomendados (servidores en la Unión Europea)
Por cumplimiento de **RGPD / LOPDGDD** (datos de menores en España), el servidor **debe estar alojado físicamente en la Unión Europea**:
- **Hetzner Cloud** (Falkenstein/Nuremberg, Alemania o Helsinki, Finlandia) — excelente relación calidad/precio.
- **OVHcloud** (Francia / Alemania) o **Scaleway** (Francia / Países Bajos).
- **DigitalOcean** (Frankfurt, Alemania) o **AWS / GCP** (región Madrid `eu-south-2` / `europe-southwest1`).

### 3.2. Dimensionamiento recomendado
| Escenario | vCPU | RAM | Disco SSD/NVMe | Ejemplo |
|---|---|---|---|---|
| **Piloto / Academia pequeña** (< 150 alumnos) | 2 vCPU | 4 GB | 40–80 GB | Hetzner `CX22` / `CPX21` |
| **Producción recomendada** (150–600 alumnos) | 4 vCPU | 8 GB | 80–160 GB | Hetzner `CX32` / `CPX31` |
| **Academia grande / Varias sedes** (> 600 alumnos) | 8 vCPU | 16 GB | 160+ GB | Hetzner `CPX41` + DB gestionada |

### 3.3. Configuración al crear el VPS
1. **Sistema operativo:** **Ubuntu 24.04 LTS** (x86_64).
2. **Ubicación:** Región en la UE (p. ej. Alemania o España).
3. **Autenticación:** Sube tu **clave pública SSH** (no uses contraseña de root). Si no tienes una en tu equipo local, créala antes:
   ```bash
   ssh-keygen -t ed25519 -C "admin@getidiomas.es"
   cat ~/.ssh/id_ed25519.pub
   ```
4. **Backups automáticos del proveedor:** Activa los backups semanales/diarios de snapshot del VPS como segunda red de seguridad (además de los backups lógicos de PostgreSQL del Paso 10).
5. **Firewall en la nube (opcional pero recomendable):** Permite entrada únicamente en TCP `22` (SSH), `80` (HTTP) y `443` (HTTPS).

---

## 4. Paso 3: Preparación y seguridad inicial del servidor

Conéctate por SSH como `root`:
```bash
ssh root@<IP_DEL_SERVIDOR>
```

### 4.1. Actualizar el sistema y fijar la zona horaria
Es importante que el host y `celery_beat` coincidan con `Europe/Madrid`:
```bash
apt update && apt upgrade -y
timedatectl set-timezone Europe/Madrid
apt install -y curl git ufw fail2ban ca-certificates gnupg unattended-upgrades
```

### 4.2. Crear un usuario administrador no-root (`deploy`)
```bash
adduser deploy
usermod -aG sudo deploy

# Copiar las claves SSH autorizadas de root al nuevo usuario
mkdir -p /home/deploy/.ssh
cp /root/.ssh/authorized_keys /home/deploy/.ssh/
chown -R deploy:deploy /home/deploy/.ssh
chmod 700 /home/deploy/.ssh
chmod 600 /home/deploy/.ssh/authorized_keys
```

> **Antes de cerrar la sesión `root`**, abre otra terminal y verifica que puedes iniciar sesión con `ssh deploy@<IP_DEL_SERVIDOR>` y ejecutar `sudo whoami` (debe devolver `root`).

### 4.3. Endurecer SSH
Con el usuario `deploy`, deshabilita el login de `root` y la autenticación por contraseña:
```bash
sudo tee /etc/ssh/sshd_config.d/99-hardening.conf > /dev/null <<'EOF'
PermitRootLogin no
PasswordAuthentication no
PubkeyAuthentication yes
ChallengeResponseAuthentication no
X11Forwarding no
MaxAuthTries 3
EOF

sudo sshd -t && sudo systemctl restart ssh
```

### 4.4. Configurar el Firewall (UFW) y Fail2Ban
```bash
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow OpenSSH
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw enable
sudo ufw status verbose

sudo systemctl enable --now fail2ban
```

Activa actualizaciones de seguridad automáticas del sistema operativo:
```bash
sudo dpkg-reconfigure -plow unattended-upgrades
```

### 4.5. Instalar Docker Engine y Docker Compose v2
```bash
# Añadir clave GPG oficial de Docker
sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
sudo chmod a+r /etc/apt/keyrings/docker.gpg

# Añadir repositorio oficial
echo \
  "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu \
  $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | \
  sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

# Instalar Docker y el plugin compose
sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

# Permitir al usuario deploy ejecutar docker sin sudo
sudo usermod -aG docker deploy
newgrp docker

# Verificar instalación
docker --version
docker compose version
```

---

## 5. Paso 4: Configuración de servicios externos (IA con ZDR y SMTP)

### 5.1. Proveedor de Inteligencia Artificial (LLM) con Zero Data Retention
El microservicio `ai_service` soporta `gemini`, `openai` o `anthropic` (en producción **nunca** dejes `LLM_PROVIDER=mock`).

1. Crea una cuenta **comercial / de pago por API** en el proveedor elegido (los planes gratuitos de algunas APIs pueden registrar prompts para entrenamiento; para protección de menores y cumplimiento RGPD usa siempre una cuenta API de pago con acuerdo de **Zero Data Retention / No Training**):
   - **Google Gemini API (AI Studio de pago / Vertex AI):** `LLM_PROVIDER=gemini`, `GEMINI_API_KEY=...`, `LLM_MODEL_NAME=gemini-2.5-flash` (o el modelo estable elegido) e `INGEST_LLM_MODEL_NAME=gemini-2.5-flash`.
   - **OpenAI API (cuenta API con ZDR / DPA firmado):** `LLM_PROVIDER=openai`, `OPENAI_API_KEY=...`, `LLM_MODEL_NAME=gpt-4o-mini` o `gpt-4o`.
   - **Anthropic API:** `LLM_PROVIDER=anthropic`, `ANTHROPIC_API_KEY=...`.
2. Configura **límites de gasto mensual (hard billing cap)** directamente en el panel del proveedor de IA como protección adicional al control interno de consumo de la plataforma.
3. Mantén siempre activas en producción:
   - `ENFORCE_ZDR=true`
   - `SANITIZE_PII=true`

### 5.2. Proveedor de correo transaccional (SMTP)
Se utiliza para enviar a las familias los enlaces a los informes semanales desde `Seguimiento Deberes` → `Resúmenes para familias`.

1. Crea cuenta en un proveedor SMTP europeo/compatible con RGPD (p. ej. **Brevo**, **Postmark**, **Resend** o **Amazon SES** en región Europa).
2. Verifica tu dominio remitente (`getidiomas.es`) añadiendo los registros SPF/DKIM en el DNS.
3. Genera una clave SMTP y anota:
   - `SMTP_HOST` (ej. `smtp-relay.brevo.com`)
   - `SMTP_PORT` (`587`)
   - `SMTP_USERNAME`
   - `SMTP_PASSWORD`
   - `SMTP_FROM_EMAIL` (ej. `deberes@getidiomas.es`)
   - `SMTP_USE_TLS=true`

---

## 6. Paso 5: Clonar el proyecto y preparar archivos de producción

### 6.1. Descargar el código en `/opt/get-idiomas`
```bash
sudo mkdir -p /opt/get-idiomas
sudo chown deploy:deploy /opt/get-idiomas
cd /opt/get-idiomas

git clone <URL_DE_TU_REPOSITORIO_GIT> .
```
*(Si el repositorio es privado, configura una **Deploy Key** SSH de solo lectura en GitHub/GitLab para el servidor).*

### 6.2. Ajustes críticos respecto al entorno de desarrollo

El `docker-compose.yml` y `frontend/Dockerfile` del repositorio están orientados a desarrollo local. Antes de desplegar en producción, aplica estos **3 archivos de producción** (sin romper el entorno local):

#### A. Configuración Nginx para el SPA del Frontend (`frontend/nginx.prod.conf`)
React Router usa rutas dinámicas (`/homework`, `/hw/<token>`, `/family-report/<token>`, `/parent`). Sin `try_files`, recargar cualquier ruta o abrir un enlace mágico devolvería **404 Not Found**.

Crea `/opt/get-idiomas/frontend/nginx.prod.conf`:
```nginx
server {
    listen 80;
    server_name _;

    root /usr/share/nginx/html;
    index index.html;

    # Compresión gzip
    gzip on;
    gzip_types text/plain text/css application/json application/javascript text/xml application/xml image/svg+xml;
    gzip_min_length 1024;

    # Caché larga para assets compilados con hash por Vite
    location /assets/ {
        expires 1y;
        add_header Cache-Control "public, immutable";
    }

    # SPA fallback: cualquier ruta desconocida sirve index.html
    location / {
        try_files $uri $uri/ /index.html;
        add_header Cache-Control "no-cache";
    }
}
```

#### B. Dockerfile de producción del Frontend (`frontend/Dockerfile.prod`)
Vite inyecta `VITE_API_BASE_URL` en **tiempo de compilación** (`npm run build`), no en tiempo de ejecución. Crea `/opt/get-idiomas/frontend/Dockerfile.prod`:

```dockerfile
FROM node:20-alpine AS builder

WORKDIR /app
COPY package*.json ./
RUN npm ci

COPY . .

ARG VITE_API_BASE_URL
ARG VITE_ALLOW_PREVIOUS_DAYS_PRACTICE=true
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL
ENV VITE_ALLOW_PREVIOUS_DAYS_PRACTICE=$VITE_ALLOW_PREVIOUS_DAYS_PRACTICE

RUN npm run build

FROM nginx:alpine
COPY nginx.prod.conf /etc/nginx/conf.d/default.conf
COPY --from=builder /app/dist /usr/share/nginx/html
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
```

#### C. Archivo `docker-compose.prod.yml`
Este archivo:
- **No expone** PostgreSQL (`5432`), Redis (`6379`) ni `ai_service` (`8001`) al exterior.
- Expone `frontend` y `backend` únicamente en `127.0.0.1` (localhost) para que solo el proxy inverso del servidor pueda acceder a ellos.
- Pasa todas las variables críticas (`JWT_SECRET_KEY`, `INTERNAL_API_KEY`, `SMTP_*`, claves LLM, `FRONTEND_PUBLIC_BASE_URL`, etc.).
- Ejecuta Uvicorn con múltiples workers y limita el tamaño de logs de Docker.

Crea `/opt/get-idiomas/docker-compose.prod.yml`:
```yaml
services:
  postgres:
    image: postgres:16-alpine
    container_name: get_postgres
    restart: unless-stopped
    env_file: .env.production
    environment:
      POSTGRES_USER: ${POSTGRES_USER}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
      POSTGRES_DB: ${POSTGRES_DB}
    volumes:
      - postgres_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER} -d ${POSTGRES_DB}"]
      interval: 10s
      timeout: 5s
      retries: 5
    logging:
      driver: "json-file"
      options:
        max-size: "10m"
        max-file: "3"
    networks:
      - get_network

  redis:
    image: redis:7-alpine
    container_name: get_redis
    restart: unless-stopped
    command: ["redis-server", "--appendonly", "yes", "--requirepass", "${REDIS_PASSWORD}"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "-a", "${REDIS_PASSWORD}", "ping"]
      interval: 10s
      timeout: 5s
      retries: 5
    logging:
      driver: "json-file"
      options:
        max-size: "10m"
        max-file: "3"
    networks:
      - get_network

  ai_service:
    build:
      context: ./ai_service
      dockerfile: Dockerfile
    container_name: get_ai_service
    restart: unless-stopped
    command: ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001", "--workers", "2"]
    env_file: .env.production
    environment:
      ENVIRONMENT: production
      INTERNAL_API_KEY: ${AI_SERVICE_INTERNAL_API_KEY}
      ENFORCE_ZDR: "true"
      SANITIZE_PII: "true"
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8001/health"]
      interval: 15s
      timeout: 5s
      retries: 5
    logging:
      driver: "json-file"
      options:
        max-size: "20m"
        max-file: "5"
    networks:
      - get_network

  backend:
    build:
      context: ./backend
      dockerfile: Dockerfile
    container_name: get_backend
    restart: unless-stopped
    command: ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2", "--proxy-headers", "--forwarded-allow-ips", "*"]
    env_file: .env.production
    environment:
      ENVIRONMENT: production
    ports:
      - "127.0.0.1:8000:8000"
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_healthy
      ai_service:
        condition: service_healthy
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 15s
      timeout: 5s
      retries: 5
    logging:
      driver: "json-file"
      options:
        max-size: "20m"
        max-file: "5"
    networks:
      - get_network

  celery_worker:
    build:
      context: ./backend
      dockerfile: Dockerfile
    container_name: get_celery_worker
    restart: unless-stopped
    command: ["celery", "-A", "app.core.celery_app:celery_app", "worker", "--loglevel=info", "--concurrency=2"]
    env_file: .env.production
    environment:
      ENVIRONMENT: production
      TZ: Europe/Madrid
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_healthy
      ai_service:
        condition: service_healthy
    logging:
      driver: "json-file"
      options:
        max-size: "20m"
        max-file: "5"
    networks:
      - get_network

  celery_beat:
    build:
      context: ./backend
      dockerfile: Dockerfile
    container_name: get_celery_beat
    restart: unless-stopped
    command: ["celery", "-A", "app.core.celery_app:celery_app", "beat", "--loglevel=info", "--schedule=/var/lib/celery/celerybeat-schedule"]
    env_file: .env.production
    environment:
      ENVIRONMENT: production
      TZ: Europe/Madrid
    volumes:
      - celery_beat_data:/var/lib/celery
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_healthy
      celery_worker:
        condition: service_started
    logging:
      driver: "json-file"
      options:
        max-size: "10m"
        max-file: "3"
    networks:
      - get_network

  frontend:
    build:
      context: ./frontend
      dockerfile: Dockerfile.prod
      args:
        VITE_API_BASE_URL: https://${APP_DOMAIN}
        VITE_ALLOW_PREVIOUS_DAYS_PRACTICE: "true"
    container_name: get_frontend
    restart: unless-stopped
    ports:
      - "127.0.0.1:3000:80"
    depends_on:
      backend:
        condition: service_healthy
    logging:
      driver: "json-file"
      options:
        max-size: "10m"
        max-file: "3"
    networks:
      - get_network

volumes:
  postgres_data:
  redis_data:
  celery_beat_data:

networks:
  get_network:
    driver: bridge
```

> **Nota sobre `celery_beat`:** El volumen `celery_beat_data` evita que la planificación de tareas periódicas se reinicie o duplique al recrear contenedores.

---

## 7. Paso 6: Variables de entorno y generación de secretos

### 7.1. Generar claves criptográficas fuertes
Ejecuta estos comandos en el servidor y guarda temporalmente los valores generados:
```bash
echo "JWT_SECRET_KEY=$(openssl rand -hex 32)"
echo "AI_SERVICE_INTERNAL_API_KEY=$(openssl rand -hex 32)"
echo "POSTGRES_PASSWORD=$(openssl rand -hex 24)"
echo "REDIS_PASSWORD=$(openssl rand -hex 24)"
```

> **Muy importante:** En `ENVIRONMENT=production`, `ai_service` **rechaza cualquier petición si `INTERNAL_API_KEY` está vacía** (`ai_service/app/core/internal_auth.py`). El `docker-compose.prod.yml` anterior mapea automáticamente `INTERNAL_API_KEY: ${AI_SERVICE_INTERNAL_API_KEY}` para garantizar que ambos servicios compartan exactamente el mismo secreto.

### 7.2. Crear `/opt/get-idiomas/.env.production`
Sustituye `app.getidiomas.es` y los secretos por los tuyos:

```dotenv
# ==============================================================================
# PRODUCCIÓN — GET IDIOMAS
# ==============================================================================
APP_DOMAIN=app.getidiomas.es

# Aplicación
ENVIRONMENT=production
PROJECT_NAME="Get Idiomas"
VERSION="1.0.0"
API_V1_STR="/api/v1"
LOG_LEVEL="INFO"

# Base de datos PostgreSQL 16 (solo caracteres alfanuméricos en la contraseña para evitar problemas de URL)
POSTGRES_HOST=postgres
POSTGRES_PORT=5432
POSTGRES_USER=get_idiomas_app
POSTGRES_PASSWORD=<PEGA_POSTGRES_PASSWORD>
POSTGRES_DB=get_idiomas_prod
DATABASE_URL=postgresql+asyncpg://get_idiomas_app:<PEGA_POSTGRES_PASSWORD>@postgres:5432/get_idiomas_prod
DB_ECHO=false

# Redis 7 y Celery
REDIS_PASSWORD=<PEGA_REDIS_PASSWORD>
REDIS_URL=redis://:<PEGA_REDIS_PASSWORD>@redis:6379/0
CELERY_BROKER_URL=redis://:<PEGA_REDIS_PASSWORD>@redis:6379/0
CELERY_RESULT_BACKEND=redis://:<PEGA_REDIS_PASSWORD>@redis:6379/0
CELERY_TASK_ALWAYS_EAGER=false

# Seguridad y CORS
ALLOWED_ORIGINS=["https://app.getidiomas.es"]
FRONTEND_PUBLIC_BASE_URL=https://app.getidiomas.es
JWT_SECRET_KEY=<PEGA_JWT_SECRET_KEY>
JWT_ALGORITHM=HS256
JWT_ACCESS_TOKEN_EXPIRE_MINUTES=480

# Comunicación interna Backend <-> AI Service
AI_SERVICE_URL=http://ai_service:8001
AI_SERVICE_INTERNAL_API_KEY=<PEGA_AI_SERVICE_INTERNAL_API_KEY>
AI_SERVICE_TIMEOUT_SECONDS=60
HOMEWORK_TOKEN_TTL_DAYS=10

# Correo SMTP (Informes semanales a familias)
SMTP_HOST=smtp-relay.brevo.com
SMTP_PORT=587
SMTP_USERNAME=<TU_USUARIO_SMTP>
SMTP_PASSWORD=<TU_CLAVE_SMTP>
SMTP_FROM_EMAIL=deberes@getidiomas.es
SMTP_USE_TLS=true

# Servicio de IA (LLM con Zero Data Retention)
# Opciones válidas: gemini | openai | anthropic
LLM_PROVIDER=gemini
LLM_MODEL_NAME=gemini-2.5-flash
INGEST_LLM_MODEL_NAME=gemini-2.5-flash
LLM_TIMEOUT_SECONDS=60
GEMINI_API_KEY=<TU_GEMINI_API_KEY>
OPENAI_API_KEY=
ANTHROPIC_API_KEY=
ENFORCE_ZDR=true
SANITIZE_PII=true
AI_DETECTION_THRESHOLD=0.70
```

### 7.3. Proteger el archivo de secretos
```bash
chmod 600 /opt/get-idiomas/.env.production
```
*(Verifica que `.env.production` nunca se suba a Git; si hace falta, añádelo a `.gitignore`).*

---

## 8. Paso 7: Proxy inverso y certificados SSL/HTTPS

Recomendamos **Caddy** porque obtiene y renueva automáticamente los certificados TLS de Let's Encrypt sin configuración manual de Certbot ni cronjobs.

### 8.1. Instalar Caddy en el servidor
```bash
sudo apt install -y debian-keyring debian-archive-keyring apt-transport-https
curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' | sudo gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' | sudo tee /etc/apt/sources.list.d/caddy-stable.list
sudo apt update
sudo apt install -y caddy
```

### 8.2. Configurar `/etc/caddy/Caddyfile`
Esta configuración:
- Redirige todo tráfico HTTP (`80`) a HTTPS (`443`) automáticamente.
- Enruta `/api/*` y `/health` al backend (`127.0.0.1:8000`).
- Enruta el resto (`/`, `/homework`, `/hw/*`, `/family-report/*`, `/parent`) al frontend (`127.0.0.1:3000`).
- Bloquea en producción la exposición pública de `/docs`, `/redoc` y `/api/v1/openapi.json` (opcional pero recomendado).
- Permite subidas de hasta **50 MB** (necesario para carga de booklets PDF de hasta 40 MB y fotos de redacciones de hasta 15 MB).
- Añade cabeceras HTTP de seguridad (HSTS, X-Frame-Options, Referrer-Policy).

```bash
sudo tee /etc/caddy/Caddyfile > /dev/null <<'EOF'
app.getidiomas.es {
    encode zstd gzip

    # Límite de subida para Booklets PDF (40 MB máx.) y fotos OCR (15 MB máx.)
    request_body {
        max_size 50MB
    }

    # Cabeceras de seguridad recomendadas
    header {
        Strict-Transport-Security "max-age=31536000; includeSubDomains; preload"
        X-Content-Type-Options "nosniff"
        X-Frame-Options "DENY"
        Referrer-Policy "strict-origin-when-cross-origin"
        -Server
    }

    # Bloquear Swagger/ReDoc públicos en producción
    @blocked_docs path /docs* /redoc* /api/v1/openapi.json
    respond @blocked_docs 404

    # Backend API y Healthcheck
    @api path /api/* /health
    handle @api {
        reverse_proxy 127.0.0.1:8000 {
            transport http {
                read_timeout 120s
                write_timeout 120s
            }
        }
    }

    # Frontend React SPA
    handle {
        reverse_proxy 127.0.0.1:3000
    }
}
EOF

sudo caddy validate --config /etc/caddy/Caddyfile
sudo systemctl reload caddy
```

*(Si prefieres **Nginx + Certbot**, puedes replicar exactamente las mismas reglas con `client_max_body_size 50M;`, `proxy_pass http://127.0.0.1:8000;` en `location /api/` y `location = /health`, `proxy_pass http://127.0.0.1:3000;` en `location /`, y ejecutar `sudo certbot --nginx -d app.getidiomas.es`).*

### 8.3. Acceso seguro al Backoffice SuperAdmin y herramientas Docker (Dozzle + Flower)
1. **Backoffice web (`/backoffice`)**: integrado en `https://app.getidiomas.es/backoffice`, accesible **exclusivamente** con una cuenta de rol `superadmin` (JWT de corta duración + bloqueo de escalada desde cuentas `admin`).
2. **Logs en vivo (Dozzle) y colas Celery (Flower)**: en `docker-compose.yml` ambos contenedores se enlazan **únicamente a `127.0.0.1`** (`127.0.0.1:8888` y `127.0.0.1:5555`) y Dozzle monta `/var/run/docker.sock:ro` con `DOZZLE_ENABLE_ACTIONS=false` (estrictamente solo lectura).
   - **Opción recomendada (Cero superficie pública):** acceder vía **Tailscale VPN** sin exponer ningún subdominio.
   - **Opción vía subdominio web protegido (`ops.getidiomas.es`):** añade un bloque en `/etc/caddy/Caddyfile` protegido con `basic_auth` (hash bcrypt generado con `caddy hash-password`) o delante de **Cloudflare Access**:
   ```caddy
   ops.getidiomas.es {
       basic_auth {
           superadmin $2a$14$<HASH_GENERADO_CON_CADDY_HASH_PASSWORD>
       }
       handle_path /logs/* {
           reverse_proxy 127.0.0.1:8888
       }
       handle_path /celery/* {
           reverse_proxy 127.0.0.1:5555
       }
   }
   ```
   Y define en `.env.production`:
   ```dotenv
   DOZZLE_PUBLIC_URL=https://ops.getidiomas.es/logs/
   FLOWER_PUBLIC_URL=https://ops.getidiomas.es/celery/
   DOZZLE_BASE=/logs
   FLOWER_URL_PREFIX=celery
   ```

---

## 9. Paso 8: Despliegue, migraciones e inicialización de datos

### 9.1. Construir y arrancar toda la pila
```bash
cd /opt/get-idiomas
docker compose --env-file .env.production -f docker-compose.prod.yml up -d --build
```

Comprueba que todos los contenedores estén en estado `Up (healthy)`:
```bash
docker compose --env-file .env.production -f docker-compose.prod.yml ps
```

### 9.2. Ejecutar las migraciones de base de datos (Alembic)
```bash
docker compose --env-file .env.production -f docker-compose.prod.yml \
  exec backend alembic upgrade head
```

### 9.3. Cargar el currículo base (idempotente)
Si vas a utilizar el perfil curricular `GET 3` incluido en el proyecto:
```bash
docker compose --env-file .env.production -f docker-compose.prod.yml \
  exec backend python -m app.homework.seeds.loader \
  --file app/homework/seeds/get3_curriculum.json
```
*(El resto de niveles y booklets podrás cargarlos después visualmente desde la web en **Currículos** con el rol Dirección, o con el CLI `app.homework.seeds.ingest_cli`).*

*(Opcional — si vas a habilitar el módulo de Corrección de Writing Cambridge)*:
```bash
docker compose --env-file .env.production -f docker-compose.prod.yml exec backend python - <<'EOF'
import asyncio
from app.core.database import AsyncSessionLocal
from app.core.seed_rubrics import seed_default_rubrics

async def main() -> None:
    async with AsyncSessionLocal() as session:
        rubrics = await seed_default_rubrics(session)
        print(f"Rúbricas Cambridge listas: {len(rubrics)}")

asyncio.run(main())
EOF
```

### 9.4. Crear la primera cuenta de Dirección (`admin`)
> **Política institucional:** la contraseña inicial de cada usuario es su **DNI** (almacenada siempre cifrada con `scrypt`).

Ejecuta este comando en el contenedor `backend` sustituyendo los datos del administrador real:
```bash
docker compose --env-file .env.production -f docker-compose.prod.yml exec backend python - <<'EOF'
import asyncio
from sqlalchemy import select
from app.core.database import AsyncSessionLocal
from app.core.security import hash_password
from app.models.academic import User, UserRole

ADMIN_EMAIL = "direccion@getidiomas.es"
ADMIN_FIRST_NAME = "Dirección"
ADMIN_FULL_NAME = "Dirección Get Idiomas"
ADMIN_INITIAL_DNI = "12345678A"  # Sustituir por el DNI real

async def create_initial_admin() -> None:
    async with AsyncSessionLocal() as session:
        existing = await session.scalar(select(User).where(User.email == ADMIN_EMAIL))
        if existing:
            print(f"El usuario {ADMIN_EMAIL} ya existe.")
            return
        admin = User(
            email=ADMIN_EMAIL,
            first_name=ADMIN_FIRST_NAME,
            full_name=ADMIN_FULL_NAME,
            password_hash=hash_password(ADMIN_INITIAL_DNI),
            role=UserRole.ADMIN,
            is_active=True,
        )
        session.add(admin)
        await session.commit()
        print(f"Administrador creado correctamente: {ADMIN_EMAIL}")

asyncio.run(create_initial_admin())
EOF
```

> **Nunca ejecutes `seed_demo.py` en producción**, ya que inserta usuarios, cursos y datos ficticios de demostración.

---

## 10. Paso 9: Verificación post-despliegue (Checklist de pruebas)

Realiza estas comprobaciones antes de invitar a docentes y familias:

1. **HTTPS y salud del backend:**
   ```bash
   curl -i https://app.getidiomas.es/health
   ```
   Debe devolver HTTP `200 OK` con estado saludable de la base de datos y certificado SSL válido.
2. **Aislamiento de servicios internos:**
   Desde fuera del servidor (tu equipo local), confirma que **no responden**:
   - `nc -zv <IP_DEL_SERVIDOR> 5432` (PostgreSQL bloqueado)
   - `nc -zv <IP_DEL_SERVIDOR> 6379` (Redis bloqueado)
   - `nc -zv <IP_DEL_SERVIDOR> 8000` (Backend directo bloqueado)
   - `nc -zv <IP_DEL_SERVIDOR> 8001` (AI Service bloqueado)
3. **Acceso web y enrutado SPA:**
   - Abre `https://app.getidiomas.es/login` e inicia sesión con el usuario `admin`.
   - Navega a `/users`, `/courses`, `/curriculum`, `/homework` y pulsa **F5 (recargar)** en cada una: ninguna debe dar error 404.
4. **Flujo completo de Deberes IA (prueba con un curso de pruebas):**
   - Crea un curso de prueba, un docente y un alumno de prueba (contraseña inicial = DNI).
   - Marca 2 ítems en el checklist semanal y pulsa **Publicar deberes de la semana**.
   - Revisa los logs de `celery_worker` y `ai_service` para verificar que la generación del Pack Día 1 se completa sin errores y usando el proveedor LLM real (no `mock`):
     ```bash
     docker compose --env-file .env.production -f docker-compose.prod.yml logs -f --tail=50 celery_worker ai_service
     ```
   - Copia el enlace mágico (`/hw/<token>`) y ábrelo en una ventana de incógnito: completa un ejercicio y comprueba que se guardan estrellas y racha.
5. **Verificación de Celery Beat:**
   ```bash
   docker compose --env-file .env.production -f docker-compose.prod.yml logs --tail=30 celery_beat
   ```
   Confirma que la hora en logs corresponde a `Europe/Madrid` y que no hay errores de conexión con Redis.
6. **Prueba de envío SMTP:**
   Desde la pestaña **Resúmenes para familias**, prueba a enviar un informe a un correo propio y verifica que llega a la bandeja de entrada (no a spam) y que el enlace `https://app.getidiomas.es/family-report/<token>` abre correctamente desde el móvil.
7. **Limpia los datos de prueba** desactivando el usuario/curso ficticio una vez validado.

---

## 11. Paso 10: Copias de seguridad (Backups), monitorización y actualizaciones

### 11.1. Backup diario automático de PostgreSQL
Crea un script de copia diaria con retención de 30 días (y copia externa a otro proveedor/bucket para protegerte ante pérdida total del servidor):

```bash
sudo mkdir -p /opt/backups/postgres
sudo chown deploy:deploy /opt/backups/postgres

cat <<'EOF' > /opt/get-idiomas/backup_db.sh
#!/usr/bin/env bash
set -euo pipefail

cd /opt/get-idiomas
source .env.production

TIMESTAMP=$(date +"%Y-%m-%d_%H-%M-%S")
BACKUP_FILE="/opt/backups/postgres/get_idiomas_${TIMESTAMP}.sql.gz"

docker compose --env-file .env.production -f docker-compose.prod.yml exec -T postgres \
  pg_dump -U "${POSTGRES_USER}" -d "${POSTGRES_DB}" --clean --if-exists | gzip > "${BACKUP_FILE}"

chmod 600 "${BACKUP_FILE}"

# Eliminar backups locales con más de 30 días
find /opt/backups/postgres -type f -name "*.sql.gz" -mtime +30 -delete

# (Recomendado) Sincronizar a almacenamiento externo cifrado con rclone:
# rclone copy "${BACKUP_FILE}" remote_b2:get-idiomas-backups/postgres/
EOF

chmod +x /opt/get-idiomas/backup_db.sh
```

Prográmalo en `crontab -e` para ejecutarse todos los días a las **02:15** (antes de la pregeneración nocturna de las 03:00):
```cron
15 2 * * * /opt/get-idiomas/backup_db.sh >> /opt/backups/postgres/backup.log 2>&1
```

> **Regla de oro:** Un backup que nunca se ha probado no es un backup. Haz al menos una prueba trimestral de restauración en un entorno temporal:
> ```bash
> gunzip -c /opt/backups/postgres/<archivo>.sql.gz | \
>   docker compose --env-file .env.production -f docker-compose.prod.yml exec -T postgres \
>   psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"
> ```

### 11.2. Monitorización básica
- **Disponibilidad externa (Uptime):** Configura un monitor gratuito en **UptimeRobot**, **Better Stack** o **Healthchecks.io** que haga `GET https://app.getidiomas.es/health` cada 5 minutos y envíe aviso por email/Telegram si falla.
- **Espacio en disco y recursos:** Revisa periódicamente `df -h`, `free -h` y `docker stats --no-stream`.
- **Consumo de IA:** Revisa las alertas de presupuesto en el proveedor de LLM y el registro interno de consumo en el backend (`/api/v1/consumption`).

### 11.3. Cómo desplegar nuevas versiones (Actualizaciones)
Cada vez que publiques una nueva versión en Git:
```bash
cd /opt/get-idiomas

# 1. Hacer backup preventivo de la base de datos
./backup_db.sh

# 2. Descargar cambios
git pull origin main

# 3. Reconstruir y reiniciar servicios
docker compose --env-file .env.production -f docker-compose.prod.yml up -d --build

# 4. Aplicar nuevas migraciones si existen
docker compose --env-file .env.production -f docker-compose.prod.yml exec backend alembic upgrade head

# 5. Verificar estado
docker compose --env-file .env.production -f docker-compose.prod.yml ps
curl -fsS https://app.getidiomas.es/health
```

---

## 12. Paso 11: Cumplimiento RGPD / LOPDGDD para academias con menores

Antes de dar de alta alumnos reales en España, verifica estos puntos legales y organizativos:

- [ ] **Contratos de Encargo de Tratamiento (DPA):** Firmados/aceptados con el proveedor del VPS (en la UE), el proveedor de correo SMTP y el proveedor de IA (verificando expresamente la cláusula de **Zero Data Retention / No Training**).
- [ ] **Consentimiento informado y LOPDGDD Art. 7:** Recoger autorización de madre/padre/tutor legal para alumnos **menores de 14 años** antes de crear sus cuentas o generar deberes personalizados.
- [ ] **Registro de Actividades de Tratamiento (RAT) y Política de Privacidad:** Informar a familias y docentes sobre el uso de IA educativa con anonimización previa (`SANITIZE_PII=true`) y cero retención (`ENFORCE_ZDR=true`).
- [ ] **Política de contraseñas y bajas:** Recordar a usuarios adultos cambiar su contraseña inicial (DNI) o gestionarlo vía Dirección, y desactivar inmediatamente las cuentas de docentes o alumnos que causen baja.
- [ ] **Cifrado de backups externos:** Si copias los volcados SQL a la nube externa (S3/B2), activa cifrado en reposo (p. ej. `rclone crypt`).

---

## 13. Resolución de problemas frecuentes

| Síntoma | Causa habitual | Solución |
|---|---|---|
| **Error 404 al recargar `/homework` o abrir `/hw/<token>`** | Nginx del frontend no tiene `try_files $uri $uri/ /index.html;` | Verifica que `frontend` se construyó con `Dockerfile.prod` y `nginx.prod.conf`. |
| **El frontend intenta llamar a `http://localhost:8000`** | No se pasó `VITE_API_BASE_URL` durante `docker compose build` | Reconstruye `frontend` con `--no-cache` asegurándote de que `APP_DOMAIN` está definido en `.env.production`. |
| **Error de CORS en el navegador** | `ALLOWED_ORIGINS` no coincide exactamente con el dominio HTTPS | Revisa que `ALLOWED_ORIGINS=["https://app.getidiomas.es"]` incluya `https://` y no tenga barra final `/`. |
| **Fallos en generación de deberes (`401/403` interno)** | `INTERNAL_API_KEY` en `ai_service` vacía o distinta a `AI_SERVICE_INTERNAL_API_KEY` en `backend` | Comprueba ambos valores y reinicia `ai_service`, `backend` y `celery_worker`. |
| **Los packs nocturnos o resúmenes del domingo no se generan** | `celery_worker` o `celery_beat` caídos o con zona horaria incorrecta | Revisa `docker compose logs celery_beat celery_worker` y confirma `TZ=Europe/Madrid`. |
| **Error 413 al subir un Booklet PDF** | Límite de tamaño de petición en el proxy inverso | Verifica `max_size 50MB` en Caddy (o `client_max_body_size 50M;` en Nginx). |
