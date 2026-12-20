<div align="center">

# Kriteria

**Decisiones multicriterio con el método AHP, claras y justificadas.**

Aplicación de escritorio para Windows y Linux · Interfaz en español e inglés · Funciona sin conexión

![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)
![Windows](https://img.shields.io/badge/Windows-compatible-0078D6?logo=windows&logoColor=white)
![Linux](https://img.shields.io/badge/Linux-compatible-FCC624?logo=linux&logoColor=black)
![Tests](https://img.shields.io/badge/tests-109%20superados-2ea44f)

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
- 🔗 **Relaciones**: flujo de los pesos (Sankey), anillos, ventajas cruzadas y coordenadas paralelas.
- 🖼️ **Figuras para publicar** en SVG, PNG 2x/3x o PDF vectorial, con tema claro u oscuro.
- 📁 **Excel y CSV**: importa alternativas y valores, y exporta todas las tablas.

## Índice

- [Instalación](#instalación)
- [Uso rápido](#uso-rápido)
- [Caso de ejemplo: la empresa de 1492](#caso-de-ejemplo-la-empresa-de-1492)
- [Galería de figuras](#galería-de-figuras)
- [Análisis de sensibilidad](#análisis-de-sensibilidad)
- [Relaciones entre criterios y alternativas](#relaciones-entre-criterios-y-alternativas)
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

1. **Abre Kriteria.** Sin indicar nada se abre el [caso de ejemplo de 1492](#caso-de-ejemplo-la-empresa-de-1492).
2. **Pestaña Modelo**: define el objetivo, los criterios y las alternativas. La lista de pendientes señala lo que falta.
3. **Compara o valora**: pesos por pares o directos, y alternativas por pares, con una escala de niveles o con valores directos.
4. **Pestaña Resultados**: ranking, aportes de cada criterio, pesos, consistencia y síntesis.
5. **Pestaña Sensibilidad**: comprueba si la decisión aguanta cambios en los pesos y en las notas.
6. **Pestaña Relaciones**: explica de dónde sale el resultado, criterio a criterio y alternativa a alternativa.
7. **Exporta** las figuras (SVG, PNG o PDF) y las tablas (Excel) desde el menú **Exportar**.
   Allí eliges el margen (normal, pequeño o ninguno, ajustado a lo dibujado) y si se añade debajo
   la leyenda de los nombres cortos.

Cada criterio y alternativa admite un **nombre corto en las figuras** (por ejemplo, «AMB» o «ALTERNATIVA 2»):
las figuras lo usan en lugar del nombre y del código, y las tablas siguen con el nombre completo.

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

## Caso de ejemplo: la empresa de 1492

Kriteria se abre con un caso didáctico inspirado en la historia, pensado para aprender sin conocer el método.
En la primavera de 1492, terminada la guerra de Granada, la Corona debe decidir en qué invertir sus escasos
recursos. Un navegante genovés, Cristóbal Colón, propone llegar a Asia navegando hacia el oeste. Calcula que
Cipango está a unas 2.400 millas de Canarias; en realidad Asia está a más de 10.000, y nadie sabe que hay un
continente en medio.

- **Cuatro alternativas**: no financiar el viaje, como aconsejó la junta de expertos; dar prioridad a la política
  mediterránea y africana de Fernando; financiar a Colón con condiciones rebajadas, o aceptar las Capitulaciones
  de Santa Fe.
- **Siete criterios**: riqueza y comercio, seguridad de la empresa, coste para la Hacienda, ventaja frente a
  Portugal, expansión de la fe, medios disponibles y apoyos en la corte.
- **Las tres formas de valorar**: una escala de cinco niveles en la mayoría de los criterios, un valor directo
  en el coste (en millones de maravedís, con mínimo y máximo) y comparaciones por pares en la expansión de la fe.
- **Una justificación** por alternativa y criterio, como las que llevaría un informe real.

| Alternativa | Prioridad global |
|---|---:|
| 🥇 Alt. 3 · Colón con las Capitulaciones de Santa Fe | **29,69 %** |
| 🥈 Alt. 1 · Política mediterránea y africana | 24,01 % |
| 🥉 Alt. 2 · Colón con condiciones rebajadas | 23,62 % |
| Alt. 0 · No financiar el viaje | 22,69 % |

Razón de consistencia de los criterios: **RC = 1,56 %**, por debajo del límite del 10 %.

![Ranking del ejemplo](docs/ejemplo_01/a-ranking@2x.png)

¿Y si la Corona hubiera sido más prudente? En la pestaña **Sensibilidad** se ve que Colón deja de ganar si la
seguridad de la empresa pesa más del 34,4 % (en el proyecto pesa el 22,2 %): justo lo que pensaban los expertos
que rechazaron su plan. Y regatear con Colón no compensa: con condiciones rebajadas la Corona se quedaría con más
riqueza, pero arriesgaría perder el viaje y la ventaja frente a Portugal.

> Los juicios y las notas son una recreación para aprender a usar Kriteria, no una reconstrucción histórica rigurosa.

### Segundo ejemplo: evitar el desastre de Annual

En **Archivo › Ejemplos** hay un segundo caso, basado en el
[Expediente Picasso](https://es.wikipedia.org/wiki/Expediente_Picasso). Junio de 1921: la harka rifeña acaba de
tomar Abarrán y los 19.923 hombres de la Comandancia de Melilla se reparten en más de un centenar de posiciones
dispersas, con cabilas armadas a retaguardia. ¿Qué habría que haber hecho para evitar el desastre?

| Alternativa | Prioridad global |
|---|---:|
| 🥇 Alt. 2 · Rectificar el frente a Dríus y Batel | **33,89 %** |
| 🥈 Alt. 3 · Acción política en las cabilas | 32,70 % |
| 🥉 Alt. 1 · Detener el avance y consolidar la línea | 28,31 % |
| Alt. 0 · Seguir avanzando hacia Alhucemas | 5,09 % |

Seis criterios: seguridad de las tropas, posiciones a guarnecer (valor directo, con intervalo), control de la
retaguardia (por pares), respaldo del mando, objetivo político y medios. Lo que se hizo, seguir avanzando, es con
diferencia la peor alternativa. Entre las otras tres la decisión es ajustada: si el control de la retaguardia pesa
más del 21,4 %, gana la acción política en las cabilas.

![Ranking del segundo ejemplo](docs/ejemplo_02/a-ranking@2x.png)

Para regenerar sus figuras (en `docs/ejemplo_01` y `docs/ejemplo_02`, en SVG y PNG 2x):

```bash
python tools/figuras.py kriteria/ejemplos/ejemplo_01.json docs/ejemplo_01
python tools/figuras.py kriteria/ejemplos/ejemplo_02.json docs/ejemplo_02
```

Con `--margen pequeno` o `--margen ninguno` se recortan al contenido, y con `--leyenda` llevan debajo
el significado de los nombres cortos.

---

## Galería de figuras

| | |
|:---:|:---:|
| ![Aportes](docs/ejemplo_01/b-contribuciones@2x.png) **Aportes** de cada criterio | ![Pesos](docs/ejemplo_01/c-pesos@2x.png) **Pesos** de los criterios |
| ![Matriz de pares](docs/ejemplo_01/d-matriz-de-pares@2x.png) **Juicios** por pares, con λmáx, IC y RC | ![Perfil](docs/ejemplo_01/f-perfil@2x.png) **Perfil** de cada alternativa |
| ![Síntesis](docs/ejemplo_01/h-sintesis@2x.png) **Síntesis** distributiva e ideal | ![Consistencia](docs/ejemplo_01/j-consistencia@2x.png) **Consistencia** de todas las matrices |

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
- **Flujo, Anillos, Ventajas cruzadas y Coordenadas paralelas**: ver
  [Relaciones entre criterios y alternativas](#relaciones-entre-criterios-y-alternativas).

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
| ![Monte Carlo](docs/ejemplo_01/k-montecarlo@2x.png) | ![SMAA](docs/ejemplo_01/l-smaa@2x.png) | ![Sobol](docs/ejemplo_01/m-sobol@2x.png) |

---

## Relaciones entre criterios y alternativas

La pestaña **Relaciones** (Ctrl+4) cierra el análisis: muestra cómo se reparte el peso de cada criterio
entre las alternativas y dónde se compensan unas con otras. Todas usan **peso × valoración**, el aporte
de cada criterio a cada alternativa, y siguen la síntesis elegida y el peso que se esté explorando.

- **Flujo** (diagrama de Sankey): del objetivo a los criterios, de ellos a los subcriterios y de las hojas a
  las alternativas. El grosor de cada banda es lo que aporta; lo que llega a cada alternativa es su prioridad.
- **Anillos** (sunburst): la jerarquía en anillos y, fuera, el reparto de cada criterio entre las alternativas.
  Al pulsar un criterio se amplía; al pulsar el centro se vuelve.
- **Ventajas cruzadas** (cuerdas dirigidas): lo que cada alternativa saca a cada otra en los criterios en que es
  mejor. La ida menos la vuelta es la diferencia de prioridad, así que se ve si una ganadora lo es por goleada
  o compensando desventajas, y si alguna alternativa queda dominada en todos los criterios.
- **Coordenadas paralelas**: un eje por criterio, de más a menos peso y con grosor según el peso, y al final la
  prioridad global. Cada cruce de líneas es una compensación entre criterios.

| Flujo | Anillos |
|:---:|:---:|
| ![Flujo](docs/ejemplo_01/n-flujo@2x.png) | ![Anillos](docs/ejemplo_01/o-anillos@2x.png) |
| **Ventajas cruzadas** | **Coordenadas paralelas** |
| ![Ventajas cruzadas](docs/ejemplo_01/p-ventajas-cruzadas@2x.png) | ![Coordenadas paralelas](docs/ejemplo_01/q-coordenadas-paralelas@2x.png) |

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

Hay 111 pruebas del núcleo de cálculo, del editor, de la interfaz, de los dos ejemplos y de un caso real de referencia, sin nombres, cuyas cifras deben coincidir con las de su memoria. Las de interfaz
abren una ventana real durante unos segundos; en un Linux sin pantalla, ejecútalas con `xvfb-run`.

---

## Estructura del código

```text
kriteria/core/         modelo editable, cálculo (numpy) y tablas, sin dependencias de interfaz
kriteria/i18n/         textos en inglés; la clave es el texto en español
kriteria/ui/           ventana PySide6, puente QWebChannel, importación y exportación
kriteria/ui/web/       página local: editor, figuras d3 y temas
kriteria/ejemplos/     ejemplo_01.json (1492), con el que se abre Kriteria, y ejemplo_02.json (Annual)
tests/                 pruebas del núcleo y de la interfaz
tests/datos/           proyectos que usan las pruebas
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

Kriteria es software libre con [licencia MIT](LICENSE): se puede usar, copiar, modificar y distribuir, también con fines comerciales, siempre que se conserve el aviso de autoría y de licencia.

## Componentes de terceros

- [d3](https://d3js.org) 7.9.0, licencia ISC, incluido en `kriteria/ui/web/vendor/` con su licencia.
- [PySide6](https://doc.qt.io/qtforpython-6/) (Qt 6), LGPLv3; [numpy](https://numpy.org), BSD; [openpyxl](https://openpyxl.readthedocs.io), MIT. Se instalan con pip.
