# Plano de execução

Status: `[ ]` pendente · `[~]` em andamento · `[x]` aceita pelo Opus (testes executados).

| Fase | Entrega | Depende de | Critério de aceitação |
|---|---|---|---|
| 0. Fundação | 0.1 API + MySQL 8.0 + Alembic + Pytest; 0.2 worker e Streamlit no Compose | — | `docker compose up` saudável; `pytest` passa; sem credenciais no código |
| 1. Identidade | Usuários, Argon2, JWT, tokens de API com hash e revogáveis, `usuario_atual` | 0 | Senha nunca em texto puro; token inválido/expirado → 401 |
| 2. Relatos | CRUD, visibilidade, autor do token, política de acesso central | 1 | Campo de autor do cliente ignorado/rejeitado; matriz de acesso testada |
| 3. Coleções | Pessoais e coletivas, membros, N:N relato–coleção | 2 | Sem duplicação de relato; coleção não expõe relato privado |
| 4. Migração JSON | Script idempotente, `--dry-run`, mapa relator → usuário, relatório | 2 | Checksums dos JSON inalterados; reexecução não duplica |
| 5. Taxonomia | Conceitos, termos, N:N com relatos | 2 | Termo único por conceito; busca por sinônimo |
| 6. Embeddings + worker | Fila de jobs, embeddings `bge-m3` via Ollama guardados como `BLOB`, reindexação | 2, 0 | Job idempotente, com nova tentativa; nada sai do ambiente local |
| 7. Busca semântica | Busca híbrida (`FULLTEXT` + cosseno em Python sobre o conjunto já autorizado pelo SQL) | 6, 3 | Relato privado de outro autor nunca aparece |
| 8. Sugestões | Sugestões entre autores diferentes; confirmar/rejeitar; relacionamentos em tabela própria | 7 | Similaridade não cria relacionamento; rejeitada não volta |
| 9. Audio-Transcriber | Cliente REST com token de API (alteração aditiva no outro projeto, com aprovação) | 1, 2 | Autor vem do token; JSON local continua sendo salvo |
| 10. Streamlit | Login, relatos, coleções, taxonomia, busca, sugestões | 2–8 | Nenhuma permissão só na UI |
| 11. Fechamento | Revisão de segurança, documentação | todas | Checklist de segurança aprovado |

## Andamento

- [x] 0.1 Fundação executável (MySQL 8.0, ADR 0003), aceita em 2026-12-03. Verificado pelo Opus: `docker compose up` com `db` e `api` saudáveis; migração no banco principal (`alembic_version = 0001`, `utf8mb4_0900_ai_ci`); `/health` 200; suíte completa 13/13 sem skips; banco derrubado → 503 sem detalhes internos e volta a 200 quando o banco retorna; `alembic downgrade base` + `upgrade head` no banco principal.
  - Pendências (não bloqueiam): banco `_test` só é criado em volume novo; logs do Alembic não aparecem na subida (`env.py` não chama `fileConfig`); avisos de depreciação (`httpx` no `TestClient`, `path_separator` no `alembic.ini`).
  - Resolvidas na 0.3: versões fixadas (`constraints.txt`), imagem de produção sem `tests/` e dependências de dev, `/health` lento com o banco fora.
- [x] 0.2 Worker e Streamlit no Compose, aceita em 2026-12-03 com a correção 0.2a (`read_timeout`/`write_timeout` no banco; `restart: unless-stopped`; heartbeat 40 s; encerramento do worker em até 30 s). Verificado pelo Opus: banco congelado com `docker compose pause` → o worker registra a falha e encerra com código 0; queda real do worker (heartbeat impossível de gravar) → reiniciado pelo Docker. `db`, `api`, `worker` e `ui` saudáveis; 49/49 testes; worker com banco fora e SIGTERM verificados; as três mensagens da UI verificadas.
  - UI em `127.0.0.1:8511` (a 8501 é do Audio-Transcriber). Worker sem fila até a fase 6.
  - Decisões do Opus durante a implementação: `API_TIMEOUT` padrão 10 s; `STREAMLIT_BROWSER_SERVER_ADDRESS=localhost` aprovado.
  - `/health` lento com o banco fora: resolvido na 0.3 (ver abaixo).
  - Consulta a `checkip.amazonaws.com` pela interface: resolvida na 0.3 (`extra_hosts`).
- [x] 0.3 Endurecimento da fundação, aceita em 2026-12-03. Verificado pelo Opus: 57/57 testes sem skips; `/health` com o banco parado → 503 em 2,0 s; quatro serviços saudáveis.
  - Feito: `/health` com prazo próprio (`HEALTH_DB_TIMEOUT`, padrão 2 s, `ThreadPoolExecutor` de módulo, `ping_database` em `core/db.py`); com o banco parado responde 503 em ~2,0 s (antes ~4 s). `checkip.amazonaws.com` aponta para 127.0.0.1 no container `ui` (único host de consulta do Streamlit; Origin estranha continua 403, Origin válida 101). Versões fixadas em `constraints.txt` e `docker/ui/constraints.txt`. Dockerfile multi-estágio (`base`/`dev`/`runtime`): `api` usa `dev`, `worker` usa `runtime` (sem `tests/`, `knowledge_hub_ui`, pytest ou httpx; uid 1000). Imagem da UI 802 MB -> 697 MB com `pip install --no-compile`; API 324 MB, worker 302 MB. 57 testes passando, nenhum pulado.
  - O reinício foi verificado pelo Opus com uma queda real (`docker kill` conta como parada manual e não serve de teste).
  - Pendências (não bloqueiam): a imagem `runtime` leva `build/` e `knowledge_hub.egg-info`; sem lint nem verificação de tipos configurados; verificações presas do `/health` podem se acumular na fila do pool (limitadas pelos timeouts do banco).
- [~] Fase 1 Identidade: especificação em `docs/specs/fase-1-identidade.md`, escrita pelo Sonnet e aprovada pelo Opus em 2026-12-03 com as decisões do ADR 0004 (cadastro aberto, JWT de 8 h, rotas em `/api/v1`). Subtarefas 1.1 a 1.8 pendentes.

## Riscos

1. Vazamento de relato privado por busca ou sugestões → filtro no SQL e testes de vazamento obrigatórios.
2. Busca vetorial por força bruta (MySQL 8.0 não tem tipo vetorial) → adequada até dezenas de milhares de relatos; acima disso, novo ADR. Modelo `bge-m3` (1024 dimensões) fixo; trocar exige reindexação.
3. MySQL 8.0 sem suporte desde abril de 2026 → código compatível com 8.4 LTS para atualizar trocando só a imagem.
4. DDL do MySQL não é transacional → migrações pequenas e teste de downgrade/upgrade obrigatório.
5. Autoria dos JSON é texto livre → mapa explícito; não mapeado vai para usuário "legado".
6. Ollama em CPU é lento → worker assíncrono e lotes.
7. Audio-Transcriber sem autenticação e com CORS `*` → integração só por token; mudanças lá apenas aditivas e aprovadas.
8. Rede Docker no Windows → Ollama acessado por `host.docker.internal`.
