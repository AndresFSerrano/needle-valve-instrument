# Medición de presión y flujo de gas con apertura controlada de una válvula de aguja

Proyecto final de Laboratorio Avanzado I (302711), Universidad de Antioquia, semestre 2026-2.

Autores: Andrés Felipe Serrano Barrios y Cristian Alexis Gómez Jaramillo.

Instrumento que abre una válvula de aguja con un motor de paso y mide el caudal resultante. Compara un sensor de paletas construido en el proyecto con un YF-S401 comercial, usando una probeta como referencia de volumen. La primera etapa trabaja con agua. La presión se agregará después con el sensor disponible en la universidad o con un Pirani.

![Pantalla de la aplicación, con datos del simulador](docs/pantalla.png)

*Pantalla de la aplicación con datos del simulador.*

## Componentes

| Parte | Elemento | Función |
|---|---|---|
| Variable de acción | Motor de paso de 2048 pasos por vuelta, driver de 4 fases | Mueve la válvula en un recorrido de 2,5 vueltas |
| Posición | Encoder de cuadratura | Compara el giro real con los pasos ordenados |
| Sensor construido | Rotor de paletas, LED y receptor infrarrojos, comparador LM358 | Cuenta el paso de cada paleta por el haz |
| Sensor de referencia | YF-S401 | Cuenta pulsos proporcionales al caudal |
| Referencia de volumen | Probeta de 250 mL y jeringa de 60 mL | Calibra los dos sensores |
| Control | Arduino Uno | Mide, mueve el motor y envía los datos por USB |

## Modelo

Cada corrida entrega los pulsos *N* de un sensor y el volumen *V* leído en la probeta. La calibración ajusta una recta por el origen:

![N = k V; k = suma de V por N sobre suma de V al cuadrado](docs/formulas/calibracion.png)

La incertidumbre de *k* es la mayor entre la dispersión del ajuste y el límite de lectura de la probeta, con resolución *δV*:

![u(k) = máximo entre la dispersión del ajuste y el límite de lectura](docs/formulas/incertidumbre.png)

El caudal *Q* sale de la frecuencia de pulsos *f* como *Q = f / k*. Los dos sensores se comparan con la pendiente *m* y la diferencia *Δ*. El error de cada sensor frente a la probeta es *ε*:

![Comparación entre sensores y error frente a la probeta](docs/formulas/comparacion.png)

La posición *p* de la válvula equivale a *n* vueltas y *s* pasos:

![n = n máximo sobre p máximo por p; s = n por pasos por vuelta](docs/formulas/valvula.png)

El control de caudal corrige la posición cuando el error supera una banda muerta, con ganancia *G* y caudal deseado *Q\**:

![p siguiente = p actual + G por el error de caudal](docs/formulas/control.png)

## Instalación

Requiere Python 3.11 o superior. Para cargar el programa en la placa desde la aplicación se necesita además [arduino-cli](https://arduino.github.io/arduino-cli/).

En Windows:

```
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python -m needle_valve_instrument
```

En Linux y Mac:

```
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
.venv/bin/python -m needle_valve_instrument
```

En Linux, el usuario debe pertenecer al grupo `dialout` para abrir el puerto serie.

## Uso

Toda la aplicación está en una sola pantalla y funciona aunque falte alguna parte del montaje.

1. **Conectar** detecta la placa. Si aún no tiene el programa, **Cargar programa** lo instala.
2. **Protoboard** dibuja las conexiones según la configuración, cable por cable.
3. Cada paso de agua aparece como una corrida. En la tabla se escribe el volumen leído en la probeta.
4. **Guardar**, en la gráfica de calibración, fija los pulsos por mL de los dos sensores.
5. **Motor y válvula** mueve el motor por pasos, vueltas o posición. **Iniciar barrido** recorre todas las posiciones con una espera fija y regresa a cero.
6. **Tomar datos** guarda la toma en `datos/`.
7. **Configuración** cambia la placa, el puerto, los pines, el motor, el encoder y la carpeta de datos.

El puerto `simulador` permite usar la aplicación sin hardware.

Cada toma genera tres archivos: `muestras_<fecha>.csv`, `corridas_<fecha>.csv` y `configuracion_<fecha>.json`, con la configuración usada.

## Protocolo serie

Texto a 115200 baudios, una orden por línea.

| Orden | Efecto |
|---|---|
| `WHO?` | Pide la identificación de la placa |
| `CFG <paletas> <yf> <a0> <a1> <motor> <p1> <p2> <p3> <p4> <intervalo> <encoder> <a> <b>` | Configura pines, motor y encoder |
| `MOV <pasos>` | Va a una posición absoluta |
| `JOG <pasos>` | Se mueve de forma relativa |
| `SPD <µs>` | Cambia el intervalo entre pasos |
| `STP` | Detiene el motor |
| `ZER` | Fija el cero del motor y del encoder |
| `RST` | Pone en cero los contadores de pulsos |

La placa responde cada 100 ms con `S <t_ms> <a0> <a1> <paletas> <yf> <pasos> <estado> <encoder>`. El motor avanza sin bloquear el programa, así que las lecturas siguen llegando mientras gira.

## Estructura

```
firmware/instrument/   programa del Arduino
src/needle_valve_instrument/
  domain/              reglas de calibración, comparación, válvula y cableado
  application/         puertos y casos de uso
  infrastructure/      puerto serie, simulador, archivos y arduino-cli
  ui/                  interfaz en PySide6 y PyQtGraph
guias/conexion/        guía de conexión del sensor de paletas
guias/rotor/           guía de corte y plantilla del rotor
tests/                 pruebas automáticas
```

Otra placa, motor o sensor se agrega como un adaptador nuevo, sin cambiar la lógica. La presión queda definida como el puerto `PressureSensor`.

Las pruebas se corren con `python -m pytest`. La guía de conexión describe el montaje físico del sensor; el programa vigente es `firmware/instrument`.

## Estado

Probado en Windows con un Arduino Uno, sin sensores ni motor conectados, y con el simulador. Falta validar con el motor y el encoder reales, medir con agua y probar en Linux y Mac.
