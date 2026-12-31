# Curveball 0.1.3 (pre-release de prueba)

**Diamond Dynasty sin conexión**, con copias de seguridad automáticas de tu equipo, y un arreglo para la lentitud en gráficas
Intel.

> [!IMPORTANT]
> **No incluye archivos del juego.** Necesitas tu propia copia de MLB The Show 26 con la actualización **1.0.20** (la 1.0.15
> también sirve), en NSP sacados de **tu** Nintendo Switch, y tu `prod.keys`. El instalador construye el juego en tu PC con
> tus archivos: no compartas la carpeta instalada. Proyecto de fans, sin relación con Sony Interactive Entertainment, San
> Diego Studio, MLB ni Nintendo.

> [!NOTE]
> **Es una versión de prueba.** Pasa las pruebas automáticas, pero **todavía no se ha jugado**. El lanzador no la ofrece solo: hay
> que descargarla a mano. Si prefieres esperar, quédate en la
> [0.1.2](https://github.com/Manuel15160410/curveball/releases/tag/v0.1.2).

## Descargas

| Archivo | Para |
|---|---|
| `Curveball-0.1.3-windows.zip` | Windows 10 u 11 de 64 bits. Contiene `Curveball.exe` |
| `Curveball-0.1.3-linux.zip` | Linux, **EXPERIMENTAL** (sin Diamond Dynasty) |

## Diamond Dynasty sin conexión

Tu propio equipo, cartas, sobres y Stubs contra la CPU: Play vs CPU, Mini Seasons, Conquest, Showdown, Moments, Diamond Quest,
Storylines, programas y colecciones. **Está apagado hasta que lo añadas**, y solo en Windows.

**Cómo añadirlo:** con la 0.1.3 ya instalada, abre `Curveball.exe` con **Shift** pulsado y pulsa **Add** junto a Diamond Dynasty. La primera vez descarga
unos 400 MB de theshow.com; tarda entre media hora y una hora.

**Guía completa:** [Diamond Dynasty sin conexión](https://github.com/Manuel15160410/curveball/blob/v0.1.3/docs/diamond-dynasty.md).

> [!WARNING]
> Al añadirlo, el equipamiento de Road to the Show queda bloqueado y se gana en sobres, salvo que ya los usaras.

Ranked, Battle Royale, Events, Co-op y jugar contra amigos no están disponibles: necesitan a otras personas.

### Qué tiene de propio

La base es el trabajo de **ChronoRixun** (show26-pc) y **rad1n5ky** (Fastball). Curveball añade:

- **Copias de seguridad automáticas de tu equipo.** Si el archivo se daña, por ejemplo por un apagón, vuelve solo a la última
  copia buena.
- **`diamond-dynasty.bat`**, un menú en español para ver el estado, guardar o recuperar copias y descargar cartas nuevas.
- **Funciona desde la primera partida.** En una instalación nueva, los datos de los equipos no se preparaban hasta el segundo
  arranque.
- **Un corte de internet no detiene la instalación.** Se juega con las cartas del juego y el resto se baja después.
- **Actualizar con el modo apagado ya no falla**, si lo apagaste desde el menú F1.
- **Quitarlo deja los archivos del juego como estaban.**
- **Ajustes mejor explicados** en F1, pestaña Diamond Dynasty.

## Lentitud en gráficas Intel

En algunas gráficas integradas Intel el juego bajaba a entre 7 y 22 fps, con congelamientos de varios segundos. Un registro de
diagnóstico anotaba lo mismo una y otra vez hasta frenar el dibujado. Ahora lo anota una sola vez. El arreglo es de **rad1n5ky**
([Fastball #56](https://github.com/sam110411/fastball/pull/56)). En el PC donde se midió, quitar ese registro dejó el juego en
27 a 32 fps.

## Qué se ha comprobado y qué no

- **Comprobado:** las pruebas automáticas del servidor con los equipos reales de la 1.0.20, el instalador simulado y la
  compilación completa del juego.
- **Todavía no:** nadie ha jugado una partida de Diamond Dynasty en Curveball. Sus autores sí lo jugaron en Fastball 0.2.2 con la
  1.0.20. En la 1.0.15 no se ha probado.
- El arreglo de Intel no se ha probado en una gráfica Intel con Curveball.

## Cómo actualizar

Descarga el zip, descomprímelo en una carpeta nueva, abre su `Curveball.exe`, elige tu carpeta `MLBTS` actual y pulsa
**Update**. No necesita otra vez los archivos del juego.

Tus partidas y ajustes se conservan. Aun así, copia antes `MLBTS\profile`.

## Problemas conocidos

- Los de la [0.1.2](https://github.com/Manuel15160410/curveball/blob/v0.1.3/docs/release-notes-0.1.2.md#problemas-conocidos)
  siguen igual, salvo la lentitud en Intel.
- Diamond Dynasty: las clasificaciones, Player Updates y Logo Vault están vacíos, y unas pocas cartas salen sin imagen.

## Informar de un problema

Abre un [informe](https://github.com/Manuel15160410/curveball/issues) con `MLBTS\logs\mlb.log`, copiado justo después del
problema porque se reemplaza al abrir el juego. Si es de Diamond Dynasty, añade `MLBTS\logs\packages-server.log`. Si falló el
instalador, adjunta el último `logs\setup-*.log`.
