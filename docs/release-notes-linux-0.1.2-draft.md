> **Sustituido:** lo que incluye Linux en la 0.1.2, ya corregido, está en `docs/release-notes-0.1.2.md`. Este borrador queda como
> historial; sus requisitos (glibc, clang) no eran exactos.

# Curveball 0.1.2 — Soporte experimental para Linux (BORRADOR — sin publicar)

> Estado: **borrador**. No se publica con este commit; espera la validación en hardware Linux real (fase 2 de
> `docs/linux.md`) y la decisión del mantenedor. Cuando se publique, este archivo se renombra a
> `docs/release-notes-0.1.3.md` (o la versión que corresponda) y el release de GitHub lleva **los dos assets**:
> `Curveball-<version>-windows.zip` y `Curveball-<version>-linux.zip` (`docs/release.md`, "Dos assets, un release").

## 🐧 Soporte experimental para Linux

Curveball incorpora su primer port nativo para Linux.

### Características

- Runtime nativo para Linux.
- Renderizado mediante Vulkan.
- Gestión de ventanas, audio y controles mediante SDL3.
- Instalador y actualizador para Linux.
- Compatibilidad con sistemas x86-64-v3.

### Estado: EXPERIMENTAL

Esta implementación ha superado las pruebas automatizadas disponibles, pero todavía necesita validación en
hardware Linux real.

Se agradecen los informes de errores, problemas gráficos y pruebas de compatibilidad de la comunidad.

Steam Deck todavía no cuenta con validación oficial.

### Qué incluye esta versión (resumen del trabajo)

- **Runtime Linux nativo**: `platform/linux.c` (kernel, hilos, memoria, write-watch), `audio_sdl.c` (SDL3),
  ventana y menú SDL3 (`gfx_window_sdl.c`, `menu_sdl.cpp`), teclado en pantalla SDL y `keys.h` compartido.
- **Segunda descarga**: `Curveball-<version>-linux.zip` con `mlb` (ELF) y `libmlbrt.a` para Linux, SDL3 incluido
  (`$ORIGIN`), traductor de shaders linux-x64; el de Windows no cambia.
- **Instalador y actualizador para Linux**: detección de dependencias (kernel 6.7+, Vulkan 1.3 real, x86-64-v3 con
  flags, tkinter/numpy/lz4) con instrucciones de instalación por distribución, compilación con el clang del
  sistema, y actualizador que solo acepta su propio paquete y **verifica el SHA-256 obligatoriamente**.
- **Correcciones que también benefician a Windows**: el actualizador leía un grupo de captura inexistente
  (`IndexError` con cualquier release), el aviso de CPU pasó de "AVX2" al nivel real de compilación
  (x86-64-v3), y Vulkan se comprueba con un dispositivo real en vez de la existencia del cargador.
- **Pruebas**: 30 pruebas unitarias del instalador y los checks nuevos en CI (traductor Linux, compilación de
  todas las fuentes runtime Linux, Python 3.10 = piso Ubuntu 22.04), más las existentes de Windows.

### Requisitos (Linux)

Kernel 6.7 o posterior, glibc 2.35 o posterior, driver con Vulkan 1.3, CPU x86-64-v3 (AVX2 **y** BMI1/BMI2, FMA,
F16C, MOVBE, LZCNT), y del repositorio de la distribución: clang, lld, ninja, python3 con tkinter, numpy y lz4.
SDL3 va incluido en el paquete. La instalación y el primer arranque, paso a paso: `README.txt` del paquete y
`docs/linux.md`.

### Qué está verificado y qué no

Verificado en pruebas automatizadas y en la máquina de desarrollo (WSL2 Ubuntu 24.04, GPU real enumerada):
compilación nativa completa, instalador, actualizador (con verificación SHA-256 obligatoria), release
ensamblado de extremo a extremo y detección de CPU/Vulkan. **No** verificado: ejecución del juego en hardware
Linux real (no hay RomFS ni llaves en la máquina de desarrollo), rendimiento, latencia de audio y Steam Deck.