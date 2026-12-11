# LinkedIn AgentOps

Sistema multiagente ligero que **redacta, evalúa y publica** posts de LinkedIn a partir de tus propios
documentos (identidad, casos de éxito, contactos públicos), con aprobación humana antes de publicar y
trazabilidad de costo y latencia. Proyecto de portafolio orientado a AI Engineering / AI Ops.

## Arquitectura

```mermaid
flowchart LR
    T[tema] --> R[RAG híbrido]
    R --> W[Redactor<br/>claude-opus-5-5]
    W --> G{Guardrails<br/>deterministas}
    G -- falla --> W
    G -- ok --> J[Evaluador / Juez<br/>claude-haiku-5-5]
    J -- rechazado, revisión < 1 --> W
    J -- rechazado 2.ª vez --> F[FIN: borrador guardado]
    J -- aprobado --> H[HITL: interrupt]
    H -- sí / editar --> P[Publicador<br/>cliente MCP]
    H -- no --> F
    P --> S[(servidor MCP linkedin<br/>dry-run por defecto)]
```

## Decisiones 80/20
- **LangGraph solo orquesta**; las llamadas a Claude usan el SDK oficial `anthropic` dentro de los nodos.
- **Prompt Caching**: identidad + estilo + rúbrica en el bloque estable; tema, chunks RAG y feedback después del breakpoint.
- **Guardrails antes del juez**: longitud, hashtags, PII, clientes confidenciales y URLs se validan en código, sin gastar tokens.
- **RAG ligero**: filtro por metadata y luego coseno con `fastembed` local (numpy, sin base vectorial).
- **1 ciclo de revisión máximo** para acotar el costo.
- **HITL**: `interrupt()` + `SqliteSaver`; puedes aprobar horas después.
- **Publicador = servidor MCP propio** (`mcp_linkedin/server.py`): `preview_post` y `publish_post`,
  dry-run por defecto, idempotencia por hash del texto. Publicación real solo con `LINKEDIN_LIVE=1`,
  `LINKEDIN_ACCESS_TOKEN` y `LINKEDIN_PERSON_URN` (OAuth `w_member_social`).
- **Langfuse** con enmascarado de PII antes de enviar trazas (no-op si no hay llaves).

## Uso
```cmd
py -3.13 -m venv .venv && .venv\Scripts\activate.bat
pip install -r requirements.txt
copy .env.example .env     :: rellenar ANTHROPIC_API_KEY (y llaves Langfuse, opcional)

python -m agentops run --tema "lecciones de automatizar reportes industriales"
python -m agentops run --hilo <ID> --resume si      :: o no, o el texto editado
pytest -q
```
Sin datos propios, usa `data/ejemplo/` (ficticio). Los datos reales van en `data/privado/` (ignorado por Git).

## Costo y latencia
Medido en corridas reales en dry-run (2026-12-11), tema "lecciones de automatizar reportes industriales", con datos ficticios.

**Sin revisión** (juez aprueba a la primera, 1.ª llamada):

| Nodo | Modelo | Entrada | Salida | cache_w | cache_r | USD | Latencia |
|---|---|---|---|---|---|---|---|
| Redactor | claude-opus-5-5 | 291 | 702 | 943 | 0 | 0.0199 | 7.2 s |
| Evaluador | claude-haiku-5-5 | 711 | 472 | 948 | 0 | 0.0004 | 3.3 s |
| **Total** | | | | | | **≈ 0.02** | **≈ 10.5 s** |

**Con 1 revisión** (guardrails rechazan → el redactor corrige → el juez aprueba):

| Nodo | Modelo | Entrada | Salida | cache_w | cache_r | USD | Latencia |
|---|---|---|---|---|---|---|---|
| Redactor (borrador) | claude-opus-5-5 | 291 | 702 | 943 | 0 | 0.0199 | 7.2 s |
| Redactor (revisión) | claude-opus-5-5 | 1058 | 696 | 0 | **943** | 0.0183 | 5.8 s |
| Evaluador | claude-haiku-5-5 | 711 | 472 | 948 | 0 | 0.0004 | 3.3 s |
| **Total** | | | | | | **0.0387** | **≈ 16.3 s** |

- El guardrail determinista rechaza **antes** del juez: la revisión no gasta una llamada de juez adicional.
- El redactor domina el costo (~95 %); el juez Haiku cuesta centavos de centavo.
- Lección de AI Ops: con un `system` de ~480 tokens el redactor **no cacheaba** (`cache_w=0`, `cache_r=0`) porque el mínimo cacheable de Opus 5.5 es 512; un ejemplo few-shot lo llevó a 943 tokens. El caché solo se verifica leyendo `usage`.
- Pendiente de verificar contra la facturación de la consola: el precio de lectura de caché de Haiku 5.5 (supuesto en `config.py`).

## Estructura
`src/agentops/` (config, rag, llm, guardrails, nodes, graph, tracing, publicador_mcp, cli) ·
`mcp_linkedin/server.py` · `data/ejemplo/` · `tests/` · `docs/conceptos.md`
