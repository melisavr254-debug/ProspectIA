# CONTEXTO_NEGOCIO.md

## Propósito

Este documento proporciona contexto del negocio para mejorar la calidad del análisis realizado por el modelo de inteligencia artificial en la calificación de llamadas de ventas.

El contexto aquí descrito no sustituye las 15 preguntas de evaluación ni los filtros invisibles definidos para el sistema. Su función es complementar el prompt para que la IA pueda interpretar mejor el tipo de prospecto, los problemas comunes y las señales positivas o de alerta que pueden aparecer durante una llamada.

## Tipo de prospecto que se busca

El prospecto ideal suele ser una empresa, preferentemente con más de 20 empleados.

Generalmente, son empresas que ya intentaron implementar un ERP o que actualmente cuentan con algún sistema empresarial, pero que todavía presentan problemas operativos, procesos arraigados, información dispersa o resistencia al cambio.

## Perfil del prospecto ideal

Un prospecto puede considerarse más viable cuando presenta características como:

- Es una empresa, preferentemente con más de 20 empleados.
- Ya intentó implementar un ERP o cuenta actualmente con algún sistema.
- Reconoce que sus procesos actuales tienen fallas.
- Identifica problemas relacionados con operación reactiva, falta de planeación, inventarios o control de datos.
- Muestra apertura para mejorar sus procesos internos.
- Existe disposición para conversar sobre una posible solución.
- La dirección muestra compromiso o interés en realizar cambios.
- El prospecto reconoce que necesita mejorar la forma en que actualmente trabaja la empresa.

## Problemas comunes detectados

Entre los problemas más comunes que pueden aparecer en las llamadas se encuentran:

- Procesos muy arraigados o heredados.
- Resistencia al cambio dentro de la organización.
- Operación reactiva o trabajo bajo demanda.
- Falta de planeación.
- Silos de información entre áreas.
- Debilidad en el manejo de inventarios.
- Falta de control de datos en piso u operación.
- Intentos previos de implementación que no generaron los resultados esperados.
- Dificultad para modificar hábitos de liderazgo o formas internas de trabajo.

Un problema frecuente es que la empresa continúe trabajando de la misma manera aunque existan fallas, bajo ideas como: “así se han hecho siempre las cosas” o “aunque tenga fallas, no hay otra manera de hacerlo”.

## Interpretación del contexto

La frase “así se han hecho siempre las cosas” debe interpretarse según el contexto de la llamada.

Puede considerarse una señal positiva si el prospecto reconoce que esa forma de trabajo ya está generando fallas y muestra apertura para cambiar.

Puede considerarse una alerta si el prospecto utiliza esa idea como justificación para no cambiar, no mejorar o no involucrar a la dirección.

Por esta razón, la IA debe analizar no solo la frase aislada, sino la intención del prospecto, el nivel de reconocimiento del problema y la disposición para modificar procesos internos.

## Señales positivas

Se pueden considerar señales positivas cuando el prospecto:

- Reconoce que existe un problema real en su operación.
- Menciona que ya intentó implementar un ERP o alguna herramienta.
- Explica con claridad qué está fallando en sus procesos.
- Identifica consecuencias de seguir trabajando igual.
- Muestra apertura al cambio.
- Reconoce que necesita mejorar la planeación, inventarios o control de información.
- Acepta que la dirección debe involucrarse para lograr una mejora.
- Está dispuesto a conversar sobre una posible solución.

## Señales de alerta

Se pueden considerar señales de alerta cuando el prospecto:

- Quiere seguir trabajando de la misma forma, aunque existan fallas.
- Justifica los problemas únicamente por la cultura interna o por la antigüedad de la empresa.
- No reconoce responsabilidad interna sobre el problema.
- No existe compromiso real de la dirección.
- Solo muestra interés técnico, pero no aporta información sobre su necesidad o situación actual.
- No logra explicar con claridad qué problema desea resolver.
- Minimiza las fallas actuales.
- Se resiste a cambiar procesos o hábitos internos.

## Frases representativas

Algunas frases o ideas representativas que pueden aparecer en llamadas son:

- “Así se hacían las cosas desde antes y así las vamos a seguir haciendo.”
- “Aunque tenga fallas, aquí no hay otra manera.”
- “La empresa tiene muchos procedimientos muy arraigados a la vieja escuela.”
- “No hemos tenido avances tan sustanciosos como esperábamos.”
- “El problema es que la información está dispersa.”
- “Estamos trabajando de forma muy reactiva.”
- “Queremos pasar de trabajar bajo demanda a algo más planeado.”
- “El problema más grave es que no hay compromiso real de la dirección.”

Estas frases son ejemplos de referencia. No deben utilizarse para inventar información dentro del análisis.

## Consideración sobre el proceso de llamadas

En el proceso actual de llamadas no siempre se profundiza en todas las preguntas de evaluación. En algunos casos, si el prospecto muestra apertura a la conversación, puede ser canalizado a una reunión aunque no se hayan obtenido todos los datos de calificación.

Por esta razón, el prompt debe conservar las clasificaciones:

- Pregunta no realizada.
- Información insuficiente.

Estas clasificaciones permiten identificar cuando la llamada no contiene evidencia suficiente para evaluar un criterio.

## Insight del negocio

Cambiar un sistema puede ser más sencillo que cambiar hábitos de liderazgo o formas internas de trabajo.

Por ello, no basta con que la empresa tenga un problema técnico o necesite un sistema. También es importante identificar si existe apertura al cambio, compromiso de la dirección y disposición para modificar procesos internos.

## Regla de uso para la IA

La IA debe usar este contexto únicamente como apoyo para interpretar mejor la transcripción de la llamada.

No debe inventar información que no aparezca en la conversación.

Si la transcripción no contiene evidencia suficiente sobre un criterio, la IA debe clasificarlo como “Pregunta no realizada” o “Información insuficiente”, según corresponda.