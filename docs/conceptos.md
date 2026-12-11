# Glosario de conceptos

Cada concepto, para qué se usa en este proyecto y una analogía cotidiana.

| Concepto | Qué es | Uso en el proyecto | Analogía de la vida diaria |
|---|---|---|---|
| **Sistema multiagente** | Varios "roles" de IA, cada uno con una tarea acotada | Redactor, Evaluador, Publicador | Una cocina: un cocinero prepara, el jefe prueba, el mozo sirve. Nadie hace todo. |
| **LangGraph / grafo de estados** | Orquestador donde los pasos son nodos y el flujo son aristas; todos comparten un "estado" | Define el orden y las decisiones entre los 3 nodos | Un expediente que pasa de ventanilla en ventanilla; cada una lee y anota en la misma carpeta. |
| **Arista condicional / límite de 1 ciclo** | El siguiente paso depende del resultado; se corta el bucle tras 1 revisión | Si el juez rechaza, vuelve 1 sola vez al redactor | Pedir al sastre un solo ajuste: si tampoco queda, no sigues pagando arreglos infinitos. |
| **RAG** (Retrieval-Augmented Generation) | Buscar en tus documentos y dárselos al modelo antes de que escriba | El redactor recibe tus casos de éxito reales | Antes de una entrevista revisas tu CV y anotas logros; no improvisas de memoria. |
| **RAG híbrido ligero** | Filtro estructurado (metadata) + búsqueda semántica (significado) | Primero "solo casos del pilar X", luego los más parecidos al tema | En la biblioteca vas primero al estante de "Ingeniería" y luego eliges el libro más afín a tu tema. |
| **Embeddings** | Convertir texto en números que capturan su significado | `fastembed` local para comparar tema vs. documentos | Coordenadas GPS de ideas: dos textos parecidos quedan "cerca" en el mapa. |
| **Prompt Caching** | El proveedor guarda la parte fija del prompt; reusarla cuesta ~10 % | Identidad + estilo + rúbrica se cachean; solo el tema cambia | El menú del día ya impreso: solo escribes a mano el plato especial, no reimprimes la carta. |
| **Breakpoint de caché / prefijo** | Todo lo anterior al marcador debe ser idéntico byte a byte | Lo estable arriba, lo variable (tema, fecha) abajo | Si cambias una coma en la primera página de una fotocopia maestra, hay que rehacer todas. |
| **Mínimo cacheable (512 tokens)** | Regla del proveedor, no nuestra: un prefijo más corto que el mínimo se procesa normal y **no se guarda**, sin error ni aviso | El `system` del redactor medía ~480 tokens → `cache_w=0` y `cache_r=0` siempre; con ejemplo few-shot subió a 943 y cacheó | Un taller que solo guarda en bodega pedidos de 10 piezas o más: llevas 9 y nadie te avisa, simplemente no los guarda. |
| **Few-shot (ejemplo en el prompt)** | Incluir en las instrucciones un ejemplo de salida buena para que el modelo imite formato y tono | Post ficticio en `GUIA_ESTILO`: mejora el estilo y, de paso, hace el prefijo suficientemente largo para cachear | Mostrarle al nuevo empleado un informe bien hecho en vez de solo describirlo. |
| **Medir `usage` para detectar invalidadores silenciosos** | `cache_creation_input_tokens` (escritura) y `cache_read_input_tokens` (lectura) dicen si el caché funciona; la API no falla si no | Revisión: 1.ª llamada `cache_w=943`, 2.ª `cache_r=943` → caché sano | Revisar el recibo: si nunca ves el descuento, algo de la promoción no se está aplicando. |
| **Guardrails deterministas** | Reglas en código, siempre iguales, sin IA | Longitud, hashtags, PII, clientes confidenciales | El detector de metales del aeropuerto: no opina, solo pita si hay metal. |
| **LLM-as-a-Judge** | Un modelo evalúa la salida de otro con una rúbrica | Haiku 5.5 puntúa gancho, autenticidad, claridad y CTA | Un amigo que lee tu mensaje antes de enviarlo y te dice "suena muy formal". |
| **Structured outputs** | Forzar la respuesta a un esquema (JSON validado) | El juez devuelve `Veredicto` tipado, sin parseo frágil | Un formulario con casillas en vez de una carta libre: siempre sabes dónde está cada dato. |
| **Effort / thinking adaptativo** | Cuánto "piensa" el modelo antes de responder | `low` en ambos: tareas cortas, menos tokens | No pensar 20 minutos qué responder a "¿almorzamos?". |
| **Fallback del servidor** | Si el modelo rechaza la tarea, otro la responde automáticamente | Redactor con `fallbacks="default"` | Si tu taxi cancela, la app te asigna otro sin que vuelvas a pedir. |
| **Human-in-the-Loop (HITL)** | El flujo se pausa y espera aprobación humana | `interrupt()` antes de publicar; reanudas con sí/no/editar | El banco te pide confirmar por SMS antes de una transferencia grande. |
| **Checkpointer** | Guarda el estado del grafo para reanudar después | SQLite: apruebas el post horas más tarde | Marcar la página de un libro para seguir mañana donde quedaste. |
| **MCP** (Model Context Protocol) | Estándar para que un agente use herramientas externas | Servidor FastMCP con `publish_post` hacia LinkedIn | Un enchufe universal: cualquier aparato (agente) se conecta a cualquier toma (herramienta). |
| **Dry-run e idempotencia** | Simular sin efecto real; no repetir la misma acción dos veces | Publicar es simulado por defecto; hash evita duplicados | Ensayar el discurso frente al espejo; y no enviar dos veces el mismo pago por doble clic. |
| **OAuth (scope `w_member_social`)** | Permiso delegado y limitado, sin dar tu contraseña | La app solo puede publicar en tu nombre, nada más | Dar al valet la llave que solo enciende el auto, no la que abre la guantera. |
| **Observabilidad / Langfuse** | Registro de cada paso con tokens, costo y latencia | Traza por corrida, costo por nodo, sin PII | El recibo detallado del supermercado: ves qué compraste, cuánto costó y a qué hora. |
| **Enmascarado de PII** | Ocultar datos personales antes de enviarlos fuera | Emails/teléfonos → `[EMAIL]` en trazas | Tachar el número de cuenta antes de mandar foto de un voucher. |
| **Enfoque 80/20** | El 20 % del esfuerzo que da el 80 % del valor | numpy en vez de base vectorial, SDK directo, 3 nodos | Limpiar lo que se ve cuando llega visita, no reordenar el ático. |
