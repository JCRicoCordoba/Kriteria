# Kriteria

Aplicación de escritorio para decisiones multicriterio con el método AHP, para Windows y Linux.

Permite crear, editar y guardar proyectos completos: jerarquía de criterios y subcriterios,
alternativas, comparaciones por pares, escalas de valoración y valores directos. Los resultados y las
figuras se actualizan mientras se edita. Interfaz en español e inglés. Falta el informe en Word.

![Editor](docs/capturas/ventana-modelo-claro.png)

## Instalar y ejecutar

Hace falta Python 3.12 o posterior. Ejecuta los comandos desde la carpeta del proyecto.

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

En Debian y Ubuntu puede hacer falta `sudo apt install python3-venv libxcb-cursor0 libnss3`.

### Programa de Windows

`dist\Kriteria\Kriteria.exe` se abre con doble clic y no necesita Python. Hace falta la carpeta `dist\Kriteria`
entera. Para volver a crearla después de un cambio:

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[exe]"
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm tools\kriteria.spec
```

### Programa de Linux

`dist-linux/Kriteria/Kriteria` tampoco necesita Python, y hace falta la carpeta `dist-linux/Kriteria` entera. Se crea en
Linux, y funciona en distribuciones iguales o más recientes que la del equipo donde se crea:

```bash
.venv-linux/bin/python -m pip install -e ".[exe]"
.venv-linux/bin/python -m PyInstaller --noconfirm --distpath dist-linux --workpath build-linux tools/kriteria.spec
sh tools/acceso_linux.sh
```

El último comando añade Kriteria al menú de aplicaciones.

### Comprobar el programa

`Kriteria --comprobar CARPETA` (`Kriteria.exe` en Windows) recorre todas las vistas, exporta y deja el resultado en `resultado.json`.

### Opciones

| Opción | Efecto |
|---|---|
| `--tema sistema\|claro\|oscuro` | Tema inicial; también se cambia desde la ventana |
| `ruta.json` o `--proyecto ruta.json` | Abre ese proyecto; sin indicarlo se abre el ejemplo |
| `--nuevo` | Empieza con un proyecto vacío |
| `--idioma es\|en` | Idioma inicial; también se cambia desde la ventana |

## Modelo

- **Árbol**: se añaden, renombran, mueven y eliminan criterios en varios niveles. Cada nodo indica si está
  evaluado, pendiente o con juicios poco consistentes, y la lista de pendientes lleva a lo que falta.
- **Pesos**: por pares o directos en cada nivel.
- **Por pares**: deslizador de 1 a 9, selector verbal o valor escrito (`3`, `1/3`, `2,5`). La matriz
  recíproca, los pesos y la RC se recalculan con cada juicio. Se sugieren los juicios que más mejorarían la
  consistencia, con la RC que quedaría y un aviso si invierten la preferencia.
- **Valoración de alternativas**: por pares, con una escala de niveles (rating) o con un valor directo, con
  unidad, sentido (más o menos es mejor) y rango. Cada criterio usa la forma que convenga.
- **Mínimo y máximo** de cada valoración, opcionales, para Monte Carlo y Sobol (con rating o valor directo).
- **Escalas**: propias del proyecto o guardadas en una biblioteca para reutilizarlas.
- **Justificaciones**: un texto por alternativa y criterio, para el futuro informe.
- **Importar** alternativas y valores desde Excel o CSV; **exportar** todas las tablas a Excel.
- **Deshacer y rehacer** sin perder nada; aviso al cerrar con cambios. Si la aplicación se cierra de golpe,
  al volver a abrirla ofrece recuperar lo que no se había guardado. F1 muestra los atajos de teclado.

## Figuras

- **Ranking**: prioridad global de cada alternativa, en orden. El tooltip desglosa el aporte de cada
  criterio.
- **Aportes**: cuánto suma cada criterio a la prioridad de cada alternativa.
- **Pesos**: pesos de los criterios, en orden.
- **Juicios**: matriz de comparación por pares como mapa de calor, con λmáx, IC y RC.
- **Síntesis**: distributiva, ideal normalizada e ideal como rendimiento, una al lado de otra.
- **Jerarquía**: pesos locales y globales de criterios y subcriterios; solo aparece si hay subcriterios.
- **Consistencia**: RC de todas las matrices frente al límite del 10 %.
- **Dinámica**: se arrastran los pesos y las prioridades responden al momento, sin cambiar el proyecto.
- **Perfil**: valoración de cada alternativa en cada criterio.
- **Todos los criterios**: la sensibilidad de todos los criterios en una sola figura, con el peso
  crítico de cada uno.
- **Valoraciones**: aparece si hay criterios con valor directo y rango. Para la ganadora, la nota a la que dejaría de
  ganar en cada criterio; para las demás, la nota que necesitarían para ganar.
- **SMAA**: ¿quién gana si se admiten todos los pesos posibles? Prueba 20.000 repartos al azar, sin partir de los del
  proyecto, y muestra con qué frecuencia queda cada alternativa en cada puesto y qué pesos medios la hacen ganar. Se
  puede pedir que respeten el orden de importancia de los criterios.
- **Sobol**: ¿qué datos deciden? Ordena pesos y valoraciones según lo que influyen en la ventaja de la ganadora, y un
  árbol de decisión resume en reglas cuándo dejaría de ganar.
- **Monte Carlo**: ¿y si los datos no son exactos? 10.000 simulaciones que varían a la vez todos los pesos y
  valoraciones, hasta el porcentaje elegido o entre el mínimo y el máximo propios de cada valoración. Muestra entre
  qué valores se mueve cada alternativa y con qué frecuencia queda en cada puesto.
- **Por criterio**: prioridad de cada alternativa según el peso del criterio elegido. Arrastra sobre
  la figura o usa el deslizador; el ranking de debajo se actualiza a la vez. Los círculos marcan
  empates, y los rellenos, los que cambian el primer puesto.

La casilla **Tabla** muestra los valores de la figura. El menú **Exportar** guarda la figura
a la vista en SVG, PNG (2x o 3x) o PDF vectorial, con el tema que esté activo.

## Cálculo

- Prioridades por autovector principal o por media geométrica de filas.
- Razón de consistencia (CR) con los índices aleatorios de Saaty; se considera aceptable hasta 0,10.
- Síntesis aditiva distributiva (cada criterio suma 1) o ideal (la mejor alternativa de cada criterio
  vale 1). En ambas, el resultado final se normaliza para que sume 1.
- Sensibilidad por gradiente: el peso de un criterio va de 0 a 1 y los demás conservan la proporción
  que tenían en el proyecto. Al cambiar de criterio se vuelve a los pesos originales.
- Peso crítico: el peso de un criterio en el que deja de ganar la alternativa ganadora, hacia abajo y
  hacia arriba. Es una solución exacta, no un muestreo. Si la ganadora no cambia con ningún peso, se
  indica «sin cambio».
- Nota crítica: se cambia una sola nota y el resto queda fijo, con los pesos del proyecto. Se indica la
  primera nota entera que cambia la ganadora; el tooltip y la tabla dan también el punto exacto de
  empate. Un empate no cuenta como victoria.
- El peso global de un subcriterio es su peso local por el global de su criterio.
- Los proyectos del formato anterior se abren y se convierten al guardarlos.
- Monte Carlo y Sobol: distribución triangular con el valor del proyecto como más probable. Sin mínimo y máximo
  propios, las valoraciones varían respecto a la amplitud de su rango, sin salirse de él; sin rango, o por pares,
  respecto a su propio valor. Si un valor queda fuera de su intervalo, este se amplía hasta incluirlo.
- SMAA: pesos uniformes entre todos los que suman 1, en cada grupo de criterios.
- Sobol: parte de la varianza de la ventaja de la ganadora sobre la mejor de las demás que explica cada dato, por sí
  solo (Saltelli) y con sus interacciones (Jansen). Estos últimos pueden sumar más del 100 %, porque una interacción
  cuenta en todos los datos que participan. Usa hasta 8.192 simulaciones, menos en modelos grandes.
- Reglas: árbol de hasta tres condiciones. Se entrena con una mitad de las simulaciones y los porcentajes que
  se enseñan se miden en la otra.
- Los tres métodos usan semilla fija: el mismo proyecto da siempre el mismo resultado.


```powershell
```

justificaciones de la memoria.


## Estructura

```text
kriteria/core/       modelo editable, cálculo (numpy) y tablas, sin dependencias de interfaz
kriteria/i18n/       textos en inglés; la clave es el texto en español
kriteria/ui/         ventana PySide6, puente QWebChannel, importación y exportación
kriteria/ui/web/     página local: editor, figuras d3 y temas
kriteria/ejemplos/   proyecto de ejemplo, con datos ficticios
ejemplos/            casos reales; no se incluyen en el paquete
tests/               pruebas del núcleo y de la interfaz
tools/capturas.py    regenera docs/capturas
tools/figuras.py     exporta todas las figuras de un proyecto
tools/icono.py       dibuja el icono
tools/kriteria.spec  receta del programa de Windows y Linux
tools/acceso_linux.sh  añade el programa al menú de Linux
```

Python calcula y envía el estado completo en JSON; las figuras solo dibujan y devuelven eventos.
Todo funciona sin conexión.

## Pruebas

```powershell
.\.venv\Scripts\python.exe -m pytest
```

Las pruebas de interfaz abren una ventana real durante unos segundos. En un Linux sin pantalla,
ejecútalas con `xvfb-run`.

## Componentes de terceros

- [d3](https://d3js.org) 7.9.0, licencia ISC, incluido en `kriteria/ui/web/vendor/` con su licencia.
- PySide6 (Qt 6), LGPLv3, y numpy, BSD, y openpyxl, MIT; se instalan con pip.
