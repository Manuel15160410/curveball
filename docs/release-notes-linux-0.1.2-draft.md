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