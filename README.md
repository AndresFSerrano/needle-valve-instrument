# Medición de presión y flujo de gas con apertura controlada de una válvula de aguja

Proyecto final de Laboratorio Avanzado I (302711), Universidad de Antioquia, semestre 2026-2.

Autores: Andrés Felipe Serrano Barrios y Cristian Alexis Gómez Jaramillo.

## Contenido

- `firmware/sensor_paletas/`: programa del Arduino Uno. Cuenta los pulsos del sensor de paletas (pin 2) y del YF-S401 (pin 3), y lee el receptor infrarrojo (A0) y el trimmer (A1).
- `herramientas/registrar.py`: guarda las lecturas del puerto serie en CSV y resume cada corrida.
- `guias/conexion/`: guía de conexión del circuito y sus scripts.
- `guias/rotor/`: guía de corte y plantilla del rotor de paletas, con sus scripts.
- `datos/`: mediciones. La carpeta se crea con la primera toma.

## Uso

Cargar el programa:

```
arduino-cli compile --fqbn arduino:avr:uno firmware/sensor_paletas
arduino-cli upload --fqbn arduino:avr:uno -p COM3 firmware/sensor_paletas
```

Registrar una toma:

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python herramientas\registrar.py --port COM3 --channel yf
```

`--channel` indica qué contador define una corrida: `yf` o `paddle`. Cada toma genera `muestras_<fecha>.csv` y `corridas_<fecha>.csv`.

El programa envía cada 200 ms, a 115200 baudios, las columnas `t_ms`, `A0`, `A1`, `paddle` y `yf`. Abrir el puerto reinicia la placa y pone los contadores en cero.

Para regenerar las guías hacen falta matplotlib y, para los renders, Blender.
