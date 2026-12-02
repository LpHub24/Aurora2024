# Aurora 2024 — Creador de Personajes D&D 5.5e / 2024

Aplicación de escritorio inspirada en **Aurora Character Builder**, diseñada exclusivamente para **D&D 5.5e / Edición 2024** utilizando los datos estructurados de **https://5e.tools** (incluyendo *D&D Beyond Drops*).

## Requisitos e instalación

Requiere **Python 3.10+**. Instala las dependencias con:
```powershell
pip install -r requirements.txt
```

## Cómo iniciar la aplicación

### Opción 1: Ejecutable ligero en la raíz (con Python instalado)
Haz doble clic en:
- **`Aurora 2024.exe`** *(abre la ventana nativa de escritorio con icono propio y sin consola)*

### Opción 2: Versión autónoma portable (sin necesitar Python)
Para compartir la aplicación con jugadores que **no tengan Python instalado**, usa la carpeta compilada en:
- **`dist/Aurora 2024/Aurora 2024.exe`**

*(Puedes recompilar ambos ejecutables en cualquier momento con `python scripts/build_exe.py`).*

O desde terminal:
```powershell
python app.py
```
*(Opcional: `python app.py --browser` para abrir en tu navegador web predeterminado).*

## Características incluidas
- **Compendio D&D 2024 de 5e.tools + D&D Beyond Drops**:
  - **45 Especies** (`XPHB`, `EFA`, `LFL`, `RHW`, `ABH`, etc.) con linajes élficos/infernales, ancestros dracónicos/gigantes y dote versátil de Humano.
  - **75 Trasfondos** con mejoras de característica 2024 (`+2/+1` o `+1/+1/+1`) y dotes de origen automáticas (incluyendo *Pact Seeker* y dotes de pacto planar).
  - **Clases Oficiales 2024 (Niveles 1–20)** y **87 Subclases** actualizadas, con menús integrados de **Maestrías de Armas (*Weapon Mastery*)**, **Estilos de Pelea**, **Invocaciones Sobrenaturales**, **Metamagia**, **Maniobras**, **Pericia (*Expertise*)**, **Órdenes Divinas/Primigenias** y sub-opciones anidadas (*Pact of the Tome*, *Lessons of the First Ones*, *Magic Initiate*, etc.).
  - **225 Dotes 2024** (*Origin*, *General*, *Fighting Style*, *Epic Boon*, *Planar Pact*, *Dragonmark*, *Dark Gifts*) y cálculo automático de fórmulas especiales de CA (como *Infernal Bulwark*, *Armor of Shadows*, *College of Dance*, *Draconic Sorcery*, etc.).
  - **1.024 Objetos y Equipo** (armas con maestría, armaduras, escudos, equipo mundano y objetos mágicos 2024 con sintonización).
  - **525 Conjuros 2024** filtrables por lista de clase, nivel, escuela, ritual y concentración.
- **Triple sistema organizado de guardado y exportación (`characters/`)**:
  - `characters/saves/` — Personajes editables (`.aurora2024.json`).
  - `characters/pdfs/` — Hojas de personaje multipágina listas para mesa (`.pdf`).
  - `characters/roll20/` — Archivos `.json` (`schema_version: 1`, hoja oficial **D&D 2024 by Roll20** `dnd2024byroll20` / `sheetVersion: 25`) 100% compatibles para importar directamente en **Roll20**.
  - `characters/portraits/` — Retratos personalizados subidos por el usuario.
- **Galería de imágenes integrada y autónoma (`images/`)**:
  - `images/portraits/` — 211 retratos de personajes incluidos directamente en el proyecto (sin depender de tener instalado Aurora Character Builder).
  - `images/companions/` — 47 retratos de compañeros y familiares.
  - `images/symbols/` — 66 símbolos de deidades y marcas dracónicas.
