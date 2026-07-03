# README.md

## Propósito de la carpeta

Esta carpeta contiene los archivos de contexto y el prompt de inteligencia artificial utilizados para el análisis de llamadas de ventas dentro del proyecto.

El objetivo de estos archivos es mejorar la calidad de la calificación generada por la IA, proporcionando contexto del negocio, tipo de prospecto buscado, señales positivas, señales de alerta y reglas de evaluación.

## Archivos incluidos

### CONTEXTO_NEGOCIO.md

Describe el tipo de prospecto que se busca, los problemas comunes que suelen presentarse en llamadas, las señales positivas, señales de alerta y frases representativas proporcionadas por el área de ventas.

Este archivo sirve como contexto de apoyo para que la IA interprete mejor las transcripciones.

### PROMPT_IA.md

Contiene el prompt principal que será enviado al modelo de IA junto con la transcripción de la llamada.

Este prompt incluye las instrucciones para evaluar las 15 preguntas agrupadas en 3 filtros invisibles, generar el diagnóstico del prospecto, calcular la calificación de cobertura del setter y construir el resumen completo para CRM.

## Uso esperado

Durante la ejecución del sistema, el backend deberá combinar:

1. El contexto del negocio.
2. El prompt principal.
3. La transcripción de la llamada.

De esta forma, el modelo de IA tendrá mayor información para interpretar correctamente la conversación y generar una calificación más precisa.

## Regla importante

El contexto del negocio no debe utilizarse para inventar información.

La IA debe basar la evaluación en la transcripción de la llamada. Si no existe evidencia suficiente, deberá clasificar el criterio como “Pregunta no realizada” o “Información insuficiente”.