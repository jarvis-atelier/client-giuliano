# Documentación — AutoBit PMV

Esta carpeta contiene los documentos clave para presentar y operar la plataforma.

## Archivos

| Archivo | Para qué sirve |
|---|---|
| **`MANUAL_USUARIO.md`** | Manual completo de usuario por rol (usuario / taller / tienda / admin). Incluye placeholders de capturas de pantalla. |
| **`PRESENTACION_NOTEBOOKLM.md`** | Documento fuente para subir a NotebookLM y generar **slides de presentación a inversores**. Estructura tipo "abstract + bullets". |
| **`VIDEO_GUION_NOTEBOOKLM.md`** | Documento fuente para subir a NotebookLM y generar un **Video Overview de 2-3 minutos**. Guión narrativo conversacional. |
| **`screens/capture_screens.py`** | Script para auto-capturar todas las pantallas del manual con Playwright. |
| **`screens/`** | Capturas generadas. Vacío hasta correr el script de captura. |

## Cómo usar

### 1. Generar las capturas

```powershell
cd D:\repo\00-omar\GIULIANO
.venv\Scripts\activate

# Asegurate que el server está corriendo
flask db upgrade
flask seed --reset --demo
flask run --port 5009  # en otra terminal

# Instalar Playwright
pip install playwright
playwright install chromium

# Generar capturas (~90 segundos)
python docs/screens/capture_screens.py
```

Los PNG quedan en `docs/screens/`.

### 2. Generar la presentación con NotebookLM

1. Andá a https://notebooklm.google.com
2. Click en **"+ New notebook"**.
3. **Add source** → **Upload file** → seleccioná `PRESENTACION_NOTEBOOKLM.md`.
4. En el panel derecho, opciones disponibles:
   - **Studio → Slides**: genera presentación de slides automáticamente.
   - **Audio Overview**: genera un podcast estilo conversación.
5. Para subir capturas, agregalas como **sources adicionales** (NotebookLM acepta imágenes).

### 3. Generar el video con NotebookLM

1. Mismo notebook (o uno nuevo).
2. **Add source** → `VIDEO_GUION_NOTEBOOKLM.md`.
3. En **Studio**, elegí **Video Overview**.
4. NotebookLM va a generar un video con voz en off siguiendo el guión.
5. Si querés visuales personalizados, agregá las screenshots como sources adicionales.

### 4. Editar el manual de usuario

El manual viene con **placeholders** de capturas tipo:

```markdown
> 📷 **Captura: pantalla de registro**
> ![Pantalla X](screens/03-register.png)
```

Una vez generadas las capturas, esos placeholders se renderizan automáticamente cuando abrís el `.md` en cualquier viewer (VSCode, GitHub, Typora, etc.).

Para exportar el manual a PDF:

```powershell
# Opción 1: con Pandoc
pandoc docs/MANUAL_USUARIO.md -o docs/manual.pdf --pdf-engine=wkhtmltopdf

# Opción 2: desde VSCode con extensión "Markdown PDF"
# Click derecho en el .md → "Markdown PDF: Export (pdf)"
```

## Tono y estilo

- Los 3 documentos están en **español neutro de Latinoamérica**, evitando argentinismos extremos.
- El **manual** es directo y operacional, paso a paso.
- La **presentación** es estratégica con datos y cifras.
- El **guión de video** es conversacional, con pausas y énfasis marcados.

## Versión

- **Plataforma**: PMV Marketplace Automotriz Perú v1.0
- **Última actualización**: 2026-05-05
