# Control del caudal de aire con una válvula de aguja motorizada

Proyecto final de Laboratorio Avanzado I (302711), Universidad de Antioquia, semestre 2026-2.

Autores: Andrés Felipe Serrano Barrios y Cristian Alexis Gómez Jaramillo.

Instrumento que abre una válvula de aguja con un motor de paso, mide el caudal de aire que la atraviesa y lo lleva a un valor pedido. El caudal se mide a la salida con un YF-S401 y a la entrada con un sensor de paletas propio: el rotor de un YF-S201 reducido a cuatro aspas, leído por infrarrojo, que se probó en un cuerpo de jeringa y dentro de la carcasa original del YF-S201, donde también lo lee su sensor Hall. El aire lo impulsa un soplador BLDC alimentado directo de una fuente.

![Pantalla de la aplicación durante una medición](docs/pantalla_real.jpg)

*Pantalla de la aplicación con el montaje real: los tres caudales en L/min y la apertura.*

## Componentes

| Parte | Elemento | Función |
|---|---|---|
| Variable de acción | Motor de paso 28BYJ-48 de 2048 pasos por vuelta, driver ULN2003 | Mueve la válvula de aguja en un recorrido de 2,61 vueltas |
| Posición | Encoder de un canal: sensor de herradura H2010 y disco ranurado o engranaje en el eje del motor | Compara el giro real con los pasos ordenados y encuentra el cero |
| Cero, opcional | Final de carrera | Marca la válvula cerrada |
| Sensor construido | Rotor del YF-S201 con cuatro aspas, LED y receptor infrarrojos, comparador LM358, en cuerpo de jeringa o en la carcasa del YF-S201 | Cuenta el paso de cada aspa por el haz |
| Sensor Hall | YF-S201, con el mismo rotor | Lee el rotor con su sensor original para comparar |
| Sensor de salida | YF-S401 | Cuenta pulsos proporcionales al caudal que sale de la válvula |
| Fuente de aire | Soplador Delta BFN0724SS-01, driver ZS-X11H y fuente UNI-T UTP1305 | Impulsa el aire; el caudal se fija con el voltaje |
| Referencia de volumen | Probeta de 250 mL y jeringa de 60 mL | Calibra los sensores con líquido y con gas |
| Control | Arduino Uno | Mide, mueve el motor y envía los datos por USB |

## Modelo

Cada corrida entrega los pulsos *N* de un sensor y su volumen *V*. La calibración ajusta por mínimos cuadrados el modelo elegido: proporcional, lineal, polinomio de grado 2 o 3, o una fórmula propia con parámetros *θ*:

![N = k V; N = k V + b; N = suma de a_j V^j hasta 3; N = f(V; θ)](docs/formulas/modelos.png)

En el modelo proporcional, *k* y su incertidumbre son la mayor entre la dispersión del ajuste y el límite de lectura de la probeta, con resolución *δV*:

![N = k V; k = suma de V por N sobre suma de V al cuadrado](docs/formulas/calibracion.png)

![u(k) = máximo entre la dispersión del ajuste y el límite de lectura](docs/formulas/incertidumbre.png)

En los demás modelos, las incertidumbres salen de la covarianza del ajuste. La fórmula propia se ajusta por mínimos cuadrados no lineales desde varios puntos de partida. La calidad del ajuste se mide con *R²*, y el caudal *Q* sale de la frecuencia de pulsos *f* dividida por la pendiente del modelo en el volumen medio de la calibración:

![R² = 1 − suma de residuos al cuadrado sobre la variación total; Q = f / N'(V medio)](docs/formulas/ajuste.png)

El volumen de una corrida se obtiene invirtiendo el modelo. Cada fluido, líquido o gas, tiene su propia calibración. Los dos sensores se comparan con la pendiente *m* y la diferencia *Δ*. El error de cada sensor frente a la probeta es *ε*:

![Comparación entre sensores y error frente a la probeta](docs/formulas/comparacion.png)

El recorrido de *n*max vueltas se divide en *p*max posiciones. La posición *p* equivale a la apertura *u*, en porcentaje, a *n* vueltas y a *s* pasos:

![u = 100 p sobre p máximo; n = n máximo sobre p máximo por p; s = n por pasos por vuelta](docs/formulas/valvula.png)

El cero es la posición con la aguja en el asiento, y la aplicación lo busca al conectar con la placa. Con encoder, primero abre un cuarto de vuelta con fuerza normal, para que el encoder cuente aunque la válvula ya esté cerrada. Luego el motor cierra la válvula con una sola bobina encendida, con menos fuerza, para que al tocar el asiento patine en vez de apretar la aguja. Cierra hasta que da *s*cero pasos sin que el encoder, de *c* cuentas por vuelta, cuente ninguna, porque la aguja tocó el asiento y el eje dejó de girar. El cero solo se acepta si el encoder contó al menos una vez durante el cierre; si no contó, no hay forma de saber que la aguja llegó al asiento. Si está marcado el final de carrera, cierra hasta que el interruptor se cierra. Si da *s*max pasos sin encontrar el cero, vuelve a donde empezó sin fijarlo. **Buscar el cero al conectar**, en Configuración, apaga la búsqueda; entonces el 0 % es la posición de la válvula al encender la placa o la que fije `ZER`. La aplicación abre el puerto sin reiniciar el Arduino, así que la posición se conserva al desconectar y volver a conectar:

![pasos sin cuentas = 1,5 pasos por vuelta sobre c; pasos máximos = 1,2 n máximo por pasos por vuelta](docs/formulas/cero.png)

En modo automático la aplicación lleva el caudal *Q* al caudal deseado *Q\** moviendo la válvula con pasos *Δp*. El primer paso es un cuarto del recorrido. Cada vez que el caudal pasa al otro lado de *Q\** el paso se reduce a la mitad, y mientras sigue del mismo lado crece un 20 %. La válvula se detiene cuando el error queda dentro de la tolerancia *δQ*, que es el 5 % de *Q\** o la resolución del sensor en la ventana *τ* si esta es mayor, y vuelve a moverse cuando el error supera el doble de *δQ*. Entre una corrección y la siguiente espera el tiempo *T* de **Control** en Configuración, 2 s por defecto:

![p siguiente = p actual + Δp por el signo del error; tolerancia = máximo entre 5 % de Q* y 1/(k τ)](docs/formulas/control.png)

Esa búsqueda es el método por defecto. En Configuración, **Control** permite cambiarla por un PID, que cada periodo *T* fija la apertura *u* de la válvula, en porcentaje, a partir del error *e* entre *Q\** y *Q*. La acción integral corrige el error que queda, y se congela mientras la apertura está en 0 % o en 100 %. La derivada usa el caudal medido, así un cambio de *Q\** no produce un salto. Al aplicar un caudal deseado el PID arranca desde la apertura que tiene la válvula, y si en un periodo no llegó una lectura nueva espera al siguiente.

**Sintonizar** calcula *Kp* y *Ti* con una prueba de escalón. Primero mantiene la apertura hasta que el caudal se estabiliza, y si la válvula está por debajo del 10 % la lleva antes al 30 %. Luego abre un 20 % más, o cierra un 20 % si no cabe, y registra el caudal hasta que vuelve a estabilizarse o pasa un minuto. De esa respuesta salen la ganancia *K*, la constante de tiempo *τ* y el retardo *θ* de un modelo de primer orden, con los instantes en que el caudal recorre el 28,3 % y el 63,2 % del cambio. Las ganancias salen de las reglas SIMC de Skogestad, que suman al retardo la mitad del periodo. Quedan guardadas en Configuración y la válvula se queda quieta hasta que se aplique un caudal deseado:

![PID con derivada sobre la medición, modelo de primer orden con retardo, ajuste de dos puntos y reglas SIMC](docs/formulas/pid.png)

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

La aplicación funciona aunque falte alguna parte del montaje y tiene tres pestañas:

| Pestaña | Contenido |
|---|---|
| Medición | Modo y caudal deseado, motor y válvula, gráfica en vivo con la hora y corridas |
| Calibración | Modelo de calibración con R², comparación entre sensores, curva de la válvula y corridas con su uso |
| Configuración | Partes conectadas, conexiones cable por cable, placa, pines, motor, encoder, control, unidades y carpeta de datos |

1. **Conectar** detecta la placa. Si aún no tiene el programa, **Cargar programa** lo instala.
2. En Configuración, **Partes conectadas** marca lo que está montado, y lo demás desaparece de la pantalla y del esquema. Marcar o no el **YF-S201** elige el juego de calibraciones de esa línea, porque la carcasa cambia la restricción del circuito. Con solo el YF-S401, sus tres cables van directo al Arduino. **Unidades** fija el volumen (mL, L, cm³, m³, in³, ft³, gal o fl oz) y el tiempo (s, min o h), y el caudal se muestra en volumen por tiempo.
3. **Líquido** o **Gas**, en el encabezado, elige el fluido de trabajo.
4. **Modo** define quién mueve la válvula. En **Manual** la mueven los mandos de **Motor y válvula**. En **Automático** se elige el sensor y el caudal deseado, que solo cuenta al pulsar **Aplicar** o Enter. La aplicación mueve la válvula hasta alcanzarlo, necesita la calibración guardada de ese sensor y oculta los mandos manuales salvo **Detener**. Con el método PID aparece además **Sintonizar**, y **Detener** cancela la sintonía.
5. **Motor y válvula** muestra en grande la apertura real. La barra y la casilla fijan la apertura pedida, que se alcanza con **Ir**, y **Cerrar** y **Abrir** la mueven de a 1 %. Mientras se busca el cero, la apertura se muestra como «—», y si no se encontró, como «Sin cero». Al encontrarlo, debajo aparece la apertura que tenía la válvula al iniciar, que es lo que cerró hasta trancarse. La velocidad del motor es **Tiempo entre pasos**, en Configuración. **Fijar aquí** toma la apertura actual como 0 %. En el último 3 % del recorrido, hacia el 0 % o hacia el 100 %, el motor avanza con una sola bobina, con menos fuerza, para no trancar la aguja contra el tope.
6. Cada paso de fluido aparece como una corrida. La corrida se cierra tras una pausa de más de 2 s o cuando la válvula empieza a moverse, y queda con su apertura y su fluido. En la tabla se escribe el volumen, y la columna **Uso** la marca como **Calibración** o **Prueba**. **Exportar** guarda la tabla en CSV, con el separador elegido, o en Excel.
7. En la pestaña Calibración se elige el modelo y se ven sus coeficientes y su R². Al pulsar un punto se marca su corrida en la tabla, y **Descartar** la quita del ajuste. **Guardar** fija el modelo con sus corridas, que se pueden revisar al abrir de nuevo la aplicación.
8. La gráfica en vivo usa la hora del computador y marca el inicio y el fin de cada toma. **Detener gráfica** muestra todo lo medido, hasta unas cuatro horas, sin dejar de medir. Con motor, **Ver apertura** agrega debajo la apertura de la válvula en el tiempo, la real y la pedida, en la misma escala de hora que el caudal. Los tres sensores se muestran en caudal; el YF-S201 usa su calibración o, si no la tiene, el valor nominal de su hoja de datos. **Eje Y automático** cambia a **Eje Y fijo** con un mínimo y un máximo, que quedan guardados.
9. **Tomar datos** guarda la toma en `datos/`.

La calibración y el montaje se guardan en `config/instrument.json`, que va en el repositorio, así que cada commit los lleva a los demás computadores. El puerto, la ruta de arduino-cli, el fluido y las unidades quedan en cada computador.

El puerto `simulador` permite usar la aplicación sin hardware. Da un caudal continuo que sigue la apertura de la válvula con un retardo de 0,5 s y una constante de tiempo de 2 s, no busca el cero, y la pantalla lo marca como **Simulado**.

Cada toma genera tres archivos: `muestras_<fecha>.csv`, `corridas_<fecha>.csv`, con el fluido y el uso de cada corrida, y `configuracion_<fecha>.json`, con la configuración usada. Estos archivos guardan siempre mL y segundos. Los del simulador llevan además el prefijo `simulado_`.

## Protocolo serie

Texto a 115200 baudios, una orden por línea. Al abrir el puerto la aplicación manda una línea vacía antes de `WHO?`, porque la placa puede recibir un carácter suelto en ese momento.

| Orden | Efecto |
|---|---|
| `WHO?` | Pide la identificación de la placa |
| `CFG <paletas> <yf> <a0> <a1> <motor> <p1> <p2> <p3> <p4> <intervalo> <encoder> <a> <b> <final> <pin final> <cierre>` | Configura pines, motor, encoder y final de carrera |
| `MOV <pasos>` | Va a una posición absoluta |
| `JOG <pasos>` | Se mueve de forma relativa |
| `SPD <µs>` | Cambia el intervalo entre pasos |
| `STP` | Detiene el motor |
| `ZER` | Fija el cero del motor y del encoder |
| `LIM <recorrido> <tramo>` | Da los pasos del 0 % al 100 % y el tramo junto a cada tope que se recorre con una sola bobina; la aplicación lo manda tras `READY` |
| `HOM <pasos> <sin cuentas> <retroceso>` | Abre `<retroceso>` pasos con fuerza normal y luego cierra como mucho `<pasos>` con menos fuerza hasta que el final de carrera se cierre o el encoder, después de contar al menos una vez, no cuente en `<sin cuentas>` pasos, y ahí fija el cero |
| `PNL <hall> <pwm> <perilla> <perilla válvula> <pantalla> <inv> <inv válvula>` | Configura el YF-S201; la aplicación manda −1 y 0 en los demás campos porque el montaje no usa pantalla, perillas ni PWM del soplador |
| `CAL <hall> <paletas> <yf>` | Da los pulsos por litro de cada canal, que la placa guarda en la EEPROM |
| `RST` | Pone en cero los contadores de pulsos |

En `CFG`, `<motor>` es 0 sin motor, 1 para STEP/DIR y 2 para 4 fases. `<encoder>` es 0 sin encoder, 1 de cuadratura y 2 de un canal. El de un canal usa solo `<a>`, cuenta un flanco por diente y toma el sentido del motor. `<final>` es 1 si hay final de carrera, entre `<pin final>` y GND, y `<cierre>` es el signo de los pasos que cierran la válvula (−1, o 1 con el giro invertido).

La placa responde cada 10 ms con `S <t_ms> <a0> <a1> <paletas> <yf> <pasos> <estado> <encoder> <final> <cero> <hall> <pwm>`, donde `<hall>` son los pulsos del YF-S201, `<final>` es el final de carrera (0 sin él, 1 abierto, 2 cerrado) y `<cero>` el estado de la búsqueda del cero. El motor avanza sin bloquear el programa, así que las lecturas siguen llegando mientras gira.

## Estructura

```
config/                calibración y montaje compartidos
firmware/instrument/   programa del Arduino
src/needle_valve_instrument/
  domain/              reglas de calibración, comparación, válvula y cableado
  application/         puertos y casos de uso
  infrastructure/      puerto serie, simulador, archivos y arduino-cli
  ui/                  interfaz en PySide6 y PyQtGraph
tests/                 pruebas automáticas
ensayos/               datos, gráficas y scripts de las pruebas con el montaje
```

Otra placa, motor o sensor se agrega como un adaptador nuevo, sin cambiar la lógica. La presión queda definida como el puerto `PressureSensor`.

Las pruebas se corren con `python -m pytest`.

## Estado

Probado con un Arduino Uno en Windows y Mac, y con el simulador. Con agua, el YF-S401 dio *k* = 4,87 ± 0,10 pulsos por mL; con aire empujado por jeringa, *N* = *k* (*V* − *V₀*) con *k* = 5,05 ± 0,19 pulsos por mL y *V₀* ≈ 14 mL.

Con el motor montado en la válvula y el soplador como fuente se midió la curva de caudal contra apertura en cinco réplicas: corte entre el 7,5 y el 12,5 % de apertura, histéresis entre el 10 y el 35 % y saturación por encima del 40 %. El modelo de válvula instalada con característica lineal ajustó mejor que el de apertura rápida y el isoporcentual, con autoridad *N* ≈ 0,01. El sensor de paletas en cuerpo de jeringa repite como el YF-S401 pero pierde aire antes de la válvula; en la carcasa del YF-S201 la fuga baja y el rango crece, con una dispersión cinco veces mayor, y la lectura infrarroja coincide con la del Hall. El control por búsqueda alcanza el caudal pedido fuera de la zona de corte y oscila dentro de ella.

Los datos, las gráficas y los scripts de esas pruebas están en `ensayos/2026-12-09-valvula/`. La búsqueda automática del cero se probó sin la válvula; con la válvula acoplada el cero se fija con la válvula cerrada a mano. Falta medir el caudal real del soplador con una referencia de volumen, sellar los orificios del sensor de paletas y probar en Linux.
