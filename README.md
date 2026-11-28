# Prototipo de Agente AML con Gemini API

Prototipo funcional de un **Agente de Cumplimiento AML/CFT (Prevención de Lavado de Dinero)** impulsado por **Google Gemini (`google-genai`)** con *Function Calling* conectado directamente a los datos reales de `dbamlscripote2.sql`.

## Arquitectura del Prototipo

- `etl_load_db.py`: Convierte el dump de SQL Server (`dbamlscripote2.sql`) a una base local SQLite (`aml_data.db`) con índices para consultas instantáneas.
- `aml_tools.py`: Conjunto de 7 herramientas AML que Gemini invoca automáticamente:
  - `resumen_general_aml`: KPIs generales del portafolio y top clientes.
  - `buscar_cliente`: Búsqueda por nombre, `CustomerId` o documento (CI/NIT) en `Transactions`, `uiage` y `uiccc`.
  - `analizar_perfil_cliente`: Perfil KYC, score de riesgo AML (0-100), desviación estadística, pitufeo, horarios nocturnos, múltiples códigos de cliente y contrapartes.
  - `detectar_alertas_aml`: Escaneo por tipología (`desviacion_perfil`, `pitufeo`, `multiples_codigos`, `horario_inusual`, `alto_volumen`).
  - `obtener_transacciones_cliente`: Detalle de operaciones de un cliente.
  - `listar_reglas_y_controles`: Consulta reglas `uiale` y registros de control `uiccc`.
  - `generar_borrador_ros`: Recopila evidencia estructurada para redactar un borrador de ROS (UIF).
- `aml_agent.py`: Orquestador del agente con `google-genai`, historial multi-turno y trazabilidad de herramientas ejecutadas.
- `app.py` + `static/index.html`: Servidor FastAPI y consola web interactiva.
##### MUY IMPORTANTE  DESCARGA LA BASE DATOS####
## TIENE 200MB
```https://drive.google.com/file/d/1ziQOv2b2a57kqTAf1djJqmESPLnLyN6y/view?usp=drive_link    ```

## Cómo ejecutarlo

1. **Instalar dependencias** (ya instaladas en tu entorno):
   ```powershell
   pip install -r requirements.txt
   ```

2. **Configurar tu Gemini API Key** (opcional si prefieres pegarla en la interfaz web):
   Copia `.env.example` a `.env` y coloca tu clave obtenida en [Google AI Studio](https://aistudio.google.com/apikey):
   ```env
   GEMINI_API_KEY=API_KEY
   GEMINI_MODEL=gemini-2.5-flash
   PINECONE_API_KEY=API_KEY
   PINECONE_INDEX_NAME=aml-normativa   
   PINECONE_NAMESPACE=normativa-aml
   PINECONE_CLOUD=aws
   PINECONE_REGION=us-east-1
   ```

3. **Cargar la base de datos SQLite** (ya generada como `aml_data.db`):
   ```powershell
   python etl_load_db.py
   ```

4. **Iniciar el servidor web**:
   ```powershell
   uvicorn app:app --reload --port 8000
   ```
   Luego abre **http://localhost:8000** en tu navegador.
