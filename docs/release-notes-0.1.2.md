# Curveball 0.1.2

Reúne todos los cambios hechos desde la 0.1.1: menos tirones, un arreglo para los congelamientos de minutos, sonido que
aguanta las escenas pesadas y no se pierde,
guardados más seguros, una revisión a fondo del motor gráfico (público incluido) y la primera versión **experimental** para
Linux. También corrige lo que los PR #4 y #5 habían dejado a medias; está señalado en cada punto.

> [!IMPORTANT]
> **No incluye archivos del juego.** Necesitas tu propia copia de MLB The Show 26 con la actualización **1.0.20** (la 1.0.15
> también sirve), en NSP sacados de **tu** Nintendo Switch, y tu `prod.keys`. El instalador construye el juego en tu PC con
> tus archivos: no compartas la carpeta instalada. Proyecto de fans, sin relación con Sony Interactive Entertainment, San
> Diego Studio, MLB ni Nintendo.

> [!NOTE]
> **Qué se ha probado.** Se ha jugado más de 5 horas en un solo PC (Windows, RTX 4060 de portátil, juego 1.0.20) sin
> congelamientos. Muchos arreglos de la revisión a fondo solo se han comprobado con pruebas automáticas, no uno por uno
> jugando. Si algo va mal, copia `MLBTS\logs\mlb.log` y abre un informe.

## Descargas

| Archivo | Para |
|---|---|
| `Curveball-0.1.2-windows.zip` | Windows 10 u 11 de 64 bits. Contiene `Curveball.exe` |
| `Curveball-0.1.2-linux.zip` | Linux, **EXPERIMENTAL** |

## Novedades

- **Primera versión para Linux** (experimental), con su propio instalador y actualizador. Más abajo están los detalles.
- **Gráficos preparados en segundo plano.** Lo que ya viste queda guardado y listo antes de empezar la próxima vez.
- **El registro explica los congelamientos.** Si el juego pasa 10 segundos sin dibujar, `mlb.log` anota qué estaba esperando
  cada parte. El tiempo se cambia con `MLB_FREEZE_REPORT` (0 lo apaga). También anota cuándo se pierde el foco.
- **Ajustes nuevos de sonido** en `mlb.cfg`: `MLB_AUDIO_FTZ` (arreglo de los congelamientos, activado) y
  `TOTK_AUDIO_PREFILL_MS` (más margen contra los cortes).
- **Cambio de salida de sonido sin reiniciar** en Windows.
- **Instalador más estricto:** comprueba el procesador, Vulkan y el SHA-256 de cada actualización antes de instalar.
- **Pruebas automáticas** del motor gráfico, el sonido, los guardados y el instalador en cada cambio del proyecto.

## Qué se corrigió y cómo se notaba al jugar

### Rendimiento

- **Tirones y congelamientos de segundos** al ver por primera vez un estadio, un jugador o una iluminación
  ([PR #6](https://github.com/Manuel15160410/curveball/pull/6)). Los gráficos nuevos se preparaban en el mismo hilo que
  dibuja el juego. Ahora se preparan aparte, y lo ya visto queda listo antes de empezar la próxima vez. En la laptop donde se
  midió, el peor tramo pasó de 23 a 60 fps. La primera partida todavía puede dar algún tirón.
- **Un aviso de memoria de vídeo que parecía un fallo** (PR #8): `dropped above 90%` era solo un ajuste que se anota al
  arrancar. Ahora lo dice, y si la memoria llega a llenarse de verdad sale una línea distinta.
- **Diagnósticos que trabajaban para todos los jugadores** ([PR #8](https://github.com/Manuel15160410/curveball/pull/8)):
  uno recorría texturas enteras en el hilo del juego. Ahora solo funciona si se pide.
- **Registro lleno de líneas repetidas** ([PR #7](https://github.com/Manuel15160410/curveball/pull/7)): una misma línea se
  escribía en cada fotograma (7.655 en 4 minutos). Ahora sale una vez.
- **Retraso de más en los controles** (PR #8): el límite de "un fotograma de atraso como máximo" había dejado de cumplirse.

### Público y estadio (PR #8)

- **Público con texturas equivocadas.** El juego elige la textura de cada espectador de una tabla de 173, y el traductor de
  shaders no avisaba a la tarjeta de que esa elección cambia de un espectador a otro. Una tarjeta podía usar la de uno para
  todo su grupo.
- **Texturas de relleno con basura.** Cuando una textura no se puede enlazar se usa una de relleno, que nunca se limpiaba.
  Pasaba en cada carga de estadio con una textura blanca del juego: el shader recibía el relleno en vez del blanco.
  El arreglo vale también cuando esa textura solo existe en la memoria de la tarjeta
  ([PR #9](https://github.com/Manuel15160410/curveball/pull/9)).

Los dos fallos se reproducen en una prueba automática que falla sin el arreglo y pasa con él. **No está confirmado que sean la
causa del público negro**: hay que mirarlo en el juego.

### Sonido

- **Se distorsionaba y se cortaba en partidos, Road to the Show y Franchise.** El primer intento
  ([PR #4](https://github.com/Manuel15160410/curveball/pull/4)) **no podía funcionar**: cambiaba una parte del sonido que MLB
  no usa. Ahora se guardan 40 ms de sonido por delante de los 43 ms que prepara el juego. En una simulación con retrasos de 60 ms
  por segundo, los cortes pasan de 91 en 30 segundos a ninguno. A cambio el sonido sale 40 ms más tarde. Falta que los
  jugadores afectados lo confirmen.
- **`TOTK_AUDIO_PREFILL_MS` ahora sí hace algo** (de 0 a 500, en milisegundos). Si aún se corta, prueba con 100 o 200.
- **El juego se congelaba minutos y la narración se perdía durante los partidos**
  ([PR #10](https://github.com/Manuel15160410/curveball/pull/10), solo en la 1.0.20). Cuando el sonido quedaba
  en silencio, el eco del estadio seguía calculando con números casi nulos, unas 15 veces más lentos en un PC, y podía dejar
  esperando al resto del juego. Un jugador que sufría congelamientos de hasta 3 minutos jugó después más de 5 horas en dos
  sesiones sin ninguno, y con 14 milésimas de sonido cortado en total. Solo se ha probado en ese PC. Se puede quitar con
  `MLB_AUDIO_FTZ=0` en `mlb.cfg`. Detalles: [docs/audio-denormals.md](https://github.com/Manuel15160410/curveball/blob/main/docs/audio-denormals.md).
- **Los cortes quedan anotados en `mlb.log`** sin activar nada, como mucho una línea por minuto.
- **Sin sonido hasta reiniciar** al desconectar los audífonos, apagarse el Bluetooth o cambiar de salida en Windows (PR #8).
  Ahora pasa solo al nuevo dispositivo, y si no hay ninguno espera a que aparezca.

### Guardados y ajustes (PR #8)

- **Avance perdido si un guardado fallaba** (disco lleno, antivirus usando el archivo): el juego creía que había guardado.
  Ahora se intenta otra vez al salir.
- **Guardado cortado** si el juego se cerraba por su cuenta mientras guardaba.
- **Ajustes perdidos** si otro programa tenía abierto `mlb.cfg` al cambiar algo en el menú.

### Controles (PR #8)

- **El control seguía vibrando sin parar** si desactivabas la vibración mientras vibraba.

### Cierres inesperados (PR #8)

- **Cierre al usar fechas anteriores a 1970 o vacías.** No se sabe si el juego llega a usarlas.
- **DLSS:** cambiar de modelo durante la partida podía provocar un fallo gráfico.
- **El mensaje de error dice qué pasó** cuando la tarjeta gráfica deja de responder, en lugar de solo un código.

### Imagen (PR #8)

Diez defectos del motor gráfico Vulkan. No se ha confirmado cuáles se ven en el juego; lo que cada uno podía causar:

1. Colores demasiado claros u oscuros al limpiar una imagen vista con otro formato.
2. Texturas comprimidas que conservaban la imagen anterior, por ejemplo la de otro menú.
3. Copias inválidas entre capas de textura, texturas 3D y texturas de números enteros.
4. Profundidad y máscaras viejas, porque sus copias y limpiezas se saltaban.
5. Un cierre del controlador gráfico al reutilizar la memoria de una textura comprimida.
6. Basura en texturas vistas de lejos.
7. El retraso de más ya citado en Rendimiento.
8. Texturas con el filtrado de otra.
9. Un fallo al recrear la ventana si el primer intento no salía bien.
10. Reflejos que podían quedarse sin actualizar.

### Instalador y actualizador ([PR #5](https://github.com/Manuel15160410/curveball/pull/5))

- El actualizador fallaba al leer la versión publicada; corregido.
- Las actualizaciones solo se instalan si se puede verificar su SHA-256.
- La comprobación del procesador nombra lo que falta de verdad, y la de Vulkan usa un dispositivo real.
- **La comprobación de Vulkan escribía fuera de su memoria** (reservaba 512 bytes para una respuesta de 824) y podía cerrarse
  con algunas tarjetas NVIDIA. El PR #5 solo la había aislado; ahora está corregida la causa.
- **Los paquetes ya no llevan archivos `.pyc`**, que además contenían la ruta de la carpeta de quien los creó.

### Documentación

- Créditos al autor original de Fastball, **sam110411**, y README reorganizado (PR
  [#1](https://github.com/Manuel15160410/curveball/pull/1), [#2](https://github.com/Manuel15160410/curveball/pull/2) y
  [#3](https://github.com/Manuel15160410/curveball/pull/3), ya incluidos en la 0.1.1).

## Linux (EXPERIMENTAL)

Primer port nativo ([PR #5](https://github.com/Manuel15160410/curveball/pull/5)): ventana, sonido y controles con SDL3
(incluido), instalador y actualizador propios. Esta compilación añade los iconos de botones de Xbox y PlayStation, que
faltaban en la anterior de Linux.

Corregido después del PR #5:

- **Funciona de verdad con glibc 2.35.** El paquete anterior exigía 2.38, así que no arrancaba en Ubuntu 22.04. Ahora se compila
  en ese sistema, y el script se niega a crear un paquete que pida más.
- **Pide clang 18 y lo comprueba antes de extraer nada.** Ubuntu 22.04 y Debian 12 traen el 14, con el que la instalación fallaba
  después de extraer 37 GB. Ahora explica cómo instalar uno más nuevo, y lo usa aunque el antiguo siga ahí.
- **Una carpeta de solo lectura dentro de la partida guardada** impedía volver a abrir el juego.

Antes de instalarla:

- **No se ha jugado en un PC con Linux real**, y Steam Deck no está validada.
- Necesita kernel 6.7 o posterior, glibc 2.35 o posterior, un controlador con Vulkan 1.3 y un procesador x86-64-v3.
- Instala desde tu distribución: clang (18 o posterior), lld, ninja y python3 con tkinter, numpy y lz4. Los comandos están en `README.txt`.
- No tiene DLSS, FSR 3.1/4 ni la opción de sobres (Packages) sin conexión.
- Más detalles: [docs/linux.md](https://github.com/Manuel15160410/curveball/blob/main/docs/linux.md).

## Cómo instalarla

- **Nueva:** descomprime el zip y abre `Curveball.exe` (en Linux, `./Curveball`). Pulsa **Install**, espera unos 10 minutos y
  pulsa **Play**. Windows puede avisar de que no conoce el programa, porque no está firmado: **Más información** y **Ejecutar
  de todas formas**.
- **Desde la 0.1.0 o 0.1.1:** esas versiones no avisan de que hay una nueva, por un fallo ya corregido en esta. Descárgala a
  mano. Haz una copia de `MLBTS\profile` (tus
  guardados), abre el `Curveball.exe` nuevo, elige tu carpeta `MLBTS` actual y pulsa **Update**. No necesita otra vez los
  archivos del juego.

Requisitos en Windows: procesador con AVX2, gráfica con Vulkan 1.3, 16 GB de RAM y unos 40 GB libres.

## Problemas conocidos

- **"El juego pierde el foco y se congela"** al entrar en Road to the Show o Franchise. En el registro de un jugador el foco
  se perdió **después** de fallar la tarjeta gráfica: lo tomó el mensaje de error. En el de otro el juego dejó de dibujar sin
  ningún error, y la causa sigue sin conocerse. Los arreglos de texturas comprimidas de esta versión tocan lo último que
  hacía el juego en los dos casos, pero **no está confirmado que lo resuelvan**. Si te pasa, **espera 15 segundos** antes de
  cerrar el juego (así anota qué estaba esperando) y copia `mlb.log` antes de volver a abrirlo.
- **La luz del estadio puede cambiar de golpe** entre jugadas o al cambiar de entrada. Sospechamos de nuestro propio arreglo de la
  pausa antes de cada lanzamiento, que ahora recalcula la luz mientras juegas. Para comprobarlo, pon `MLB_WALKUP_LIGHT=0` en
  `mlb.cfg`: si los saltos desaparecen (y vuelven las pausas cortas), cuéntanoslo.
- **Pausas de 100 a 200 ms al cambiar de bateador en Road to the Show**, cuando el juego simula las jugadas intermedias, y de unos
  2,5 segundos al cargar un estadio. Es trabajo del propio juego y sigue pendiente.
- **Una base por bolas con un corredor en primera se vio mal** una vez en Road to the Show; el partido siguió con normalidad. La
  causa no se conoce. Si te pasa, un vídeo corto y `mlb.log` ayudan mucho.
- **El arreglo de los congelamientos de minutos no está en la 1.0.15.**
- `ERROR: eg elbowGuard_jordan needs 2 dgrps` en `mlb.log`: una codera de la opción de equipamiento. No se sabe si se nota al jugar.
- **La primera partida vuelve a preparar todos los shaders**, porque el traductor ha cambiado.
- Algunas imágenes y luces siguen mal o faltan.
- En equipos muy lentos el sonido aún puede cortarse en las escenas más pesadas.
- El instalador solo acepta NSP (ni XCI ni NSZ).

## Informar de un problema

Abre un [informe](https://github.com/Manuel15160410/curveball/issues) con `MLBTS\logs\mlb.log`, copiado justo después del
problema porque se reemplaza al abrir el juego. Si falló el instalador, adjunta el último `logs\setup-*.log`.
