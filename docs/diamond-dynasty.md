# Diamond Dynasty sin conexión

Arma tu propio equipo con cartas y juega contra la CPU, todo en tu PC. Es una opción del instalador para Windows, nueva en la
0.1.3 y **apagada mientras no la añadas**.

- [Qué puedes jugar](#qué-puedes-jugar)
- [Antes de añadirlo](#antes-de-añadirlo)
- [Instalarlo](#instalarlo)
- [Tus primeros minutos](#tus-primeros-minutos)
- [Ajustes](#ajustes)
- [Tu equipo está a salvo](#tu-equipo-está-a-salvo)
- [Si algo falla](#si-algo-falla)
- [Preguntas frecuentes](#preguntas-frecuentes)
- [Cómo funciona por dentro](#cómo-funciona-por-dentro)

## Qué puedes jugar

| Modo | En qué consiste |
|---|---|
| **Play vs CPU** | Partidos de nueve entradas con tu equipo. La forma más directa de ganar Stubs y experiencia |
| **Mini Seasons** | Una temporada corta, de 7 o 28 partidos, con semifinales y final. Incluye una del World Baseball Classic |
| **Conquest** | Un mapa que conquistas casilla a casilla. Esconde sobres y otras recompensas |
| **Showdown** | Eliges un equipo de una selección limitada y superas retos hasta el jefe final |
| **Moments** | Situaciones cortas con un objetivo, como conectar un jonrón |
| **Diamond Quest** | Un tablero con retos y premios |
| **Storylines** | Las Negro Leagues, temporada 4: diez jugadores con siete niveles cada uno |

Además hay **programas**, **Team Affinity**, **colecciones**, **intercambios**, **sobres** y la **tienda**.

**No se puede jugar:** Ranked, Battle Royale, Events, Co-op ni contra amigos, porque necesitan a otras personas. Tampoco hay
mercado entre jugadores. El juego pide Nintendo Switch Online si entras en uno de esos modos; es normal.

## Antes de añadirlo

> [!WARNING]
> **El equipamiento de Road to the Show quedará bloqueado** y lo irás ganando en sobres, como en el juego con conexión. Pasa
> porque los dos modos usan el mismo servidor. Si ya usas los sobres de Road to the Show, no cambia nada. Para volver a
> desbloquearlo, quita **Packages** en el instalador (eso quita también Diamond Dynasty; tu equipo se conserva).

- **Espacio:** unos 400 MB para las imágenes de las cartas.
- **Tiempo:** entre media hora y una hora la primera vez, casi toda en descargar imágenes. Después solo baja lo nuevo.
- **Internet:** solo para esa descarga. Luego se juega sin conexión.
- **Sistema:** solo Windows. La versión de Linux todavía no incluye el servidor.
- **Versión del juego:** se ha desarrollado para la 1.0.20. En la 1.0.15 no se ha probado.

## Instalarlo

**Si ya tienes Curveball:**

1. Cierra el juego.
2. Abre `Curveball.exe` manteniendo pulsada la tecla **Shift**. Tiene que ser la 0.1.3 o una posterior
   ([descargas](https://github.com/Manuel15160410/curveball/releases)).
3. Junto a **Diamond Dynasty**, pulsa **Add** y espera a que termine.
4. Pulsa **Play**.

**Si es una instalación nueva:** marca **Add Diamond Dynasty offline** antes de pulsar **Install**.

Si se corta la conexión, la instalación sigue adelante. Podrás jugar con las cartas Live que trae el juego, y bajar el resto más
tarde con `diamond-dynasty.bat` (opción 4).

## Tus primeros minutos

1. Entra en **Diamond Dynasty** desde el menú principal y crea tu equipo: nombre, colores y uniforme.
2. Abre los sobres de bienvenida. Empiezas con 5.000 Stubs, la moneda del modo.
3. Juega un partido en **Play vs CPU**: ganarás Stubs, experiencia y progreso en los programas.
4. Mira **Programs**. Cada programa tiene misiones y una fila de recompensas; empieza por el Starter Program.
5. Cuando tengas cartas mejores, cámbialas en tu alineación. Una carta que usas mucho sube de nivel (*Parallel*) y mejora.

**¿Prefieres ir directo a jugar con las mejores cartas?** Activa **Unlock all cards** en los ajustes.

## Ajustes

Dentro del juego: **F1**, pestaña **Diamond Dynasty**. Los cambios se aplican **al reiniciar el juego**.

| Ajuste | Al instalar | Qué hace |
|---|---|---|
| **Diamond Dynasty offline** | Encendido | Apagarlo cierra el modo, pero conserva tu equipo |
| **Max Stubs** | Apagado | La cartera marca siempre 9.999.999 y comprar no la baja. Al apagarlo recuperas los Stubs que habías ganado |
| **Unlock all cards** | Apagado | Puedes alinear cualquier carta sin tenerla |
| **Unlock all stadiums** | Encendido | Puedes jugar en cualquier estadio. Apagado, solo en los que hayas ganado |
| **Unlock all equipment and unlockables** | Encendido | Bates, medias, iconos, uniformes y sonidos. Es solo apariencia |

**Dos formas de jugar:**

- **Desde cero, como en el juego con conexión:** deja todo como viene. Si también quieres ganar los estadios y el equipamiento,
  apaga los dos últimos.
- **Sin límites:** enciende **Max Stubs** y **Unlock all cards**.

Para cambiar tu nombre, escribe `MLB_NICKNAME=TuNombre` en `MLBTS\mlb.cfg` y reinicia.

## Tu equipo está a salvo

Tu equipo se guarda en un solo archivo, `MLBTS\profile\offline-packages\dd-state.json`. Curveball lo protege así:

- **Copia automática** cada vez que abres el juego, si hubo cambios. Se conservan las cinco últimas y además una de cada uno de
  los últimos diez días que jugaste.
- **Reparación automática.** Si el archivo se daña, por ejemplo por un apagón, vuelve la última copia buena y el archivo dañado
  se aparta sin borrarlo.
- **Actualizar, reparar o quitar Diamond Dynasty no borra tu equipo.**

Para manejarlo a mano, cierra el juego y abre **`MLBTS\packages\diamond-dynasty.bat`**:

| Opción | Para qué |
|---|---|
| 1. Ver el estado | Qué está activado, cuántas cartas hay, cómo está tu equipo y qué falta |
| 2. Guardar una copia | Antes de probar algo arriesgado |
| 3. Volver a una copia anterior | Lo que tienes ahora se guarda antes, así que puedes deshacerlo |
| 4. Descargar cartas nuevas | Cartas e imágenes que falten |
| 5. Descargar equipamiento nuevo | Bates, medias, iconos y demás |

## Si algo falla

Empieza por `diamond-dynasty.bat`, opción 1: avisa de los problemas más comunes.

| Qué ves | Qué hacer |
|---|---|
| "Network error" al entrar | El servidor no estuvo listo a tiempo. Cierra el juego y ábrelo otra vez. Si se repite, mira el informe de abajo |
| Cartas con una silueta | Falta su imagen. Opción 4 y reinicia. Unas pocas no tienen imagen en la web |
| Solo salen cartas Live | Falta la lista de cartas. Opción 4 |
| La pestaña de F1 dice "Not installed" | Falta añadirlo en el instalador |
| Un ajuste no cambia nada | Reinicia el juego |
| El juego va justo de memoria | Abre una consola en `MLBTS\packages` y ejecuta `repack-card-art.bat 256`: imágenes más pequeñas |

**Para informar de un problema:** añade `MLB_DD_TRACE=1` a `mlb.cfg`, repite lo que falla y adjunta en un
[informe](https://github.com/Manuel15160410/curveball/issues):

- `MLBTS\logs\packages-server.log`
- `MLBTS\logs\mlb.log`
- la carpeta más reciente de `MLBTS\profile\offline-packages\dd-trace\`

Cópialos **antes** de volver a abrir el juego, porque se reemplazan. Después quita esa línea de `mlb.cfg`.

## Preguntas frecuentes

**¿Se conecta a los servidores del juego o usa mi cuenta?**
No. El juego solo habla con un programa en tu PC. No hay cuenta ni inicio de sesión, y tu progreso no pasa a ninguna consola.
Las descargas salen de las páginas públicas de theshow.com, más una biblioteca de imágenes (Pillow) de PyPI.

**¿Puedo comprar Stubs?**
No, ni hace falta: se ganan jugando, o activas **Max Stubs**.

**¿Es idéntico al juego con conexión?**
No del todo. Las cartas, los programas y muchas recompensas siguen los datos públicos. Lo que no está publicado (algunas
misiones, probabilidades y textos) lo han completado los autores del servidor. La lista exacta está en
[README-DD.md](../tools/packages/README-DD.md#known-limitations), en inglés.

**¿Cómo lo quito?**
`Curveball.exe` con **Shift**, y **Remove** junto a Diamond Dynasty. Los archivos del juego vuelven a como estaban. Tu equipo y
las descargas se quedan por si vuelves.

## Cómo funciona por dentro

Diamond Dynasty es un modo en línea: el juego pide cada dato (tu equipo, los sobres, las misiones) a un servidor. Curveball pone
un servidor pequeño en tu PC que responde a esas mismas peticiones:

```
juego (mlb.exe)  <-- solo dentro de tu PC -->  servidor (MLBTS\packages)  -->  tu equipo (dd-state.json)
```

El servidor se abre y se cierra con el juego, y solo escucha en `127.0.0.1`, así que nadie puede entrar desde fuera. Lee los
jugadores de los archivos de tu juego y las demás cartas de la lista descargada.

La base es el servidor de [show26-pc](https://github.com/ChronoRixun/show26-pc), de **ChronoRixun**, que **rad1n5ky** adaptó a
[Fastball](https://github.com/sam110411/fastball), de **sam110411**. Curveball añade las copias de seguridad, la herramienta
`diamond-dynasty.bat`, varios arreglos y esta guía. Los detalles técnicos están en
[README-DD.md](../tools/packages/README-DD.md).
