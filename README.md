Quiero desarrollar un proyecto cuyo objetivo sea recopilar diariamente distintas noticias sobre astronomía o cosmología de distintas fuentes: NASA, ESA, arXiv, Nature, Science, etc.
De todas estas noticias, se filtrarán aquellas que puedan ser duplicadas y las que tengan bajo interés, para ello se usará Gemini para valorar la relevancia de cada una de ellas.
El resultado será enviar cada día entre 1 y 3 noticias, con su título, un resumen por si no queremos leerla y el enlace. Estas noticias serán enviadas mediante un bot en telegram.
Posteriormente, se implementará un sistema de valoración para cada una de las noticias, de ese modo, un agente o un bot podrá tener más información acerca de mis intereses y filtrar mejor las noticias que me lleguen.
La información de las noticias se irá almacenando en una base de datos de PostgreSQL. El código será hecho mediante Python y en inglés.

## Setup & Usage (Phase 0)

### 1. Start PostgreSQL with Docker Compose

```powershell
docker compose up -d
```

### 2. Configure environment variables

Copy `.env.example` to `.env`:

```powershell
Copy-Item .env.example .env
```

### 3. Create the virtual environment and install dependencies

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install -e .
```

### 4. Initialize schema and verify connection

```powershell
python -m misty.storage
pytest
```