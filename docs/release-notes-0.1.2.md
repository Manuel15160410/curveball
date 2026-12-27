# Curveball 0.1.2 (pre-release de prueba)

Reúne todos los cambios hechos desde la 0.1.1: menos tirones, sonido que no se corta ni se pierde, guardados más seguros,
18 defectos corregidos en una revisión a fondo del motor y la primera versión **experimental** para Linux.

> [!IMPORTANT]
> **No incluye archivos del juego.** Necesitas tu propia copia de MLB The Show 26 con la actualización **1.0.20** (la 1.0.15
> también sirve), en NSP sacados de **tu** Nintendo Switch, y tu `prod.keys`. El instalador construye el juego en tu PC con
> tus archivos: no compartas la carpeta instalada. Proyecto de fans, sin relación con Sony Interactive Entertainment, San
> Diego Studio, MLB ni Nintendo.

> [!NOTE]
> **Es una versión de prueba.** Los arreglos de la revisión a fondo se comprobaron con pruebas automáticas, pero **todavía no
> jugando**. Si algo va mal, copia `MLBTS\logs\mlb.log` y abre un informe.

## Descargas

| Archivo | Para |
|---|---|
| `Curveball-0.1.2-windows.zip` | Windows 10 u 11 de 64 bits. Contiene `Curveball.exe` |
| `Curveball-0.1.2-linux.zip` | Linux, **EXPERIMENTAL** |

## Qué se corrigió y cómo se notaba al jugar

### Rendimiento

- **Tirones y congelamientos de segundos** al ver por primera vez un estadio, un jugador o una iluminación
  ([PR #6](https://github.com/Manuel15160410/curveball/pull/6)). Los gráficos nuevos se preparaban en el mismo hilo que
  dibuja el juego. Ahora se preparan aparte, y lo ya visto queda listo antes de empezar la próxima vez. En la laptop donde se
  midió, el peor tramo pasó de 23 a 60 fps. La primera partida todavía puede dar algún tirón.
- **Diagnósticos que trabajaban para todos los jugadores** ([PR #8](https://github.com/Manuel15160410/curveball/pull/8)):
  uno recorría texturas enteras en el hilo del juego. Ahora solo funciona si se pide.
- **Registro lleno de líneas repetidas** ([PR #7](https://github.com/Manuel15160410/curveball/pull/7)): una misma línea se
  escribía en cada fotograma (7.655 en 4 minutos). Ahora sale una vez.
- **Retraso de más en los controles** (PR #8): el límite de "un fotograma de atraso como máximo" había dejado de cumplirse.

### Sonido

- **Se distorsionaba y se cortaba en partidos, Road to the Show y Franchise**
  ([PR #4](https://github.com/Manuel15160410/curveball/pull/4)): hay más sonido preparado por adelantado, así una escena
  pesada no lo vacía. Falta que los jugadores afectados lo confirmen.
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

### Documentación

- Créditos al autor original de Fastball, **sam110411**, y README reorganizado (PR
  [#1](https://github.com/Manuel15160410/curveball/pull/1), [#2](https://github.com/Manuel15160410/curveball/pull/2) y
  [#3](https://github.com/Manuel15160410/curveball/pull/3), ya incluidos en la 0.1.1).

## Linux (EXPERIMENTAL)

Primer port nativo ([PR #5](https://github.com/Manuel15160410/curveball/pull/5)): ventana, sonido y controles con SDL3
(incluido), instalador y actualizador propios. Esta compilación añade los iconos de botones de Xbox y PlayStation, que
faltaban en la anterior de Linux.

- **No se ha jugado en un PC con Linux real**, y Steam Deck no está validada.
- Necesita kernel 6.7 o posterior, glibc 2.35 o posterior, un controlador con Vulkan 1.3 y un procesador x86-64-v3.
- Instala desde tu distribución: clang, lld, ninja y python3 con tkinter, numpy y lz4. Los comandos están en `README.txt`.
- No tiene DLSS, FSR 3.1/4 ni la opción de sobres (Packages) sin conexión.
- Más detalles: [docs/linux.md](https://github.com/Manuel15160410/curveball/blob/main/docs/linux.md).

## Cómo instalarla

- **Nueva:** descomprime el zip y abre `Curveball.exe` (en Linux, `./Curveball`). Pulsa **Install**, espera unos 10 minutos y
  pulsa **Play**. Windows puede avisar de que no conoce el programa, porque no está firmado: **Más información** y **Ejecutar
  de todas formas**.
- **Desde la 0.1.0 o 0.1.1:** el lanzador no la ofrece sola, por ser una pre-release. Haz una copia de `MLBTS\profile` (tus
  guardados), abre el `Curveball.exe` nuevo, elige tu carpeta `MLBTS` actual y pulsa **Update**. No necesita otra vez los
  archivos del juego.

Requisitos en Windows: procesador con AVX2, gráfica con Vulkan 1.3, 16 GB de RAM y unos 40 GB libres.

## Problemas conocidos

- **"El juego pierde el foco y se congela"** al entrar en Road to the Show o Franchise. En el registro de un jugador el foco
  se perdió **después** de fallar la tarjeta gráfica: lo tomó el mensaje de error. En el de otro el juego dejó de dibujar sin
  ningún error, y la causa sigue sin conocerse. Los arreglos de texturas comprimidas de esta versión tocan lo último que
  hacía el juego en los dos casos, pero **no está confirmado que lo resuelvan**. Si te pasa, **espera 15 segundos** antes de
  cerrar el juego (así anota qué estaba esperando) y copia `mlb.log` antes de volver a abrirlo.
- Algunas imágenes y luces siguen mal o faltan.
- En equipos muy lentos el sonido aún puede cortarse en las escenas más pesadas.
- El instalador solo acepta NSP (ni XCI ni NSZ).

## Informar de un problema

Abre un [informe](https://github.com/Manuel15160410/curveball/issues) con `MLBTS\logs\mlb.log`, copiado justo después del
problema porque se reemplaza al abrir el juego. Si falló el instalador, adjunta el último `logs\setup-*.log`.
