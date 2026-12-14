# Aurora 2024 — Creador de Personajes D&D 5e (2024 · 2014 · Homebrew)

Aplicación de escritorio responsiva inspirada en **Aurora Character Builder**, compatible con **D&D Edición 2024 (5.5e)**, **D&D Edición 2014 (5e Clásico)** y **Contenido Homebrew** utilizando los datos estructurados de **https://5e.tools** (incluyendo *D&D Beyond Drops* y el repositorio comunitario de Homebrew de 5e.tools).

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
- **Compendio Multi-Edición de 5e.tools con División Visual (`2024` · `2014` · `Homebrew`)**:
  - **103+ Fuentes organizadas en 3 divisiones independientes** (`Oficial 2024`, `Oficial 2014` y `Homebrew`), con insignias de color y filtros por edición en todos los catálogos, además de importador de archivos `.json` propios y buscador/instalador directo desde el repositorio online Homebrew de 5e.tools (*1.300+ paquetes*).
  - **282+ Especies y Subrazas** (`2024`, `2014` y `Homebrew`) con linajes, ancestros, bonos raciales clásicos 2014 o regla flexible 2024/Tasha, y dotes iniciales libres (*Humano 2024*, *Humano Variante 2014*, *Custom Lineage*).
  - **193+ Trasfondos** con mejoras de característica 2024 (`+2/+1` o `+1/+1/+1`), dotes de origen automáticas y rasgos de trasfondo clásicos 2014/Homebrew.
  - **44+ Clases (Niveles 1–20)** y **434+ Subclases** (*Oficiales 2024*, *Oficiales 2014* con retrocompatibilidad automática en clases 2024, y clases Homebrew como *Blood Hunter*, *Illrigger*, *Psion* y *Pugilist*), con menús integrados de **Maestrías de Armas (*Weapon Mastery*)**, **Estilos de Pelea**, **Invocaciones Sobrenaturales**, **Metamagia**, **Maniobras**, **Infusiones de Artífice**, **Pericia (*Expertise*)**, **Órdenes Divinas/Primigenias** y sub-opciones anidadas.
  - **364+ Dotes** (*Origin*, *General 2024/2014*, *Fighting Style*, *Epic Boon*, *Planar Pact*, *Dragonmark*, *Dark Gifts*, *Homebrew*) y cálculo automático de fórmulas especiales de CA.
  - **3.434+ Objetos y Equipo** (armas con maestría, armaduras, escudos, equipo mundano y objetos mágicos 2024, 2014 y Homebrew con sintonización).
  - **1.091+ Conjuros** filtrables por edición, lista de clase, nivel, escuela, ritual y concentración.
- **Interfaz 100% Responsiva**:
  - Se adapta automáticamente a pantallas anchas, laptops compactas, división a media pantalla, monitores verticales y ventanas pequeñas con panel lateral plegable (`☰ Ficha`).
- **Triple sistema organizado de guardado y exportación (`characters/`)**:
  - `characters/saves/` — Personajes editables (`.aurora2024.json`).
  - `characters/pdfs/` — Hojas de personaje multipágina **completas y sin resumir** (`.pdf`), incluyendo el texto íntegro, listas y tablas de todos los rasgos, dotes, propiedades de maestría, objetos especiales, biografía y grimorio completo de conjuros.
  - `characters/roll20/` — Archivos `.json` (`schema_version: 1`, hoja oficial **D&D 2024 by Roll20** `dnd2024byroll20` / `sheetVersion: 25`) 100% compatibles para importar directamente en **Roll20**.
  - `characters/portraits/` — Retratos personalizados subidos por el usuario.
- **Galería de imágenes integrada y autónoma (`images/`)**:
  - `images/portraits/` — 211 retratos de personajes incluidos directamente en el proyecto (sin depender de tener instalado Aurora Character Builder).
  - `images/companions/` — 47 retratos de compañeros y familiares.
  - `images/symbols/` — 66 símbolos de deidades y marcas dracónicas.
