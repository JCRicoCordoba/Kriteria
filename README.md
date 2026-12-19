<div align="center">

# Kriteria

**Decisiones multicriterio con el método AHP, claras y justificadas.**

Aplicación de escritorio para Windows y Linux · Interfaz en español e inglés · Funciona sin conexión

![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)
![Windows](https://img.shields.io/badge/Windows-compatible-0078D6?logo=windows&logoColor=white)
![Linux](https://img.shields.io/badge/Linux-compatible-FCC624?logo=linux&logoColor=black)
![Tests](https://img.shields.io/badge/tests-108%20superados-2ea44f)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/capturas/ventana-modelo-oscuro.png">
  <img alt="Editor del modelo en Kriteria" src="docs/capturas/ventana-modelo-claro.png" width="900">
</picture>

</div>

---

## ¿Qué es Kriteria?

Kriteria ayuda a elegir entre varias alternativas cuando hay que tener en cuenta muchos criterios a la vez:
un planeamiento urbanístico, la selección de un proyecto o la compra de un equipo. Se construye la jerarquía de
criterios, se comparan por pares o se valoran directamente, y Kriteria calcula las prioridades, comprueba la
consistencia de los juicios y muestra con figuras **quién gana, por qué y con qué seguridad**.

- 🌳 **Modelo completo y editable**: criterios y subcriterios en varios niveles, alternativas, escalas y justificaciones.
- ⚖️ **Comparaciones por pares** con deslizador de 1 a 9, selector verbal o valor escrito, y sugerencias para mejorar la consistencia.
- 📊 **Resultados al instante**: las figuras se actualizan mientras se edita.
- 🔍 **Sensibilidad a fondo**: peso crítico, nota crítica, SMAA, Sobol y Monte Carlo.
- 🖼️ **Figuras para publicar** en SVG, PNG 2x/3x o PDF vectorial, con tema claro u oscuro.
- 📁 **Excel y CSV**: importa alternativas y valores, y exporta todas las tablas.

## Índice

- [Instalación](#instalación)
- [Uso rápido](#uso-rápido)
- [Galería de figuras](#galería-de-figuras)
- [Análisis de sensibilidad](#análisis-de-sensibilidad)
- [Qué se puede modelar](#qué-se-puede-modelar)
- [Cómo calcula](#cómo-calcula)
- [Pruebas](#pruebas)
- [Estructura del código](#estructura-del-código)
- [Próximos pasos](#próximos-pasos)

---

## Instalación

Hace falta **Python 3.12 o posterior**. Los comandos se ejecutan desde la carpeta del proyecto.

### Windows (PowerShell)

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m kriteria
```

### Linux

```bash
python3 -m venv .venv-linux
.venv-linux/bin/python -m pip install -e ".[dev]"
.venv-linux/bin/python -m kriteria
```

> En Debian y Ubuntu puede hacer falta `sudo apt install python3-venv libxcb-cursor0 libnss3`.

### Programa sin Python

Kriteria también se puede empaquetar como programa que se abre con doble clic y no necesita Python.
Hace falta copiar la carpeta generada entera.

<details>
<summary><b>Crear el programa de Windows</b> (<code>dist\Kriteria\Kriteria.exe</code>)</summary>

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[exe]"
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm tools\kriteria.spec
```

</details>

<details>
<summary><b>Crear el programa de Linux</b> (<code>dist-linux/Kriteria/Kriteria</code>)</summary>

Se crea en Linux y funciona en distribuciones iguales o más recientes que la del equipo donde se crea.

```bash
.venv-linux/bin/python -m pip install -e ".[exe]"
.venv-linux/bin/python -m PyInstaller --noconfirm --distpath dist-linux --workpath build-linux tools/kriteria.spec
sh tools/acceso_linux.sh
```

El último comando añade Kriteria al menú de aplicaciones.

</details>

---

## Uso rápido

1. **Abre Kriteria.** Sin indicar nada se abre un proyecto de ejemplo con datos ficticios.
2. **Pestaña Modelo**: define el objetivo, los criterios y las alternativas. La lista de pendientes señala lo que falta.
3. **Compara o valora**: pesos por pares o directos, y alternativas por pares, con una escala de niveles o con valores directos.
4. **Pestaña Resultados**: ranking, aportes de cada criterio, pesos, consistencia y síntesis.
5. **Pestaña Sensibilidad**: comprueba si la decisión aguanta cambios en los pesos y en las notas.
6. **Exporta** las figuras (SVG, PNG o PDF) y las tablas (Excel) desde el menú **Exportar**.

Atajos de teclado: pulsa **F1**. Deshacer y rehacer no pierden nada, y si la aplicación se cierra de golpe,
al volver a abrirla ofrece recuperar lo que no se había guardado.

### Opciones de arranque

| Opción | Efecto |
|---|---|
| `ruta.json` o `--proyecto ruta.json` | Abre ese proyecto |
| `--nuevo` | Empieza con un proyecto vacío |
| `--tema sistema\|claro\|oscuro` | Tema inicial (también se cambia desde la ventana) |
| `--idioma es\|en` | Idioma inicial (también se cambia desde la ventana) |
| `--comprobar CARPETA` | Recorre todas las vistas, exporta y deja el resultado en `resultado.json` |

---


con siete criterios (viabilidad social, ambiental y económica, ocupación del suelo, recursos, resiliencia y
gobernanza) y tres alternativas. Kriteria reproduce los resultados de la memoria, y las pruebas lo comprueban:

| Alternativa | Prioridad global |
|---|---:|
| 🥇 Alt. 2 · Plan de Reforma Interior (PRI) | **45,40 %** |
| 🥈 Alt. 1 · Plan de Ordenación Urbana (POU) | 36,88 % |
| 🥉 Alt. 0 · No actuación | 17,71 % |

Razón de consistencia de los criterios: **RC = 2,34 %**, muy por debajo del límite del 10 %.



```bash
```

justificaciones de la memoria.

---

## Galería de figuras

| | |
|:---:|:---:|

<details>
<summary><b>Todas las figuras</b></summary>

- **Ranking**: prioridad global de cada alternativa; el tooltip desglosa el aporte de cada criterio.
- **Aportes**: cuánto suma cada criterio a la prioridad de cada alternativa.
- **Pesos**: pesos de los criterios, en orden.
- **Juicios**: matriz de comparación por pares como mapa de calor, con λmáx, IC y RC.
- **Síntesis**: distributiva, ideal normalizada e ideal como rendimiento, una al lado de otra.
- **Jerarquía**: pesos locales y globales de criterios y subcriterios (solo si hay subcriterios).
- **Consistencia**: RC de todas las matrices frente al límite del 10 %.
- **Perfil**: valoración de cada alternativa en cada criterio.
- **Dinámica, Por criterio, Todos los criterios, Valoraciones, SMAA, Sobol y Monte Carlo**: ver
  [Análisis de sensibilidad](#análisis-de-sensibilidad).

La casilla **Tabla** muestra los valores de cualquier figura.

</details>

---

## Análisis de sensibilidad

Kriteria no se queda en mover los pesos: responde a cuatro preguntas.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/capturas/ventana-sensibilidad-oscuro.png">
  <img alt="Sensibilidad por criterio" src="docs/capturas/ventana-sensibilidad-claro.png" width="800">
</picture>

**¿Cuánto tendría que cambiar un peso?**
- **Dinámica**: se arrastran los pesos y las prioridades responden al momento, sin tocar el proyecto.
- **Por criterio**: prioridad de cada alternativa según el peso del criterio elegido. Los círculos marcan empates, y los rellenos, los que cambian el primer puesto.
- **Todos los criterios**: la sensibilidad de todos en una sola figura, con el **peso crítico** exacto de cada uno.

**¿Cuánto tendría que cambiar una nota?**
- **Valoraciones**: para la ganadora, la **nota crítica** a la que dejaría de ganar en cada criterio; para las demás, la nota que necesitarían para ganar.

**¿Quién gana con cualquier reparto de pesos?**
- **SMAA**: 20.000 repartos al azar, sin partir de los del proyecto. Muestra con qué frecuencia queda cada alternativa en cada puesto y qué pesos la hacen ganar. Puede respetar el orden de importancia de los criterios.

**¿Y si los datos no son exactos?**
- **Monte Carlo**: 10.000 simulaciones que varían a la vez pesos y valoraciones, hasta un porcentaje o entre el mínimo y el máximo de cada valoración.
- **Sobol**: ordena los datos por su influencia en la ventaja de la ganadora, y un árbol de decisión resume en reglas cuándo dejaría de ganar.

| Monte Carlo | SMAA | Sobol |
|:---:|:---:|:---:|

---

## Qué se puede modelar

- **Árbol** de criterios en varios niveles: se añaden, renombran, mueven y eliminan. Cada nodo indica si está evaluado, pendiente o con juicios poco consistentes.
- **Pesos** por pares o directos en cada nivel.
- **Por pares**: matriz recíproca, pesos y RC se recalculan con cada juicio. Se sugieren los juicios que más mejorarían la consistencia, con la RC resultante y un aviso si invierten la preferencia.
- **Valoración de alternativas** por pares, con una escala de niveles (rating) o con un valor directo con unidad, sentido (más o menos es mejor) y rango. Cada criterio usa la forma que convenga.
- **Mínimo y máximo** opcionales de cada valoración, para Monte Carlo y Sobol.
- **Escalas** propias del proyecto o guardadas en una biblioteca para reutilizarlas.
- **Justificaciones**: un texto por alternativa y criterio, para el informe.

---

## Cómo calcula

<details>
<summary><b>Detalles del cálculo</b></summary>

- Prioridades por **autovector principal** o por **media geométrica** de filas.
- **Razón de consistencia** (RC) con los índices aleatorios de Saaty; aceptable hasta 0,10.
- Síntesis aditiva **distributiva** (cada criterio suma 1) o **ideal** (la mejor alternativa de cada criterio vale 1). En ambas, el resultado final se normaliza para que sume 1.
- El peso global de un subcriterio es su peso local por el global de su criterio.
- **Sensibilidad por gradiente**: el peso de un criterio va de 0 a 1 y los demás conservan su proporción.
- **Peso crítico**: el peso en el que deja de ganar la alternativa ganadora, hacia abajo y hacia arriba. Es una solución exacta, no un muestreo; si no hay cambio, se indica «sin cambio».
- **Nota crítica**: se cambia una sola nota con todo lo demás fijo. Se indica la primera nota entera que cambia la ganadora y el punto exacto de empate. Un empate no cuenta como victoria.
- **Monte Carlo y Sobol**: distribución triangular con el valor del proyecto como más probable. Sin mínimo y máximo propios, las valoraciones varían respecto a la amplitud de su rango sin salirse de él; sin rango, o por pares, respecto a su propio valor.
- **SMAA**: pesos uniformes entre todos los que suman 1, en cada grupo de criterios.
- **Sobol**: parte de la varianza de la ventaja de la ganadora que explica cada dato, por sí solo (Saltelli) y con sus interacciones (Jansen); estos últimos pueden sumar más del 100 %. Hasta 8.192 simulaciones.
- **Reglas**: árbol de hasta tres condiciones, entrenado con una mitad de las simulaciones y medido con la otra.
- Los tres métodos usan **semilla fija**: el mismo proyecto da siempre el mismo resultado.
- Los proyectos del formato anterior se abren y se convierten al guardarlos.

</details>

---

## Pruebas

```bash
python -m pytest
```

abren una ventana real durante unos segundos; en un Linux sin pantalla, ejecútalas con `xvfb-run`.

---

## Estructura del código

```text
kriteria/core/         modelo editable, cálculo (numpy) y tablas, sin dependencias de interfaz
kriteria/i18n/         textos en inglés; la clave es el texto en español
kriteria/ui/           ventana PySide6, puente QWebChannel, importación y exportación
kriteria/ui/web/       página local: editor, figuras d3 y temas
kriteria/ejemplos/     proyecto de ejemplo, con datos ficticios
ejemplos/              casos de trabajo; no se incluyen en el paquete
tests/                 pruebas del núcleo y de la interfaz
tools/capturas.py      regenera docs/capturas
tools/figuras.py       exporta todas las figuras de un proyecto
tools/icono.py         dibuja el icono
tools/kriteria.spec    receta del programa de Windows y Linux
tools/acceso_linux.sh  añade el programa al menú de Linux
```

Python calcula y envía el estado completo en JSON; las figuras solo dibujan y devuelven eventos.

---

## Próximos pasos

- Generar el apartado de la memoria en **Word**, con la plantilla del usuario y las justificaciones por alternativa y criterio.

## Licencia

Las condiciones de uso están en el fichero [LICENSE](LICENSE).

## Componentes de terceros

- [d3](https://d3js.org) 7.9.0, licencia ISC, incluido en `kriteria/ui/web/vendor/` con su licencia.
- [PySide6](https://doc.qt.io/qtforpython-6/) (Qt 6), LGPLv3; [numpy](https://numpy.org), BSD; [openpyxl](https://openpyxl.readthedocs.io), MIT. Se instalan con pip.
